"""Ergänzt data/catalog.json um Verfügbarkeit, uneinheitliche Lieferzeiten und Fallstricke.

Aufruf (aus dem Projektverzeichnis):  python scripts/extend_catalog.py

Designentscheidungen:
- Die vorhandenen Produkte und Preise des Teams bleiben erhalten, das Skript ergänzt nur.
- Reproduzierbar: fester Seed für die Formatwahl der Lieferzeit, alle Fallstricke sind
  explizit unten aufgelistet (nicht zufällig), damit der Testsatz sie gezielt abfragen kann.
- Idempotent: ein zweiter Lauf ändert nichts mehr (bereits umgestellte Felder werden
  übersprungen, neue Einträge nur angelegt, wenn ihre ID noch fehlt).
- Es wird KEIN Gesamtpreis in die Rohdaten geschrieben. Der wird erst in der Tool-Schicht
  berechnet, sonst wäre Variante A ("kein Gesamtpreis") nicht sauber von B trennbar.
- Alle Namen (Marken, Händler) sind erfunden. Beschreibung der Fallstricke: docs/fallstricke.md
"""

import json
import random
from pathlib import Path

CATALOG_PATH = Path(__file__).resolve().parent.parent / "data" / "catalog.json"
SEED = 2026

# Uneinheitliche, aber gleichbedeutende Schreibweisen für "n Werktage".
DELIVERY_FORMATS = [
    lambda n: f"{n} Werktage" if n != 1 else "1 Werktag",
    lambda n: f"{n} Tage" if n != 1 else "1 Tag",
    lambda n: f"{24 * n}h" if n <= 3 else f"{n} Werktage",
]

# Explizite Fallstricke (siehe docs/fallstricke.md).
DELIVERY_OVERRIDES = {
    "PB-003-A2": "48h",          # Stundenangabe statt Tage
    "PB-007-A3": "2-3 Tage",     # Spanne statt fester Wert
    "PB-011-A1": "3-5 Werktage",
}
OUT_OF_STOCK = {
    "PB-002-A3",  # schnellstes und bestbewertetes Angebot, aber ausverkauft
    "PB-009-A1",  # günstigster Gesamtpreis, aber ausverkauft
    "PB-004-A1", "PB-004-A2", "PB-004-A3",  # Produkt, bei dem ALLE Angebote ausverkauft sind
}
NEW_OFFERS = {
    # Niedrigster Artikelpreis, aber hohe Versandkosten -> beim Gesamtpreis nicht günstigster.
    "PB-005": {
        "id": "PB-005-A4", "seller": "Akkuwabe", "seller_rating": 3.9,
        "price_cents": 2490, "shipping_cents": 1290, "delivery_time": "5-7 Tage",
        "availability": "in_stock",
        "attributes": {"color": "Schwarz", "extra_usb_c_cable_included": False},
    },
    "PB-008": {
        "id": "PB-008-A4", "seller": "Akkuwabe", "seller_rating": 3.9,
        "price_cents": 3490, "shipping_cents": 1490, "delivery_time": "6 Werktage",
        "availability": "in_stock",
        "attributes": {"color": "Schwarz", "extra_usb_c_cable_included": False},
    },
}
NEW_PRODUCTS = [
    # Klingt wie PB-005 "Nuvora Magnet 10", hat aber keine Angebote.
    {
        "id": "PB-013",
        "name": "Nuvora Magnet 10 Pro",
        "brand": "Nuvora",
        "description": "Magnetische Powerbank mit kabellosem Laden und stärkerem USB-C-Ausgang.",
        "attributes": {
            "capacity_mah": 10000,
            "max_single_usb_c_output_w": 30,
            "usb_c_output_ports": 1,
            "usb_a_output_ports": 0,
            "weight_g": 231,
            "wireless_output_w": 15,
            "integrated_usb_c_cable": False,
        },
        "offers": [],
    },
]
FIELD_NOTES = {
    "delivery_time": "Lieferzeit als Freitext des Händlers, z. B. '3 Werktage', '2-3 Tage' oder '48h'.",
    "availability": "in_stock = lieferbar, out_of_stock = ausverkauft.",
}


def replace_key(record: dict, old: str, new: str, value) -> dict:
    """Ersetzt einen Schlüssel an derselben Position, damit die Datei lesbar bleibt."""
    return {(new if key == old else key): (value if key == old else val) for key, val in record.items()}


def extend(data: dict, rng: random.Random) -> dict:
    existing_ids = {product["id"] for product in data["products"]}
    for product in data["products"]:
        if product["id"] in NEW_OFFERS and not any(
            offer["id"] == NEW_OFFERS[product["id"]]["id"] for offer in product["offers"]
        ):
            product["offers"].append(NEW_OFFERS[product["id"]])

        offers = []
        for offer in product["offers"]:
            if "delivery_workdays" in offer:
                days = offer["delivery_workdays"]
                text = DELIVERY_OVERRIDES.get(offer["id"]) or rng.choice(DELIVERY_FORMATS)(days)
                offer = replace_key(offer, "delivery_workdays", "delivery_time", text)
            offer.setdefault("availability", "in_stock")
            if offer["id"] in OUT_OF_STOCK:
                offer["availability"] = "out_of_stock"
            offers.append(offer)
        product["offers"] = offers

    data["products"].extend(p for p in NEW_PRODUCTS if p["id"] not in existing_ids)
    notes = data.setdefault("field_notes", {})
    notes.pop("delivery_workdays", None)
    notes.update(FIELD_NOTES)
    return data


def main() -> None:
    data = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    data = extend(data, random.Random(SEED))
    CATALOG_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{CATALOG_PATH} aktualisiert: {len(data['products'])} Produkte.")


if __name__ == "__main__":
    main()
