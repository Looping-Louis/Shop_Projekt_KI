"""Gemeinsamer Katalogzugriff für den Shop und weitere Anwendungen."""

import os
import re
from dataclasses import dataclass
from functools import lru_cache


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

    @property
    def total_cents(self) -> int | None:
        if self.item_price_cents is None or self.shipping_cents is None:
            return None
        return self.item_price_cents + self.shipping_cents


@dataclass(frozen=True)
class Catalog:
    products: dict[str, Product]
    _offers_by_product: dict[str, tuple[Offer, ...]]

    def offers_for(self, product_id: str) -> tuple[Offer, ...]:
        """Liefert Angebote nach Gesamtpreis, unbekannte Preise zuletzt."""
        return self._offers_by_product.get(product_id, ())

    def cheapest_total_cents(self, product_id: str) -> int | None:
        offers = self.offers_for(product_id)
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


def _read_delivery_days(record: dict) -> tuple[int, int] | None:
    days = record.get("delivery_days")
    if days is None:
        return None
    if (
        not isinstance(days, list)
        or len(days) != 2
        or any(type(day) is not int for day in days)
        or not 0 <= days[0] <= days[1]
    ):
        raise ValueError(f"Angebot {record['id']}: delivery_days erwartet [Minimum, Maximum].")
    return (days[0], days[1])


def _read_rating(record: dict) -> float | None:
    value = record.get("merchant_rating")
    if value is not None and (type(value) not in (int, float) or not 0 <= value <= 5):
        raise ValueError(f"Angebot {record['id']}: merchant_rating muss zwischen 0 und 5 liegen.")
    return value


def _offer_sort_key(offer: Offer) -> tuple[bool, int]:
    total = offer.total_cents
    return (total is None, 0 if total is None else total)


def _normalize_nested_offer(record: dict, product_id: str) -> dict:
    workdays = record.get("delivery_workdays")
    return {
        "id": record.get("id"),
        "product_id": product_id,
        "merchant": record.get("seller"),
        "item_price_cents": record.get("price_cents"),
        "shipping_cents": record.get("shipping_cents"),
        "delivery_days": [workdays, workdays] if workdays is not None else None,
        "merchant_rating": record.get("seller_rating"),
        "features": record.get("attributes"),
    }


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


def load_catalog() -> Catalog:
    """Liest den aktuellen Katalog aus MongoDB Atlas."""
    data = _get_collection().find_one(
        {"products": {"$exists": True}},
        {"_id": 0},
    )
    if data is None:
        raise ValueError("Kein Katalog-Dokument mit 'products' gefunden.")
    if not isinstance(data.get("products"), list):
        raise ValueError("Das Feld 'products' muss eine Liste sein.")
    if not isinstance(data.get("offers", []), list):
        raise ValueError("Das Feld 'offers' muss eine Liste sein.")

    products: dict[str, Product] = {}
    grouped_offers: dict[str, list[Offer]] = {}
    offer_records = list(data.get("offers", []))
    for record in data["products"]:
        product_id = _read_id(record, "id")
        if product_id in products:
            raise ValueError(f"Doppelte Produkt-ID: {product_id}")
        features = {**(record.get("attributes") or {}), **(record.get("features") or {})}
        if record.get("brand"):
            features.setdefault("brand", record["brand"])
        products[product_id] = Product(
            id=product_id,
            name=record.get("name"),
            description=record.get("description"),
            features=features,
        )
        grouped_offers[product_id] = []
        offer_records.extend(
            _normalize_nested_offer(offer, product_id) for offer in record.get("offers", [])
        )

    offer_ids: set[str] = set()
    for record in offer_records:
        offer_id = _read_id(record, "id")
        product_id = _read_id(record, "product_id")
        if offer_id in offer_ids:
            raise ValueError(f"Doppelte Angebots-ID: {offer_id}")
        if product_id not in products:
            raise ValueError(f"Angebot {offer_id} verweist auf unbekanntes Produkt {product_id}.")
        offer_ids.add(offer_id)
        grouped_offers[product_id].append(
            Offer(
                id=offer_id,
                product_id=product_id,
                merchant=record.get("merchant"),
                item_price_cents=_read_cents(record, "item_price_cents"),
                shipping_cents=_read_cents(record, "shipping_cents"),
                delivery_days=_read_delivery_days(record),
                merchant_rating=_read_rating(record),
                features=record.get("features") or {},
            )
        )

    return Catalog(
        products=products,
        _offers_by_product={
            product_id: tuple(sorted(offers, key=_offer_sort_key))
            for product_id, offers in grouped_offers.items()
        },
    )
