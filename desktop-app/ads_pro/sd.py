"""Client AUTOMATIC1111 (Stable Diffusion WebUI) pour la génération d'images IA locale.

AUTOMATIC1111 expose une API REST simple sur http://127.0.0.1:7860 :
`POST /sdapi/v1/txt2img` avec un prompt, qui retourne les images en base64.
"""

import base64

import requests

from .models import Product, ProductAnalysis

SCENARIO_PROMPTS: dict[str, str] = {
    "productbenefits": "showcasing the product benefits with the result visible, product in use",
    "productintest": "a person testing or using the product, natural gesture",
    "beforeafter": "clear before and after comparison with the product",
    "reviewpower": "social proof: star ratings and customer reviews visible around the product",
    "productpackaging": "product with its packaging, clean close-up",
}

NEGATIVE_PROMPT = "text, watermark, logo, blurry, deformed, low quality, oversaturated"


class SDError(Exception):
    """Erreur Stable Diffusion lisible par l'utilisateur."""


def build_image_prompt(product: Product, analysis: ProductAnalysis, scenario_key: str) -> str:
    """Prompt texte → image, en anglais (meilleur rendu Stable Diffusion)."""
    scenario = SCENARIO_PROMPTS.get(scenario_key, "")
    return (
        f"Advertising photo of {product.title}. Product: {analysis.visual_description}. "
        f"Scenario: {scenario}. "
        "Natural authentic photography shot on camera in a shooting studio, natural light, "
        "realistic framing, slight film grain, UGC style, no heavy retouching. "
        "Product sharp and centered."
    )


class StableDiffusionClient:
    def __init__(self, base_url: str = "http://127.0.0.1:7860", timeout: int = 300) -> None:
        self.base_url = (base_url or "http://127.0.0.1:7860").rstrip("/")
        self.timeout = timeout

    def is_available(self) -> bool:
        try:
            response = requests.get(f"{self.base_url}/sdapi/v1/samplers", timeout=10)
            return response.status_code == 200
        except requests.RequestException:
            return False

    def txt2img(self, prompt: str, width: int = 1024, height: int = 1024, steps: int = 30) -> bytes:
        payload = {
            "prompt": prompt,
            "negative_prompt": NEGATIVE_PROMPT,
            "width": width,
            "height": height,
            "steps": steps,
        }
        try:
            response = requests.post(f"{self.base_url}/sdapi/v1/txt2img", json=payload, timeout=self.timeout)
        except requests.RequestException as error:
            raise SDError(
                f"Stable Diffusion injoignable ({self.base_url}) : {error}. "
                "Vérifie qu'AUTOMATIC1111 est démarré."
            ) from error
        if response.status_code != 200:
            raise SDError(f"Erreur Stable Diffusion {response.status_code}")
        images = response.json().get("images") or []
        if not images:
            raise SDError("Stable Diffusion n'a retourné aucune image")
        return base64.b64decode(images[0].split(",")[-1])
