"""Import de produits depuis un export CSV Shopify (Produits → Exporter)."""

import csv
from pathlib import Path

from .models import Product
from .shopify import strip_html


def import_products_csv(path: Path) -> list[Product]:
    """Importe les produits d'un CSV d'export Shopify.

    Le CSV Shopify a une ligne par variante : on regroupe par Handle et on garde
    la première valeur non vide pour le prix et l'image.
    """
    products: dict[str, Product] = {}
    with path.open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            handle = (row.get("Handle") or "").strip()
            title = (row.get("Title") or "").strip()
            if not handle and not title:
                continue
            key = handle or title
            image_url = (row.get("Image Src") or "").strip()
            price = (row.get("Variant Price") or "").strip()
            if key in products:
                product = products[key]
                if not product.image_url and image_url:
                    product.image_url = image_url
                if not product.price and price:
                    product.price = price
                continue
            products[key] = Product(
                id=len(products) + 1,
                title=title or handle,
                handle=handle,
                description=strip_html(row.get("Content") or ""),
                product_type=(row.get("Product Type") or "").strip(),
                vendor=(row.get("Vendor") or "").strip(),
                price=price,
                image_url=image_url,
            )
    return list(products.values())
