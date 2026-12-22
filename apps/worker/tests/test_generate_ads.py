"""Tests du workflow generate_ads : orchestration avec activities mockées, prompts et validation."""

from unittest.mock import AsyncMock

import pytest

from worker.workflows import generate_ads


def _product() -> generate_ads.ShopifyProduct:
    return generate_ads.ShopifyProduct(
        shopify_product_id=1,
        title="Sérum visage",
        description="Sérum hydratant à l'acide hyaluronique.",
        product_type="Beauty",
        vendor="MaMarque",
        price="29.00",
        currency="EUR",
    )


def _analysis() -> generate_ads.ProductAnalysis:
    return generate_ads.ProductAnalysis(
        product_type="Beauty",
        testable_in_video=True,
        visual_description="Flacon ambré avec pipette noire et étiquette crème.",
        scenarios=["productbenefits", "productintest"],
    )


def _content() -> generate_ads.AdContent:
    return generate_ads.AdContent(
        hook="Hydratation intense",
        primary_text="Ton sérum préféré en format voyage.",
        description="Acide hyaluronique pour une peau repulpée.",
        cta="Découvrir",
        ugc_script="Plan 1 : ouverture du flacon. Voice-over : …",
    )


@pytest.mark.asyncio
async def test_workflow_orchestrates_scenarios(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        generate_ads, "shopify_get_products", AsyncMock(return_value=[_product()])
    )
    monkeypatch.setattr(
        generate_ads, "create_image_agent", AsyncMock(return_value="ag_123")
    )
    monkeypatch.setattr(
        generate_ads, "analyze_product", AsyncMock(return_value=_analysis())
    )
    image = AsyncMock(return_value="file_123")
    monkeypatch.setattr(generate_ads, "generate_scenario_image", image)
    monkeypatch.setattr(
        generate_ads, "generate_ad_content", AsyncMock(return_value=_content())
    )

    output = await generate_ads.GenerateAdsWorkflow()._generate(
        generate_ads.GenerateAdsInput(generation_id="g1", product_ids=[1], language="fr")
    )

    assert len(output.products) == 1
    product = output.products[0]
    assert product.shopify_product_id == 1
    assert product.testable_in_video is True
    assert [scenario.scenario_key for scenario in product.scenarios] == [
        "productbenefits",
        "productintest",
    ]
    first = product.scenarios[0]
    assert first.position == 0
    assert first.image_file_id == "file_123"
    assert first.content.hook == "Hydratation intense"
    assert first.content.ugc_script is not None
    assert image.await_count == 2


@pytest.mark.asyncio
async def test_workflow_fails_when_no_product(monkeypatch: pytest.MonkeyPatch) -> None:
    import mistralai.workflows as workflows

    monkeypatch.setattr(
        generate_ads, "shopify_get_products", AsyncMock(return_value=[])
    )
    with pytest.raises(workflows.WorkflowError):
        await generate_ads.GenerateAdsWorkflow()._generate(
            generate_ads.GenerateAdsInput(generation_id="g1", product_ids=[999])
        )


def test_analysis_keeps_only_known_scenarios() -> None:
    analysis = generate_ads.ProductAnalysis(
        product_type="Accessoire",
        testable_in_video=False,
        visual_description="Sac en toile.",
        scenarios=["productpackaging", "not_a_scenario"],
    )
    assert analysis.scenarios == ["productpackaging"]


def test_analysis_defaults_when_nothing_known() -> None:
    analysis = generate_ads.ProductAnalysis(
        product_type="Autre",
        testable_in_video=False,
        visual_description="Objet.",
        scenarios=["not_a_scenario"],
    )
    assert analysis.scenarios == ["productbenefits"]


def test_image_prompt_is_natural_and_product_faithful() -> None:
    prompt = generate_ads.build_image_prompt(
        _product(), _analysis(), "beforeafter", "fr"
    )
    assert "Sérum visage" in prompt
    assert "Flacon ambré" in prompt
    assert "avant / après" in prompt
    assert "lumière naturelle" in prompt
    assert "fr" in prompt
