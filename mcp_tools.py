"""Fachlogik der MCP-Tools, unabhängig vom MCP-SDK.

Aufteilung (Begründung in docs/lernweg.md):
- catalog.py      liest die Daten. Die Website nutzt dasselbe Modul in ihrem eigenen Prozess
                  und liest damit dieselbe Quelle.
- mcp_tools.py    (diese Datei) macht daraus strukturierte, JSON-taugliche Antworten.
                  Hier und nicht in den Rohdaten wird z. B. der Gesamtpreis berechnet.
- mcp_server.py   legt fest, WELCHE Funktionen mit WELCHEN Beschreibungen und Parametern
                  als Tools angeboten werden (Variante A oder B).

Die Funktionen verändern nie Daten. Fehler werden als ShopToolError gemeldet; der Server
übersetzt sie je nach Variante in eine knappe oder eine ausführliche Fehlermeldung.
"""

import re

from catalog import Catalog, Offer, Product

MAX_RESULTS_LIMIT = 50


class ShopToolError(Exception):
    """Erwarteter Fehler (unbekannte ID, ungültiger Parameter), kein Programmfehler."""

    def __init__(self, kind: str, **details):
        super().__init__(kind)
        self.kind = kind  # "unknown_product" oder "invalid_argument"
        self.details = details


def _euro(cents: int | None) -> float | None:
    # Cent-Beträge werden erst hier in Euro umgerechnet; Feldnamen tragen die Einheit (_eur).
    return None if cents is None else round(cents / 100, 2)


def _availability(offer: Offer) -> str:
    return {True: "in_stock", False: "out_of_stock"}.get(offer.in_stock, "unknown")


def _offer_fields(offer: Offer, with_total: bool) -> dict:
    """Ein Angebot als Tool-Antwort. Der Gesamtpreis ist einer der Unterschiede zwischen A und B."""
    fields = {
        "offer_id": offer.id,
        "seller": offer.merchant,
        "price_eur": _euro(offer.item_price_cents),
        "shipping_eur": _euro(offer.shipping_cents),
    }
    if with_total:
        fields["total_price_eur"] = _euro(offer.total_cents)
    days = offer.delivery_days
    return {
        **fields,
        # In beiden Varianten gleich: Lieferzeit in Werktagen als Spanne (in den Daten min = max).
        "delivery_days_min": days[0] if days else None,
        "delivery_days_max": days[1] if days else None,
        "seller_rating": offer.merchant_rating,
        "availability": _availability(offer),
        "attributes": offer.features,
    }


def _get_product(catalog: Catalog, product_id: str) -> Product:
    product = catalog.products.get(product_id.strip())
    if product is None:
        raise ShopToolError("unknown_product", product_id=product_id)
    return product


def _split_brand(product: Product) -> tuple[str | None, dict]:
    # catalog.py legt die Marke zusätzlich in features ab; für die Tools trennen wir sie.
    attributes = {key: value for key, value in product.features.items() if key != "brand"}
    return product.features.get("brand"), attributes


# ---------------------------------------------------------------------------
# Gemeinsam für beide Varianten
# ---------------------------------------------------------------------------

def search_products(catalog: Catalog, query: str, max_results: int = 10) -> dict:
    """Einfache Stichwortsuche über Name, Marke, Beschreibung, Kategorie und Zahlenmerkmale.

    Bewusst simpel und erklärbar: Jedes Suchwort, das im Produkttext vorkommt, gibt einen
    Punkt; sortiert wird nach Punkten, dann nach ID. Eine leere Anfrage liefert alle Produkte.
    """
    if not 1 <= max_results <= MAX_RESULTS_LIMIT:
        raise ShopToolError("invalid_argument", parameter="max_results",
                            reason=f"muss zwischen 1 und {MAX_RESULTS_LIMIT} liegen")
    terms = [term for term in re.findall(r"[\w-]+", query.lower()) if len(term) >= 2]

    scored = []
    for product in catalog.products.values():
        brand, attributes = _split_brand(product)
        numbers = [str(value) for value in attributes.values()
                   if isinstance(value, (int, float)) and not isinstance(value, bool)]
        text = " ".join(filter(None, [product.id, product.name, brand, product.description,
                                      catalog.category, *numbers])).lower()
        score = sum(term in text for term in terms)
        if score > 0 or not terms:
            scored.append((score, product))
    scored.sort(key=lambda item: (-item[0], item[1].id))

    results = []
    for _, product in scored[:max_results]:
        brand, _ = _split_brand(product)
        results.append({
            "product_id": product.id,
            "name": product.name,
            "brand": brand,
            "description": product.description,
        })
    return {"query": query, "result_count": len(results), "results": results}


def get_product_details(catalog: Catalog, product_id: str) -> dict:
    product = _get_product(catalog, product_id)
    brand, attributes = _split_brand(product)
    return {
        "product_id": product.id,
        "name": product.name,
        "brand": brand,
        "category": catalog.category,
        "description": product.description,
        # Schlüssel tragen die Einheit selbst, z. B. capacity_mah, weight_g, wireless_output_w.
        "attributes": attributes,
    }


# ---------------------------------------------------------------------------
# Variante A: Angebote "roh" (Artikelpreis und Versand getrennt)
# ---------------------------------------------------------------------------

def get_offers_minimal(catalog: Catalog, product_id: str) -> dict:
    """Angebote ohne Gesamtpreis und ohne Filter, nach offer_id sortiert.

    Die Sortierung nach offer_id ist Absicht: Eine Sortierung nach Gesamtpreis wäre selbst
    schon eine vorberechnete Hilfe und würde den Unterschied zu Variante B verwischen.
    """
    product = _get_product(catalog, product_id)
    offers = sorted(catalog.offers_for(product.id), key=lambda offer: offer.id)
    return {"product_id": product.id, "offers": [_offer_fields(offer, with_total=False) for offer in offers]}


# ---------------------------------------------------------------------------
# Variante B: Angebote aufbereitet (Gesamtpreis, Filter)
# ---------------------------------------------------------------------------

def get_offers_rich(
    catalog: Catalog,
    product_id: str,
    max_total_price_eur: float | None = None,
    max_delivery_days: int | None = None,
    in_stock_only: bool = False,
    min_seller_rating: float | None = None,
) -> dict:
    """Angebote mit Gesamtpreis inkl. Versand, nach Gesamtpreis sortiert, optional gefiltert."""
    if max_total_price_eur is not None and max_total_price_eur <= 0:
        raise ShopToolError("invalid_argument", parameter="max_total_price_eur",
                            reason="muss größer als 0 sein")
    if max_delivery_days is not None and max_delivery_days < 0:
        raise ShopToolError("invalid_argument", parameter="max_delivery_days",
                            reason="darf nicht negativ sein")
    if min_seller_rating is not None and not 0 <= min_seller_rating <= 5:
        raise ShopToolError("invalid_argument", parameter="min_seller_rating",
                            reason="muss zwischen 0 und 5 liegen")

    product = _get_product(catalog, product_id)
    all_offers = catalog.offers_for(product.id)  # bereits nach Gesamtpreis sortiert

    def matches(offer: Offer) -> bool:
        # Unbekannte Werte erfüllen einen Filter nicht, weil sie ihn nicht belegen können.
        if in_stock_only and offer.in_stock is not True:
            return False
        if max_total_price_eur is not None and (
            offer.total_cents is None or offer.total_cents > round(max_total_price_eur * 100)
        ):
            return False
        if max_delivery_days is not None and (
            offer.delivery_days is None or offer.delivery_days[1] > max_delivery_days
        ):
            return False
        if min_seller_rating is not None and (
            offer.merchant_rating is None or offer.merchant_rating < min_seller_rating
        ):
            return False
        return True

    selected = [offer for offer in all_offers if matches(offer)]
    result = {
        "product_id": product.id,
        "currency": "EUR",
        "sorted_by": "total_price_eur ascending",
        "filters": {
            "max_total_price_eur": max_total_price_eur,
            "max_delivery_days": max_delivery_days,
            "in_stock_only": in_stock_only,
            "min_seller_rating": min_seller_rating,
        },
        "offers_total": len(all_offers),
        "offers_returned": len(selected),
        "offers": [_offer_fields(offer, with_total=True) for offer in selected],
    }
    if not all_offers:
        result["note"] = "Für dieses Produkt gibt es derzeit keine Angebote."
    elif not selected:
        result["note"] = "Kein Angebot erfüllt die Filter. Lockere die Filter, um alle Angebote zu sehen."
    elif all(offer.in_stock is False for offer in all_offers):
        result["note"] = "Alle Angebote dieses Produkts sind ausverkauft."
    return result
