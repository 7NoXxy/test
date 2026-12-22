"""Schemas partagés des routes ads-pro, patch de relecture et image d'un asset."""

import uuid
from datetime import UTC, datetime
from typing import Any, Literal

import httpx
from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel

from db import get_session_maker
from db.models.ads_pro_asset import AdsProAsset
from env.mistral import env as mistral_env

router = APIRouter()

EDITABLE_CONTENT_KEYS = ("hook", "primary_text", "description", "cta", "ugc_script")


class AssetOut(BaseModel):
    id: uuid.UUID
    shopify_product_id: int
    product_title: str
    scenario_key: str
    position: int
    content: dict[str, Any]
    status: str


class AssetPatch(BaseModel):
    content: dict[str, Any] | None = None
    status: Literal["draft", "validated"] | None = None


def asset_out(asset: AdsProAsset) -> AssetOut:
    return AssetOut(
        id=asset.id,
        shopify_product_id=asset.shopify_product_id,
        product_title=asset.product_title,
        scenario_key=asset.scenario_key,
        position=asset.position,
        content=asset.content,
        status=asset.status,
    )


@router.patch("/{asset_id}", response_model=AssetOut)
async def patch_asset(asset_id: uuid.UUID, payload: AssetPatch) -> AssetOut:
    session_maker = get_session_maker()
    async with session_maker() as session:
        asset = await session.get(AdsProAsset, asset_id)
        if asset is None:
            raise HTTPException(status_code=404, detail="asset_introuvable")
        if payload.content is not None:
            content = dict(asset.content)
            for key in EDITABLE_CONTENT_KEYS:
                if key in payload.content:
                    content[key] = payload.content[key]
            asset.content = content
        if payload.status is not None:
            asset.status = payload.status
        asset.updated_at = datetime.now(UTC)
        session.add(asset)
        await session.commit()
        await session.refresh(asset)
        return asset_out(asset)


@router.get("/{asset_id}/image")
async def asset_image(asset_id: uuid.UUID) -> Response:
    """Sert l'image générée (fichier Mistral) associée à l'asset, en proxy avec cache."""
    session_maker = get_session_maker()
    async with session_maker() as session:
        asset = await session.get(AdsProAsset, asset_id)
        if asset is None:
            raise HTTPException(status_code=404, detail="asset_introuvable")
        file_id = asset.content.get("image_file_id")
    if not file_id:
        raise HTTPException(status_code=404, detail="image_indisponible")
    if not mistral_env.mistral_api_key:
        raise HTTPException(status_code=503, detail="mistral_non_configure")
    base_url = (mistral_env.mistral_base_url or "https://api.mistral.ai").rstrip("/")
    try:
        async with httpx.AsyncClient(base_url=base_url, timeout=60) as client:
            response = await client.get(
                f"/v1/files/{file_id}/content",
                headers={"Authorization": f"Bearer {mistral_env.mistral_api_key}"},
            )
            response.raise_for_status()
    except httpx.HTTPError as error:
        raise HTTPException(status_code=502, detail=f"image_indisponible: {error}") from error
    return Response(
        content=response.content,
        media_type="image/png",
        headers={"Cache-Control": "public, max-age=86400"},
    )
