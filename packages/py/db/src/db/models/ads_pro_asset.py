"""Un scenario décliné en ad : image générée, textes optimisés, script UGC optionnel.

``content`` porte les champs éditables à la relecture (hook, primary_text, description, cta,
ugc_script) et les champs techniques (image_file_id, image_prompt).
"""

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import JSON, Column
from sqlmodel import Field, SQLModel


class AdsProAsset(SQLModel, table=True):
    __tablename__ = "ads_pro_asset"

    id: uuid.UUID = Field(primary_key=True, default_factory=uuid.uuid4)
    generation_id: uuid.UUID = Field(index=True)
    shopify_product_id: int = Field(index=True)
    product_title: str = ""
    scenario_key: str = ""
    position: int = 0
    content: dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON, nullable=False))
    status: str = "draft"
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
