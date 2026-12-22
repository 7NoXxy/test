"""Cache en lecture du catalogue Shopify : l'app ne modifie jamais Shopify."""

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import JSON, Column
from sqlmodel import Field, SQLModel


class AdsProProduct(SQLModel, table=True):
    __tablename__ = "ads_pro_product"

    shopify_product_id: int = Field(primary_key=True)
    title: str = ""
    handle: str = ""
    description: str = ""
    product_type: str = ""
    vendor: str = ""
    price: str = ""
    currency: str = ""
    image_url: str = ""
    raw: dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
