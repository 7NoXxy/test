"""Tests unitaires des routes ads-pro (sans base de données)."""

import uuid

import pytest
from pydantic import ValidationError

from api.routers.api.v1.assets import asset_out
from api.routers.api.v1.generations import GenerateRequest
from api.routers.api.v1.products import _plain_text
from db.models.ads_pro_asset import AdsProAsset


def test_plain_text_strips_html() -> None:
    assert _plain_text("<p>Peau <strong>hydratée</strong>.</p>") == "Peau hydratée ."


def test_plain_text_collapses_whitespace() -> None:
    assert _plain_text("<div>  a  b\n c </div>") == "a b c"


def test_generate_request_requires_a_product() -> None:
    with pytest.raises(ValidationError):
        GenerateRequest(product_ids=[])


def test_generate_request_defaults_to_french() -> None:
    assert GenerateRequest(product_ids=[1]).language == "fr"


def test_asset_out_maps_the_model() -> None:
    asset = AdsProAsset(
        generation_id=uuid.uuid4(),
        shopify_product_id=7,
        product_title="Sérum",
        scenario_key="productbenefits",
        position=0,
        content={"hook": "Accroche", "image_file_id": "file_1"},
    )
    out = asset_out(asset)
    assert out.shopify_product_id == 7
    assert out.content["image_file_id"] == "file_1"
    assert out.status == "draft"
