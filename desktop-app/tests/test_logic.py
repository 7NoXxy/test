"""Tests unitaires de la logique ads-pro desktop (sans interface ni réseau réel)."""

import base64
import csv
import io
import json
import sys
from pathlib import Path
from unittest.mock import Mock, patch

import pytest
import requests
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from ads_pro.exporter import CSV_HEADER, export_csv
from ads_pro.images import make_ad_image
from ads_pro.models import AdAsset, AdContent, Product, ProductAnalysis
from ads_pro.ollama import OllamaClient, OllamaError
from ads_pro.shopify import ShopifyClient, ShopifyError, strip_html
from ads_pro.csv_import import import_products_csv
from ads_pro.generator import generate_ads
from ads_pro.sd import SDError, StableDiffusionClient, build_image_prompt


def _response(payload: dict, status_code: int = 200) -> Mock:
    response = Mock()
    response.status_code = status_code
    response.json.return_value = payload
    response.raise_for_status.return_value = None
    return response


def _product_item() -> dict:
    return {
        "id": 7,
        "title": "Sérum visage",
        "handle": "serum-visage",
        "body_html": "<p>Peau <strong>hydratée</strong>.</p>",
        "product_type": "Beauty",
        "vendor": "MaMarque",
        "image": {"src": "https://cdn.shopify.com/serum.png"},
        "variants": [{"price": "29.00"}],
    }


def test_strip_html() -> None:
    assert strip_html("<p>Peau <strong>hydratée</strong>.</p>") == "Peau hydratée ."
    assert strip_html("  a\n b  ") == "a b"


def test_shopify_client_requires_https_url() -> None:
    with pytest.raises(ShopifyError):
        ShopifyClient("http://boutique.myshopify.com", "token")


def test_shopify_client_requires_token() -> None:
    with pytest.raises(ShopifyError):
        ShopifyClient("https://boutique.myshopify.com", "")


def test_to_product_maps_shopify_fields() -> None:
    product = ShopifyClient._to_product(_product_item())
    assert product.id == 7
    assert product.title == "Sérum visage"
    assert product.description == "Peau hydratée ."
    assert product.price == "29.00"
    assert product.image_url == "https://cdn.shopify.com/serum.png"


def test_list_products_uses_status_any() -> None:
    client = ShopifyClient("https://boutique.myshopify.com", "token")
    with patch("ads_pro.shopify.requests.get", return_value=_response({"products": [_product_item()]})) as get:
        products = client.list_products()
    assert [product.id for product in products] == [7]
    assert get.call_args.kwargs["params"]["status"] == "any"


def test_list_products_401_is_readable_error() -> None:
    client = ShopifyClient("https://boutique.myshopify.com", "mauvais")
    with patch("ads_pro.shopify.requests.get", return_value=_response({}, status_code=401)):
        with pytest.raises(ShopifyError, match="Token invalide"):
            client.list_products()


def test_analyze_product_filters_scenarios() -> None:
    client = OllamaClient()
    payload = json.dumps(
        {
            "product_type": "Beauty",
            "testable_in_video": True,
            "visual_description": "Flacon ambré.",
            "scenarios": ["productpackaging", "inconnu"],
        }
    )
    with patch.object(OllamaClient, "_chat", return_value=payload):
        analysis = client.analyze_product(Product(id=1, title="Sérum"), "fr")
    assert analysis.scenarios == ["productpackaging"]
    assert analysis.testable_in_video is True


def test_analyze_product_default_scenario() -> None:
    client = OllamaClient()
    with patch.object(OllamaClient, "_chat", return_value=json.dumps({"scenarios": ["inconnu"]})):
        analysis = client.analyze_product(Product(id=1, title="Sérum"), "fr")
    assert analysis.scenarios == ["productbenefits"]


def test_generate_ad_content_parses_json() -> None:
    client = OllamaClient()
    payload = json.dumps(
        {"hook": "Hydratation", "primary_text": "Texte", "description": "Desc", "cta": "Acheter", "ugc_script": None}
    )
    with patch.object(OllamaClient, "_chat", return_value=payload):
        content = client.generate_ad_content(
            Product(id=1, title="Sérum"), ProductAnalysis(testable_in_video=False), "productbenefits", "fr"
        )
    assert content.hook == "Hydratation"
    assert content.ugc_script is None


def test_ollama_missing_model_is_readable_error() -> None:
    client = OllamaClient(model="missing-model")
    with patch("ads_pro.ollama.requests.post", return_value=_response({}, status_code=404)):
        with pytest.raises(OllamaError, match="ollama pull"):
            client._chat("system", "prompt")


def test_make_ad_image_writes_png(tmp_path: Path) -> None:
    buffer = io.BytesIO()
    Image.new("RGB", (800, 600), (240, 240, 240)).save(buffer, "PNG")
    output = tmp_path / "ad.png"
    result = make_ad_image(buffer.getvalue(), "Benefices du produit", "Hydratation intense", output)
    assert Path(result).exists()
    with Image.open(output) as image:
        assert image.format == "PNG"
        assert image.width <= 1080


def test_export_csv(tmp_path: Path) -> None:
    asset = AdAsset(
        product=Product(id=7, title="Sérum"),
        scenario_key="productbenefits",
        position=0,
        content=AdContent(hook="Accroche", primary_text="Texte", description="Desc", cta="Acheter"),
        image_path="serum.png",
        validated=True,
    )
    path = tmp_path / "ads.csv"
    export_csv([asset], path)
    with path.open(encoding="utf-8-sig") as handle:
        rows = list(csv.reader(handle))
    assert rows[0] == CSV_HEADER
    assert rows[1][0] == "7"
    assert rows[1][4] == "valide"
    assert rows[1][5] == "Accroche"


SHOPIFY_CSV = """Handle,Title,Published,Content,Vendor,Product Type,Variant Price,Image Src
serum-visage,Sérum visage,TRUE,<p>Peau hydratée.</p>,MaMarque,Beauty,29.00,https://cdn.shopify.com/serum.png
serum-visage,Sérum visage,TRUE,<p>Peau hydratée.</p>,MaMarque,Beauty,29.00,
casque-sans-fil,Casque sans fil,TRUE,,MaMarque,Audio,59.00,https://cdn.shopify.com/casque.png
"""


def test_import_products_csv_groups_variants(tmp_path: Path) -> None:
    path = tmp_path / "products.csv"
    path.write_text(SHOPIFY_CSV, encoding="utf-8")
    products = import_products_csv(path)
    assert len(products) == 2
    serum = next(product for product in products if product.handle == "serum-visage")
    assert serum.title == "Sérum visage"
    assert serum.description == "Peau hydratée."
    assert serum.price == "29.00"
    assert serum.image_url == "https://cdn.shopify.com/serum.png"
    assert len({product.id for product in products}) == 2


def test_generate_ads_from_products(tmp_path: Path) -> None:
    ollama = OllamaClient()
    product = Product(id=1, title="Sérum", image_url="")
    analysis = ProductAnalysis(scenarios=["productbenefits"])
    content = AdContent(hook="Accroche")
    with (
        patch.object(OllamaClient, "analyze_product", return_value=analysis),
        patch.object(OllamaClient, "generate_ad_content", return_value=content),
    ):
        assets = generate_ads(ollama, [product], "fr", tmp_path)
    assert len(assets) == 1
    assert assets[0].product.title == "Sérum"
    assert assets[0].content.hook == "Accroche"


def _png_bytes() -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (64, 64), (200, 100, 50)).save(buffer, "PNG")
    return buffer.getvalue()


def test_sd_txt2img_decodes_base64() -> None:
    client = StableDiffusionClient()
    encoded = base64.b64encode(_png_bytes()).decode()
    with patch("ads_pro.sd.requests.post", return_value=_response({"images": [encoded]})) as post:
        result = client.txt2img("a product photo")
    assert result == _png_bytes()
    assert post.call_args.kwargs["json"]["prompt"] == "a product photo"


def test_sd_unreachable_raises_readable_error() -> None:
    client = StableDiffusionClient()
    with patch("ads_pro.sd.requests.post", side_effect=requests.ConnectionError("refused")):
        with pytest.raises(SDError, match="AUTOMATIC1111"):
            client.txt2img("prompt")


def test_build_image_prompt_contains_product_and_scenario() -> None:
    product = Product(id=1, title="Casque sans fil")
    analysis = ProductAnalysis(visual_description="Casque noir avec coussinets.")
    prompt = build_image_prompt(product, analysis, "productintest")
    assert "Casque sans fil" in prompt
    assert "Casque noir" in prompt
    assert "testing or using the product" in prompt


def test_generate_ads_with_sd_and_progress(tmp_path: Path) -> None:
    ollama = OllamaClient()
    sd = StableDiffusionClient()
    product = Product(id=1, title="Sérum", image_url="")
    analysis = ProductAnalysis(scenarios=["productbenefits", "productpackaging"])
    content = AdContent(hook="Accroche")
    events = []
    with (
        patch.object(OllamaClient, "analyze_product", return_value=analysis),
        patch.object(OllamaClient, "generate_ad_content", return_value=content),
        patch.object(StableDiffusionClient, "txt2img", return_value=_png_bytes()),
    ):
        assets = generate_ads(
            ollama,
            [product],
            "fr",
            tmp_path,
            progress=lambda message, done, total: events.append((done, total)),
            sd=sd,
        )
    assert len(assets) == 2
    assert all(asset.image_path for asset in assets)
    assert all(Path(asset.image_path).exists() for asset in assets)
    assert events[-1] == (2, 2)
