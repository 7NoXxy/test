"""Orchestration de la generation : Shopify -> IA locale (Ollama) -> images -> ads."""

from pathlib import Path
from typing import Callable

from .images import download_image, make_ad_image
from .models import AdAsset
from .ollama import SCENARIO_LABELS, OllamaClient
from .shopify import ShopifyClient

ProgressCallback = Callable[[str], None]


def generate_ads(
    shopify: ShopifyClient,
    ollama: OllamaClient,
    product_ids: list[int],
    language: str,
    output_dir: Path,
    progress: ProgressCallback | None = None,
) -> list[AdAsset]:
    """Genere les ads de chaque produit ; `progress` recoit un message d'etape."""
    assets: list[AdAsset] = []
    for product_id in product_ids:
        if progress:
            progress(f"Recovery de la fiche produit {product_id}…")
        product = shopify.get_product(product_id)
        if progress:
            progress(f"Analyse IA de « {product.title} »…")
        analysis = ollama.analyze_product(product, language)
        for position, scenario_key in enumerate(analysis.scenarios):
            if progress:
                progress(f"Generation « {SCENARIO_LABELS.get(scenario_key, scenario_key)} » pour {product.title}…")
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
