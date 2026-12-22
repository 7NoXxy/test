"""Export CSV des ads generes (UTF-8 avec BOM pour Excel)."""

import csv
from pathlib import Path

from .models import AdAsset

CSV_HEADER = [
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
    "image",
]


def export_csv(assets: list[AdAsset], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.writer(handle)
        writer.writerow(CSV_HEADER)
        for asset in assets:
            content = asset.content
            writer.writerow(
                [
                    asset.product.id,
                    asset.product.title,
                    asset.scenario_key,
                    asset.position,
                    "valide" if asset.validated else "brouillon",
                    content.hook,
                    content.primary_text,
                    content.description,
                    content.cta,
                    content.ugc_script or "",
                    asset.image_path,
                ]
            )
