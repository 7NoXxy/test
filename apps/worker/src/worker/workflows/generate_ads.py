"""Workflow ``generate_ads`` : de la fiche Shopify aux ads relus dans l'app.

Lecture seule sur Shopify (API Admin, token résolu depuis les settings du worker). Les images
viennent du tool natif ``image_generation`` (texte → image), les textes et scripts UGC des modèles
Mistral en sortie structurée. Tout appel réseau est dans une activity ; le style visé est naturel,
comme une photo ou une vidéo prise avec un appareil photo en salle de shooting.
"""

from datetime import timedelta

import mistralai.workflows as workflows
from mistralai.workflows.plugins.mistralai import (
    ChatCompletionRequest,
    UserMessage,
    chat_parse_to_model,
    get_mistral_client,
)
from pydantic import BaseModel, Field, field_validator

SCENARIO_KEYS: tuple[str, ...] = (
    "productbenefits",
    "productintest",
    "beforeafter",
    "reviewpower",
    "productpackaging",
)

SCENARIO_LABELS: dict[str, str] = {
    "productbenefits": "bénéfices du produit mis en avant",
    "productintest": "produit en cours de test ou d'utilisation",
    "beforeafter": "comparaison avant / après",
    "reviewpower": "preuve sociale : notes et avis clients autour du produit",
    "productpackaging": "produit et son packaging, gros plan",
}

SCENARIO_INSTRUCTIONS: dict[str, str] = {
    "productbenefits": "montrer le produit en train d'apporter ses bénéfices, résultat visible",
    "productintest": "une personne teste ou utilise le produit, geste naturel",
    "beforeafter": "montrer clairement la transformation avant / après avec le produit",
    "reviewpower": "mettre en avant la preuve sociale : notes, étoiles ou avis clients visibles",
    "productpackaging": "montrer le produit avec son packaging, gros plan soigné",
}

_CHAT_MODEL = "mistral-medium-latest"


class GenerateAdsInput(BaseModel):
    generation_id: str
    product_ids: list[int] = Field(min_length=1)
    language: str = "fr"


class ShopifyProduct(BaseModel):
    shopify_product_id: int
    title: str
    description: str = ""
    product_type: str = ""
    vendor: str = ""
    price: str = ""
    currency: str = ""
    image_url: str = ""


class ProductAnalysis(BaseModel):
    product_type: str
    testable_in_video: bool
    visual_description: str
    scenarios: list[str]

    @field_validator("scenarios")
    @classmethod
    def _known_scenarios(cls, scenarios: list[str]) -> list[str]:
        known = [key for key in scenarios if key in SCENARIO_KEYS]
        return known or ["productbenefits"]


class AdContent(BaseModel):
    hook: str
    primary_text: str
    description: str
    cta: str
    ugc_script: str | None = None


class ScenarioResult(BaseModel):
    scenario_key: str
    position: int
    image_file_id: str | None = None
    image_prompt: str = ""
    content: AdContent


class ProductResult(BaseModel):
    shopify_product_id: int
    title: str
    testable_in_video: bool
    scenarios: list[ScenarioResult]


class GenerateAdsOutput(BaseModel):
    products: list[ProductResult]


def build_image_prompt(product: ShopifyProduct, analysis: ProductAnalysis, scenario_key: str, language: str) -> str:
    """Prompt texte → image : fidèle au produit, scenario adapté, rendu photo naturel."""
    return (
        f"Photo publicitaire naturelle du produit « {product.title} ». "
        f"Description du produit : {analysis.visual_description}. "
        f"Scenario « {SCENARIO_LABELS[scenario_key]} » : {SCENARIO_INSTRUCTIONS[scenario_key]}. "
        "Style photo authentic prise avec un appareil photo en salle de shooting : lumière naturelle, "
        "cadrage réel, léger grain, sans sur-retouche ni look studio trop police, esprit UGC. "
        f"Produit net au centre de l'image. Écris en {language} tout texte présent à l'image."
    )


def _product_brief(product: ShopifyProduct) -> str:
    return (
        f"ID: {product.shopify_product_id}\nTitre: {product.title}\nDescription: {product.description}\n"
        f"Type: {product.product_type}\nMarque: {product.vendor}\nPrix: {product.price} {product.currency}"
    )


@workflows.activity(
    name="ads-pro-shopify-get-products",
    start_to_close_timeout=timedelta(seconds=60),
    retry_policy_max_attempts=3,
)
async def shopify_get_products(product_ids: list[int]) -> list[ShopifyProduct]:
    import httpx

    from env.shopify import env as shopify_env

    base_url = (shopify_env.shopify_store_url or "").rstrip("/")
    token = shopify_env.shopify_admin_token
    if not base_url.startswith("https://") or not token:
        raise workflows.WorkflowError("shopify_not_configured", non_retryable=True)
    products: list[ShopifyProduct] = []
    try:
        async with httpx.AsyncClient(
            base_url=base_url,
            timeout=30,
            headers={"X-Shopify-Access-Token": token},
        ) as client:
            for product_id in product_ids:
                response = await client.get(f"/admin/api/2025-01/products/{product_id}.json")
                if response.status_code == 404:
                    continue
                response.raise_for_status()
                data = response.json()["product"]
                image = data.get("image") or {}
                variants = data.get("variants") or []
                products.append(
                    ShopifyProduct(
                        shopify_product_id=data["id"],
                        title=data.get("title") or "",
                        description=data.get("body_html") or "",
                        product_type=data.get("product_type") or "",
                        vendor=data.get("vendor") or "",
                        price=str(variants[0].get("price") or "") if variants else "",
                        currency=data.get("currency") or "",
                        image_url=image.get("src") or "",
                    )
                )
    except httpx.HTTPStatusError as error:
        raise workflows.WorkflowError(
            f"shopify_http_{error.response.status_code}",
            non_retryable=error.response.status_code < 500,
        ) from None
    except httpx.RequestError:
        raise workflows.WorkflowError("shopify_unavailable") from None
    return products


@workflows.activity(
    name="ads-pro-create-image-agent",
    start_to_close_timeout=timedelta(seconds=60),
    retry_policy_max_attempts=1,
)
async def create_image_agent() -> str:
    client = get_mistral_client()
    agent = await client.beta.agents.create(
        model=_CHAT_MODEL,
        name="ads-pro-image-generator",
        description="Génère les images scenarios des ads ads-pro.",
        instructions=(
            "Tu génères des images publicitaires à partir de la description fournie : produit fidèle, "
            "scénario respecté, rendu photo naturel style shooting amateur (UGC), sans sur-retouche."
        ),
        tools=[{"type": "image_generation"}],
    )
    return agent.id


@workflows.activity(
    name="ads-pro-generate-image",
    start_to_close_timeout=timedelta(seconds=300),
    retry_policy_max_attempts=2,
)
async def generate_scenario_image(agent_id: str, prompt: str) -> str:
    client = get_mistral_client()
    conversation = await client.beta.conversations.start(agent_id=agent_id, inputs=prompt)
    for entry in conversation.outputs:
        for chunk in getattr(entry, "content", None) or []:
            if getattr(chunk, "type", None) == "tool_file" and getattr(chunk, "file_id", None):
                return chunk.file_id
    raise workflows.WorkflowError("image_generation_no_file", non_retryable=True)


@workflows.activity(
    name="ads-pro-analyze-product",
    start_to_close_timeout=timedelta(seconds=120),
    retry_policy_max_attempts=2,
)
async def analyze_product(product: ShopifyProduct, language: str) -> ProductAnalysis:
    prompt = (
        "Tu analyses une fiche produit Shopify pour préparer une campagne d'ads. Réponds avec les "
        "champs demandés :\n"
        "- product_type : la catégorie courte du produit\n"
        "- testable_in_video : true si le produit peut être montré en train d'être utilisé ou testé "
        "à l'écran dans une vidéo UGC, false sinon\n"
        "- visual_description : description visuelle détaillée et fidèle du produit pour générer des "
        "images qui lui ressemblent (forme, couleurs, matière, packaging, marque visible le cas "
        "échant) en t'appuyant sur la fiche et sur l'image de base fournie\n"
        "- scenarios : sous-liste de 1 à 5 clés parmi " + ", ".join(SCENARIO_KEYS) + ", adaptée au type "
        "de produit (ex. beforeafter surtout pour beauty/wellness)\n"
        f"Fiche produit :\n{_product_brief(product)}"
    )
    content: str | list[dict[str, object]] = [{"type": "text", "text": prompt}]
    if product.image_url.startswith("https://"):
        content = [
            {"type": "text", "text": prompt},
            {"type": "image_url", "image_url": {"url": product.image_url}},
        ]
    request = ChatCompletionRequest(
        model=_CHAT_MODEL,
        messages=[UserMessage(content=content)],
    )
    return await chat_parse_to_model(ProductAnalysis, request)


@workflows.activity(
    name="ads-pro-generate-ad-content",
    start_to_close_timeout=timedelta(seconds=120),
    retry_policy_max_attempts=2,
)
async def generate_ad_content(
    product: ShopifyProduct,
    analysis: ProductAnalysis,
    scenario_key: str,
    language: str,
) -> AdContent:
    video_instruction = (
        "Renseigne ugc_script : script UGC court de 3 à 5 plans (plan, action à l'écran, voice-over ou "
        "textes à l'écran) pour montrer le produit en test, tourné de façon naturelle en salle de "
        "shooting avec un téléphone ou un appareil photo."
        if analysis.testable_in_video
        else "Laisse ugc_script à null : le produit ne se prête pas à une démo vidéo."
    )
    prompt = (
        f"Tu rédiges une ad publicitaire en {language} pour le produit Shopify « {product.title} » "
        f"(scenario image : {SCENARIO_LABELS[scenario_key]}).\n"
        f"Fiche produit :\n{_product_brief(product)}\n"
        "Ton : naturel, authentique, style photo/vidéo prise avec un appareil photo en salle de shooting, "
        "pas de promesses exagérées, aucun fait inventé (prix, dispo, résultats) hors de la fiche.\n"
        "Champs à remplir :\n"
        "- hook : accroche courte de moins de 10 mots\n"
        "- primary_text : texte principal de pub engageant, 2 à 4 phrases\n"
        "- description : description courte centrée bénéfices\n"
        "- cta : appel à l'action court\n"
        f"- {video_instruction}"
    )
    request = ChatCompletionRequest(
        model=_CHAT_MODEL,
        messages=[UserMessage(content=prompt)],
    )
    return await chat_parse_to_model(AdContent, request)


@workflows.workflow.define(name="generate_ads")
class GenerateAdsWorkflow:
    @workflows.workflow.entrypoint
    async def run(self, data: GenerateAdsInput) -> GenerateAdsOutput:
        return await self._generate(data)

    async def _generate(self, data: GenerateAdsInput) -> GenerateAdsOutput:
        """Orchestration ; séparée de `run` pour être testée avec des activities mockées."""
        products = await shopify_get_products(data.product_ids)
        if not products:
            raise workflows.WorkflowError("no_products_found", non_retryable=True)
        agent_id = await create_image_agent()
        results: list[ProductResult] = []
        for product in products:
            analysis = await analyze_product(product, data.language)
            scenarios: list[ScenarioResult] = []
            for position, scenario_key in enumerate(analysis.scenarios):
                prompt = build_image_prompt(product, analysis, scenario_key, data.language)
                image_file_id = await generate_scenario_image(agent_id, prompt)
                content = await generate_ad_content(product, analysis, scenario_key, data.language)
                scenarios.append(
                    ScenarioResult(
                        scenario_key=scenario_key,
                        position=position,
                        image_file_id=image_file_id,
                        image_prompt=prompt,
                        content=content,
                    )
                )
            results.append(
                ProductResult(
                    shopify_product_id=product.shopify_product_id,
                    title=product.title,
                    testable_in_video=analysis.testable_in_video,
                    scenarios=scenarios,
                )
            )
        return GenerateAdsOutput(products=results)
