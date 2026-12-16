"""Liest den Produktkatalog für die Website (app.py) und den MCP-Server (mcp_server.py).

Website und MCP-Server sind getrennte Prozesse, lokal wie auf Render. Jeder importiert dieses
Modul selbst und ruft load_catalog() bei jeder Anfrage neu auf. Die Daten werden nicht
zwischengespeichert, nur die MongoDB-Verbindung wird wiederverwendet. Gemeinsam sind also der
Code und die Datenquelle, nicht ein Prozess oder ein Datenstand im Speicher. Beide zeigen
dieselben Daten, solange sie mit derselben Quelle laufen (siehe catalog_source).
scripts/demo_check.py prüft das für alle Produkte.

Der Agent (agent.py) nutzt dieses Modul nicht. Er bekommt die Daten nur über die MCP-Tools.

Datenquellen:
- mongodb (Standard): das Katalogdokument in MongoDB Atlas, Live-Quelle der Dienste auf Render.
- json: derselbe Aufbau aus einer Datei, Standard tests/fixtures/demo_catalog.json. Dient für
  Tests ohne Zugangsdaten, die Offline-Demo und Versuchsreihen mit festem Datenstand.

Das Dokument enthält die Liste "products", jedes Produkt seine Angebote in "offers".
"""

import json
import os
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path


DEMO_CATALOG_PATH = Path(__file__).resolve().parent / "tests" / "fixtures" / "demo_catalog.json"
AVAILABILITY_VALUES = {"in_stock": True, "out_of_stock": False}
FeatureValue = str | int | float | bool | None


@dataclass(frozen=True)
class Product:
    id: str
    name: str | None
    description: str | None
    features: dict[str, FeatureValue]


@dataclass(frozen=True)
class Offer:
    id: str
    product_id: str
    merchant: str | None
    item_price_cents: int | None
    shipping_cents: int | None
    delivery_days: tuple[int, int] | None
    merchant_rating: float | None
    features: dict[str, FeatureValue]
    # True = lieferbar, False = ausverkauft, None = keine Angabe.
    in_stock: bool | None = None

    @property
    def total_cents(self) -> int | None:
        if self.item_price_cents is None or self.shipping_cents is None:
            return None
        return self.item_price_cents + self.shipping_cents


@dataclass(frozen=True)
class Catalog:
    products: dict[str, Product]
    _offers_by_product: dict[str, tuple[Offer, ...]]
    category: str | None = None

    def offers_for(self, product_id: str) -> tuple[Offer, ...]:
        """Liefert Angebote nach Gesamtpreis, unbekannte Preise zuletzt."""
        return self._offers_by_product.get(product_id, ())

    def cheapest_total_cents(self, product_id: str) -> int | None:
        """Günstigster bekannter Gesamtpreis unter den nicht ausverkauften Angeboten."""
        offers = [offer for offer in self.offers_for(product_id) if offer.in_stock is not False]
        return offers[0].total_cents if offers else None


def _read_id(record: dict, field: str) -> str:
    value = record.get(field)
    if not isinstance(value, str) or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]*", value):
        raise ValueError(f"{field} muss eine URL-taugliche ID sein.")
    return value


def _read_cents(record: dict, field: str) -> int | None:
    value = record.get(field)
    if value is not None and (type(value) is not int or value < 0):
        raise ValueError(f"Angebot {record['id']}: {field} muss ein ganzer Centbetrag sein.")
    return value


def _read_availability(record: dict, delivery_days: tuple[int, int] | None) -> bool | None:
    value = record.get("availability")
    if value is None:
        # Ältere Katalogstände haben kein Feld availability. Eine bekannte Lieferzeit gilt
        # dann als Hinweis auf Lieferbarkeit (seit 14.12.2026, siehe docs/agent.md).
        return True if delivery_days is not None else None
    if value not in AVAILABILITY_VALUES:
        raise ValueError(f"Angebot {record['id']}: availability muss in_stock oder out_of_stock sein.")
    return AVAILABILITY_VALUES[value]


def _read_delivery_days(record: dict) -> tuple[int, int] | None:
    # Die Daten kennen nur ganze Werktage. Als (min, max) gespeichert, weil Website und
    # MCP-Server die Lieferzeit als Spanne ausgeben (delivery_days_min/_max).
    days = record.get("delivery_workdays")
    if days is None:
        return None
    if type(days) is not int or days < 0:
        raise ValueError(f"Angebot {record['id']}: delivery_workdays muss eine ganze Zahl ab 0 sein.")
    return (days, days)


def _read_rating(record: dict) -> float | None:
    value = record.get("seller_rating")
    if value is not None and (type(value) not in (int, float) or not 0 <= value <= 5):
        raise ValueError(f"Angebot {record['id']}: seller_rating muss zwischen 0 und 5 liegen.")
    return value


def _offer_sort_key(offer: Offer) -> tuple[bool, int]:
    total = offer.total_cents
    return (total is None, 0 if total is None else total)


def _read_offer(record: dict, product_id: str) -> Offer:
    offer_id = _read_id(record, "id")
    delivery_days = _read_delivery_days(record)
    return Offer(
        id=offer_id,
        product_id=product_id,
        merchant=record.get("seller"),
        item_price_cents=_read_cents(record, "price_cents"),
        shipping_cents=_read_cents(record, "shipping_cents"),
        delivery_days=delivery_days,
        merchant_rating=_read_rating(record),
        features=record.get("attributes") or {},
        in_stock=_read_availability(record, delivery_days),
    )


@lru_cache(maxsize=1)
def _get_collection():
    """Erstellt die MongoDB-Verbindung einmal und verwendet sie wieder."""
    uri = os.environ.get("MONGODB_URI")
    if not uri:
        raise RuntimeError("MONGODB_URI fehlt.")

    from pymongo import MongoClient

    client = MongoClient(uri, serverSelectionTimeoutMS=5000)
    database = os.environ.get("MONGODB_DATABASE", "Nanopoulus_Projekt")
    collection = os.environ.get("MONGODB_COLLECTION", "Thema1")
    return client[database][collection]


def catalog_source() -> str:
    """Gewählte Datenquelle aus CATALOG_SOURCE: "mongodb" (Standard) oder "json".

    Jeder Prozess liest seine eigene Umgebung. Website und MCP-Server zeigen nur dann denselben
    Katalog, wenn beide mit denselben Werten laufen: bei json dieselbe Datei (CATALOG_PATH), bei
    mongodb dieselbe Datenbank und Collection. Der Agent reicht diese Variablen an den MCP-Server
    weiter, den er über stdio startet.
    """
    source = os.environ.get("CATALOG_SOURCE", "mongodb").strip().lower()
    if source not in ("mongodb", "json"):
        raise RuntimeError("CATALOG_SOURCE muss 'mongodb' oder 'json' sein.")
    return source


def _read_document() -> dict | None:
    if catalog_source() == "json":
        path = Path(os.environ.get("CATALOG_PATH", DEMO_CATALOG_PATH))
        with path.open(encoding="utf-8") as file:
            return json.load(file)
    return _get_collection().find_one(
        {"products": {"$exists": True}},
        {"_id": 0},
    )


def load_catalog() -> Catalog:
    """Liest den aktuellen Katalog aus MongoDB Atlas oder der lokalen JSON-Datei."""
    data = _read_document()
    if data is None:
        raise ValueError("Kein Katalog-Dokument mit 'products' gefunden.")
    if not isinstance(data.get("products"), list):
        raise ValueError("Das Feld 'products' muss eine Liste sein.")

    products: dict[str, Product] = {}
    offers_by_product: dict[str, tuple[Offer, ...]] = {}
    offer_ids: set[str] = set()
    for record in data["products"]:
        product_id = _read_id(record, "id")
        if product_id in products:
            raise ValueError(f"Doppelte Produkt-ID: {product_id}")
        if not isinstance(record.get("offers", []), list):
            raise ValueError(f"Produkt {product_id}: 'offers' muss eine Liste sein.")
        features = dict(record.get("attributes") or {})
        if record.get("brand"):
            features.setdefault("brand", record["brand"])
        products[product_id] = Product(
            id=product_id,
            name=record.get("name"),
            description=record.get("description"),
            features=features,
        )
        offers = [_read_offer(offer, product_id) for offer in record.get("offers", [])]
        for offer in offers:
            if offer.id in offer_ids:
                raise ValueError(f"Doppelte Angebots-ID: {offer.id}")
            offer_ids.add(offer.id)
        offers_by_product[product_id] = tuple(sorted(offers, key=_offer_sort_key))

    return Catalog(products=products, _offers_by_product=offers_by_product, category=data.get("category"))
