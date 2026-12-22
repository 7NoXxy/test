"""Orchestration de la génération : produits -> IA locale (Ollama) -> images -> ads.

Les produits peuvent venir de l'API Shopify ou d'un import CSV : la génération
ne dépend que des objets Product.
"""

from pathlib import Path
from typing import Callable

from .images import download_image, make_ad_image
from .models import AdAsset, Product
from .ollama import SCENARIO_LABELS, OllamaClient

ProgressCallback = Callable[[str], None]


def generate_ads(
    ollama: OllamaClient,
    products: list[Product],
    language: str,
    output_dir: Path,
    progress: ProgressCallback | None = None,
) -> list[AdAsset]:
    """Génère les ads des produits fournis ; `progress` recoit un message d'étape."""
    assets: list[AdAsset] = []
    for product in products:
        if progress:
            progress(f"Analyse IA de « {product.title} »…")
        analysis = ollama.analyze_product(product, language)
        for position, scenario_key in enumerate(analysis.scenarios):
            if progress:
                progress(f"Génération « {SCENARIO_LABELS.get(scenario_key, scenario_key)} » pour {product.title}…")
            content = ollama.generate_ad_content(product, analysis, scenario_key, language)
            image_path = ""
            if product.image_url:
                try:
                    image_bytes = download_image(product.image_url)
                    image_path = make_ad_image(
                        image_bytes,
                        SCENARIO_LABELS.get(scenario_key, scenario_key),
                        content.hook,
                        output_dir / f"{product.id}_{scenario_key}.png",
                    )
                except Exception:  # l'image n'est pas bloquante pour l'ad
                    image_path = ""
            assets.append(
                AdAsset(
                    product=product,
                    scenario_key=scenario_key,
                    position=position,
                    content=content,
                    image_path=image_path,
                )
            )
    return assets
