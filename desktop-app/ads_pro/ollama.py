"""Client Ollama local : IA gratuite, sans token, qui tourne sur le PC.

L'utilisateur installe Ollama et un modèle (ex. `ollama pull qwen2.5:7b`) ; l'app
interroge son API locale par défaut sur http://localhost:11434.
"""

import json

import requests

from .models import AdContent, Product, ProductAnalysis

SCENARIO_KEYS: tuple[str, ...] = (
    "productbenefits",
    "productintest",
    "beforeafter",
    "reviewpower",
    "productpackaging",
)

SCENARIO_LABELS: dict[str, str] = {
    "productbenefits": "Benefices du produit",
    "productintest": "Test du produit",
    "beforeafter": "Avant / apres",
    "reviewpower": "Preuve sociale",
    "productpackaging": "Packaging",
}

SYSTEM_ANALYZE = (
    "Tu analyses une fiche produit Shopify pour preparer une campagne publicitaire. "
    "Reponds uniquement en JSON avec les cles : product_type (categorie courte), "
    "testable_in_video (true si le produit peut etre montre en train d'etre utilise a l'ecran), "
    "visual_description (description visuelle fidele du produit pour generer des images), "
    "scenarios (liste de 1 a 5 cles parmi : " + ", ".join(SCENARIO_KEYS) + ", adapte au type de produit)."
)

SYSTEM_AD = (
    "Tu rediges une publicité naturelle, style photo prise en salle de shooting avec un appareil photo. "
    "Reponds uniquement en JSON avec les cles : hook (accroche de moins de 10 mots), "
    "primary_text (texte principal de 2 a 4 phrases), description (description courte centree beneficies), "
    "cta (appel a l'action court), ugc_script (script UGC court de 3 plans si le produit est testable en video, "
    "sinon null). Aucun fait invente hors de la fiche produit."
)


class OllamaError(Exception):
    """Erreur Ollama lisible par l'utilisateur."""


class OllamaClient:
    def __init__(self, base_url: str = "http://localhost:11434", model: str = "qwen2.5:7b", timeout: int = 300) -> None:
        self.base_url = (base_url or "http://localhost:11434").rstrip("/")
        self.model = model or "qwen2.5:7b"
        self.timeout = timeout

    def _chat(self, system: str, prompt: str) -> str:
        payload = {
            "model": self.model,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
            "stream": False,
            "format": "json",
        }
        try:
            response = requests.post(f"{self.base_url}/api/chat", json=payload, timeout=self.timeout)
        except requests.RequestException as error:
            raise OllamaError(
                f"Ollama injoignable ({self.base_url}) : {error}. Verifie qu'Ollama est demarre."
            ) from error
        if response.status_code == 404:
            raise OllamaError(f"Modele '{self.model}' introuvable. Lance `ollama pull {self.model}`.")
        try:
            response.raise_for_status()
        except requests.HTTPError as error:
            raise OllamaError(f"Erreur Ollama {response.status_code}") from error
        return response.json()["message"]["content"]

    def _chat_json(self, system: str, prompt: str) -> dict:
        try:
            return json.loads(self._chat(system, prompt))
        except (json.JSONDecodeError, KeyError, TypeError) as error:
            raise OllamaError(f"Reponse IA illisible : {error}") from error

    @staticmethod
    def _product_brief(product: Product) -> str:
        return (
            f"Titre: {product.title}\nDescription: {product.description}\n"
            f"Type: {product.product_type}\nMarque: {product.vendor}\nPrix: {product.price} {product.currency}"
        )

    def analyze_product(self, product: Product, language: str) -> ProductAnalysis:
        data = self._chat_json(SYSTEM_ANALYZE, f"Fiche produit :\n{self._product_brief(product)}\nLangue des ads : {language}")
        scenarios = [key for key in data.get("scenarios", []) if key in SCENARIO_KEYS]
        return ProductAnalysis(
            product_type=str(data.get("product_type") or ""),
            testable_in_video=bool(data.get("testable_in_video")),
            visual_description=str(data.get("visual_description") or ""),
            scenarios=scenarios or ["productbenefits"],
        )

    def generate_ad_content(self, product: Product, analysis: ProductAnalysis, scenario_key: str, language: str) -> AdContent:
        prompt = (
            f"Produit : {product.title}\nScenario image : {SCENARIO_LABELS.get(scenario_key, scenario_key)}\n"
            f"Fiche produit :\n{self._product_brief(product)}\n"
            f"Testable en video : {analysis.testable_in_video}\nLangue des ads : {language}"
        )
        data = self._chat_json(SYSTEM_AD, prompt)
        return AdContent(
            hook=str(data.get("hook") or ""),
            primary_text=str(data.get("primary_text") or ""),
            description=str(data.get("description") or ""),
            cta=str(data.get("cta") or ""),
            ugc_script=data.get("ugc_script") or None,
        )
