"""Routes /api/v1/generations : lancement, suivi et export CSV des générations d'ads.

L'API possède Postgres ; le worker exécute le workflow `generate_ads`. Quand une exécution se
termine, son résultat est validé (`GenerateAdsOutput`) puis synchronisé en assets relus dans l'app.
"""

import csv
import io
import uuid
from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, Field
from sqlmodel import delete, select

from api.routers.api.v1.assets import AssetOut, asset_out
from db import get_session_maker
from db.models.ads_pro_asset import AdsProAsset
from db.models.ads_pro_generation import AdsProGeneration
from mistralai_capabilities.workflows.client import get_client, start_workflow
from worker.workflows.generate_ads import GenerateAdsInput, GenerateAdsOutput, GenerateAdsWorkflow

router = APIRouter()

_TERMINAL_FAILURES = {"FAILED", "CANCELED", "TERMINATED"}


class GenerateRequest(BaseModel):
    product_ids: list[int] = Field(min_length=1)
    language: str = "fr"


class GenerationOut(BaseModel):
    id: uuid.UUID
    status: str
    language: str
    error: str | None = None
    assets: list[AssetOut]


def _generation_out(generation: AdsProGeneration, assets: list[AdsProAsset]) -> GenerationOut:
    return GenerationOut(
        id=generation.id,
        status=generation.status,
        language=generation.language,
        error=generation.error,
        assets=[asset_out(asset) for asset in assets],
    )


async def _load_assets(session: Any, generation_id: uuid.UUID) -> list[AdsProAsset]:
    result = await session.execute(
        select(AdsProAsset)
        .where(AdsProAsset.generation_id == generation_id)
        .order_by(AdsProAsset.shopify_product_id, AdsProAsset.position)
    )
    return list(result.scalars().all())


async def _sync_execution(generation: AdsProGeneration, session: Any) -> None:
    """Passe la génération à son statut terminal et synchronise le résultat du workflow."""
    if not generation.workflow_execution_id:
        return
    client = await get_client()
    execution = await client.workflows.executions.get_workflow_execution_async(
        execution_id=generation.workflow_execution_id
    )
    status = str(execution.status)
    if status == "RUNNING":
        return
    generation.updated_at = datetime.now(UTC)
    if status == "COMPLETED":
        try:
            output = GenerateAdsOutput.model_validate(execution.result)
        except ValueError as error:
            generation.status = "failed"
            generation.error = f"resultat_invalide: {error}"
            await session.commit()
            return
        await session.execute(delete(AdsProAsset).where(AdsProAsset.generation_id == generation.id))
        for product in output.products:
            for scenario in product.scenarios:
                content: dict[str, Any] = scenario.content.model_dump()
                content["image_file_id"] = scenario.image_file_id
                content["image_prompt"] = scenario.image_prompt
                session.add(
                    AdsProAsset(
                        generation_id=generation.id,
                        shopify_product_id=product.shopify_product_id,
                        product_title=product.title,
                        scenario_key=scenario.scenario_key,
                        position=scenario.position,
                        content=content,
                    )
                )
        generation.status = "succeeded"
    elif status in _TERMINAL_FAILURES:
        generation.status = "failed"
        generation.error = f"execution_{status.lower()}"
    await session.commit()


@router.post("", response_model=GenerationOut, status_code=202)
async def create_generation(payload: GenerateRequest) -> GenerationOut:
    session_maker = get_session_maker()
    async with session_maker() as session:
        generation = AdsProGeneration(language=payload.language)
        session.add(generation)
        await session.commit()
        await session.refresh(generation)
        try:
            run = await start_workflow(
                GenerateAdsWorkflow,
                GenerateAdsInput(
                    generation_id=str(generation.id),
                    product_ids=payload.product_ids,
                    language=payload.language,
                ),
                wait_for_result=False,
                execution_id=str(generation.id),
            )
        except Exception as error:
            generation.status = "failed"
            generation.error = f"demarrage_impossible: {error}"[:500]
            await session.commit()
            raise HTTPException(status_code=502, detail=generation.error) from error
        generation.workflow_execution_id = run.execution_id
        await session.commit()
        await session.refresh(generation)
        return _generation_out(generation, [])


@router.get("/{generation_id}", response_model=GenerationOut)
async def get_generation(generation_id: uuid.UUID) -> GenerationOut:
    session_maker = get_session_maker()
    async with session_maker() as session:
        generation = await session.get(AdsProGeneration, generation_id)
        if generation is None:
            raise HTTPException(status_code=404, detail="generation_introuvable")
        if generation.status == "running":
            await _sync_execution(generation, session)
            await session.refresh(generation)
        return _generation_out(generation, await _load_assets(session, generation.id))


@router.get("/{generation_id}/export")
async def export_generation(generation_id: uuid.UUID) -> Response:
    session_maker = get_session_maker()
    async with session_maker() as session:
        generation = await session.get(AdsProGeneration, generation_id)
        if generation is None:
            raise HTTPException(status_code=404, detail="generation_introuvable")
        if generation.status == "running":
            await _sync_execution(generation, session)
        assets = await _load_assets(session, generation.id)
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(
        [
            "id_asset",
            "id_produit",
            "titre_produit",
            "scenario",
            "position",
            "statut",
            "accroche",
            "texte_principal",
            "description",
            "cta",
            "script_ugc",
            "image_file_id",
            "image_prompt",
        ]
    )
    for asset in assets:
        content = asset.content
        writer.writerow(
            [
                str(asset.id),
                asset.shopify_product_id,
                asset.product_title,
                asset.scenario_key,
                asset.position,
                asset.status,
                content.get("hook") or "",
                content.get("primary_text") or "",
                content.get("description") or "",
                content.get("cta") or "",
                content.get("ugc_script") or "",
                content.get("image_file_id") or "",
                content.get("image_prompt") or "",
            ]
        )
    return Response(
        content="\ufeff" + buffer.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="ads-pro-{generation_id}.csv"'},
    )
