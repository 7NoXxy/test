"""Images publicitaires locales : photo produit Shopify + textes generes par l'IA.

Pas de generation d'image par modele lourd : on compose l'image produit de base avec le
scenario et l'accroche, en bas d'image, pour un rendu pub net et rapide.
"""

import io
from pathlib import Path

import requests
from PIL import Image, ImageDraw, ImageFont

MAX_WIDTH = 1080
BAND_HEIGHT_RATIO = 0.28


def download_image(url: str, timeout: int = 30) -> bytes:
    response = requests.get(url, timeout=timeout)
    response.raise_for_status()
    return response.content


def _load_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for candidate in ("arial.ttf", "C:\\Windows\\Fonts\\arial.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(candidate, size)
        except OSError:
            continue
    return ImageFont.load_default()


def _fit_text(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.ImageFont, max_width: int) -> str:
    if draw.textlength(text, font=font) <= max_width:
        return text
    while text and draw.textlength(text + "…", font=font) > max_width:
        text = text[:-1]
    return text + "…"


def save_png(image_bytes: bytes, output_path: Path) -> str:
    """Sauvegarde des bytes PNG (sortie Stable Diffusion) dans le dossier de sortie."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(image_bytes)
    return str(output_path)


def make_ad_image(image_bytes: bytes, scenario_label: str, hook: str, output_path: Path) -> str:
    """Compose l'image produit avec le scenario et l'accroche, puis la sauvegarde en PNG."""
    image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    if image.width > MAX_WIDTH:
        ratio = MAX_WIDTH / image.width
        image = image.resize((MAX_WIDTH, int(image.height * ratio)))

    band_height = max(120, int(image.height * BAND_HEIGHT_RATIO))
    band = Image.new("RGB", (image.width, band_height), (17, 17, 17))
    image.paste(band, (0, image.height - band_height))

    draw = ImageDraw.Draw(image)
    margin = 24
    label_font = _load_font(28)
    hook_font = _load_font(40)
    label = _fit_text(draw, scenario_label, label_font, image.width - 2 * margin)
    hook = _fit_text(draw, hook, hook_font, image.width - 2 * margin)
    draw.text((margin, image.height - band_height + 18), label, font=label_font, fill=(200, 200, 200))
    draw.text((margin, image.height - band_height + 62), hook, font=hook_font, fill=(255, 255, 255))

    output_path.parent.mkdir(parents=True, exist_ok=True)
    image.save(output_path, "PNG")
    return str(output_path)
