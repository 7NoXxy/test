"""Modèles de données de l'app ads-pro desktop."""

from dataclasses import dataclass, field


@dataclass
class Product:
    id: int
    title: str
    handle: str = ""
    description: str = ""
    product_type: str = ""
    vendor: str = ""
    price: str = ""
    currency: str = ""
    image_url: str = ""


@dataclass
class ProductAnalysis:
    product_type: str = ""
    testable_in_video: bool = False
    visual_description: str = ""
    scenarios: list[str] = field(default_factory=list)


@dataclass
class AdContent:
    hook: str = ""
    primary_text: str = ""
    description: str = ""
    cta: str = ""
    ugc_script: str | None = None


@dataclass
class AdAsset:
    product: Product
    scenario_key: str
    position: int
    content: AdContent
    image_path: str = ""
    validated: bool = False
