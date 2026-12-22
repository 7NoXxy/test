"""GET /api/v1/products : catalogue Shopify mis en cache Postgres, rafraîchi à la demande.

Shopify reste en lecture seule. Sans configuration Shopify, le cache déjà rempli reste servi.
"""

import re
from datetime import UTC, datetime
from typing import Annotated, Any

import httpx
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel
from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

from db import get_session_maker
from db.models.ads_pro_product import AdsProProduct
from env.shopify import env as shopify_env

router = APIRouter()

_API_VERSION = "2025-01"


class ProductOut(BaseModel):
    shopify_product_id: int
    title: str
    handle: str
    product_type: str
    vendor: str
    price: str
    currency: str
    image_url: str
    description: str


def _configured() -> bool:
    store_url = shopify_env.shopify_store_url or ""
    return store_url.startswith("https://") and bool(shopify_env.shopify_admin_token)


def _plain_text(html: str) -> str:
    text = re.sub(r"<[^>]+>", " ", html or "")
    return re.sub(r"\s+", " ", text).strip()


def _product_out(product: AdsProProduct) -> ProductOut:
    return ProductOut(
        shopify_product_id=product.shopify_product_id,
        title=product.title,
        handle=product.handle,
        product_type=product.product_type,
        vendor=product.vendor,
        price=product.price,
        currency=product.currency,
        image_url=product.image_url,
        description=product.description,
    )


async def _refresh_cache(session: AsyncSession) -> None:
    base_url = (shopify_env.shopify_store_url or "").rstrip("/")
    async with httpx.AsyncClient(
        base_url=base_url,
        timeout=30,
        headers={"X-Shopify-Access-Token": shopify_env.shopify_admin_token},
    ) as client:
        response = await client.get(f"/admin/api/{_API_VERSION}/products.json", params={"limit": 250})
        response.raise_for_status()
        data = response.json()
    for item in data.get("products", []):
        images = item.get("images") or []
        image_url = (item.get("image") or {}).get("src") or (images[0].get("src") if images else "") or ""
        variants = item.get("variants") or []
        product = await session.get(AdsProProduct, item["id"])
        if product is None:
            product = AdsProProduct(shopify_product_id=item["id"])
            session.add(product)
        product.title = item.get("title") or ""
        product.handle = item.get("handle") or ""
        product.description = _plain_text(item.get("body_html") or "")
        product.product_type = item.get("product_type") or ""
        product.vendor = item.get("vendor") or ""
        product.price = str(variants[0].get("price") or "") if variants else ""
        product.currency = item.get("currency") or ""
        product.image_url = image_url
        product.raw = item
        product.updated_at = datetime.now(UTC)
    await session.commit()


@router.get("", response_model=list[ProductOut])
async def list_products(refresh: Annotated[bool, Query()] = False) -> list[ProductOut]:
    session_maker = get_session_maker()
    async with session_maker() as session:
        result = await session.execute(select(AdsProProduct).order_by(AdsProProduct.title))
        products = list(result.scalars().all())
        if refresh or not products:
            if not _configured():
                if products:
                    return [_product_out(product) for product in products]
                raise HTTPException(
                    status_code=503,
                    detail="shopify_non_configure: renseigne SHOPIFY_STORE_URL et SHOPIFY_ADMIN_TOKEN",
                )
            try:
                await _refresh_cache(session)
            except httpx.HTTPError as error:
                if products:
                    return [_product_out(product) for product in products]
                raise HTTPException(status_code=502, detail=f"shopify_injoignable: {error}") from error
            result = await session.execute(select(AdsProProduct).order_by(AdsProProduct.title))
            products = list(result.scalars().all())
        return [_product_out(product) for product in products]
