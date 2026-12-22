"""Une génération d'ads lancée depuis l'app, et son exécution workflow."""

import uuid
from datetime import UTC, datetime

from sqlmodel import Field, SQLModel


class AdsProGeneration(SQLModel, table=True):
    __tablename__ = "ads_pro_generation"

    id: uuid.UUID = Field(primary_key=True, default_factory=uuid.uuid4)
    status: str = "running"
    language: str = "fr"
    workflow_execution_id: str | None = None
    error: str | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
