"""Orchestration de la génération : produits -> IA locale (Ollama + Stable Diffusion) -> ads.

Les produits peuvent venir de l'API Shopify ou d'un import CSV. Les images sont générées
en IA locale via AUTOMATIC1111 (`sd`) si fourni, sinon en fallback photo produit + texte.
"""

from pathlib import Path
from typing import Callable

from .images import download_image, make_ad_image, save_png
from .models import AdAsset, Product, ProductAnalysis
from .ollama import SCENARIO_LABELS, OllamaClient
from .sd import SDError, StableDiffusionClient, build_image_prompt

ProgressCallback = Callable[[str, int, int], None]


def generate_ads(
    ollama: OllamaClient,
    products: list[Product],
    language: str,
    output_dir: Path,
    progress: ProgressCallback | None = None,
    sd: StableDiffusionClient | None = None,
) -> list[AdAsset]:
    """Génère les ads des produits fournis ; `progress(message, done, total)` suit l'avancement."""
    analyses: list[tuple[Product, ProductAnalysis]] = []
    for product in products:
        if progress:
            progress(f"Analyse IA de « {product.title} »…", 0, 0)
        analyses.append((product, ollama.analyze_product(product, language)))

    total = sum(len(analysis.scenarios) for _, analysis in analyses) or 1
    assets: list[AdAsset] = []
    done = 0
    for product, analysis in analyses:
        for position, scenario_key in enumerate(analysis.scenarios):
            label = SCENARIO_LABELS.get(scenario_key, scenario_key)
            if progress:
                progress(f"Création de l'ad « {label} » pour {product.title}…", done, total)
            content = ollama.generate_ad_content(product, analysis, scenario_key, language)
            image_path = ""
            if sd is not None:
                try:
                    prompt = build_image_prompt(product, analysis, scenario_key)
                    image_path = save_png(sd.txt2img(prompt), output_dir / f"{product.id}_{scenario_key}.png")
                except SDError:
                    image_path = ""
            if not image_path and product.image_url:
                try:
                    image_bytes = download_image(product.image_url)
                    image_path = make_ad_image(
                        image_bytes,
                        label,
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
            done += 1
            if progress:
                progress(f"Ad « {label} » terminé ({done}/{total})", done, total)
    return assets
