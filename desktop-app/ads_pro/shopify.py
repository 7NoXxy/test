"""Client Shopify Admin API en lecture seule (produits)."""

import re

import requests

from .models import Product

API_VERSION = "2025-01"


class ShopifyError(Exception):
    """Erreur Shopify lisible par l'utilisateur."""


def strip_html(html: str) -> str:
    text = re.sub(r"<[^>]+>", " ", html or "")
    return re.sub(r"\s+", " ", text).strip()


class ShopifyClient:
    def __init__(self, store_url: str, access_token: str, timeout: int = 30) -> None:
        base_url = (store_url or "").strip().rstrip("/")
        if not base_url.startswith("https://"):
            raise ShopifyError("URL de boutique invalide : https://ta-boutique.myshopify.com attendu")
        if not access_token:
            raise ShopifyError("Token Admin API manquant (onglet Réglages)")
        self.base_url = base_url
        self.access_token = access_token
        self.timeout = timeout

    def _get(self, path: str, params: dict | None = None) -> dict:
        try:
            response = requests.get(
                f"{self.base_url}{path}",
                headers={"X-Shopify-Access-Token": self.access_token},
                params=params,
                timeout=self.timeout,
            )
        except requests.RequestException as error:
            raise ShopifyError(f"Boutique injoignable : {error}") from error
        if response.status_code == 404:
            raise ShopifyError("Ressource introuvable (404)")
        if response.status_code in (401, 403):
            raise ShopifyError("Token invalide ou scope insuffisant (401/403)")
        try:
            response.raise_for_status()
        except requests.HTTPError as error:
            raise ShopifyError(f"Erreur Shopify {response.status_code}") from error
        return response.json()

    def list_products(self, limit: int = 250) -> list[Product]:
        data = self._get(f"/admin/api/{API_VERSION}/products.json", params={"limit": limit, "status": "any"})
        return [self._to_product(item) for item in data.get("products", [])]

    def get_product(self, product_id: int) -> Product:
        data = self._get(f"/admin/api/{API_VERSION}/products/{product_id}.json")
        return self._to_product(data["product"])

    @staticmethod
    def _to_product(item: dict) -> Product:
        images = item.get("images") or []
        image_url = (item.get("image") or {}).get("src") or (images[0].get("src") if images else "") or ""
        variants = item.get("variants") or []
        return Product(
            id=item["id"],
            title=item.get("title") or "",
            handle=item.get("handle") or "",
            description=strip_html(item.get("body_html") or ""),
            product_type=item.get("product_type") or "",
            vendor=item.get("vendor") or "",
            price=str(variants[0].get("price") or "") if variants else "",
            currency=item.get("currency") or "",
            image_url=image_url,
        )
