import os
import re
import unittest
from unittest.mock import patch

from app import app
from catalog import load_catalog

class FakeCollection:
    def __init__(self, test_case):
        self.test_case = test_case

    def find_one(self, query, projection):
        assert query == {"products": {"$exists": True}}
        assert projection == {"_id": 0}
        return self.test_case.catalog_document

class ShopTest(unittest.TestCase):
    def setUp(self):
        self.catalog_document = {"products": []}
        self.collection = FakeCollection(self)

        # Die Tests ersetzen MongoDB durch FakeCollection, auch wenn die Shell CATALOG_SOURCE=json setzt.
        source = patch.dict(os.environ, {"CATALOG_SOURCE": "mongodb"})
        source.start()
        self.addCleanup(source.stop)

        mongo = patch("catalog._get_collection", return_value=self.collection)
        mongo.start()
        self.addCleanup(mongo.stop)

        config = patch.dict(app.config, {"TESTING": True})
        config.start()
        self.addCleanup(config.stop)

        self.client = app.test_client()

    def write_catalog(self, products):
        self.catalog_document = {"products": products}

    def test_empty_catalog(self):
        self.write_catalog([])
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertIn("Noch keine Produkte vorhanden", response.get_data(as_text=True))
        self.assertEqual(self.client.get("/produkte/unbekannt").status_code, 404)

    def test_total_price_determines_order_and_overview(self):
        self.write_catalog(
            [
                {
                    "id": "produkt-1",
                    "name": "Testprodukt",
                    "description": "Gemeinsame Beschreibung",
                    "attributes": {
                        "Farbe": "Blau",
                        "Material": "Metall",
                        "Maße": "25 cm",
                        "Gewicht": "2 kg",
                    },
                    "offers": [
                        {"id": "unbekannt", "price_cents": 990},
                        {
                            "id": "artikel-guenstiger",
                            "seller": "Händler A",
                            "price_cents": 4990,
                            "shipping_cents": 1000,
                        },
                        {
                            "id": "gesamt-guenstiger",
                            "seller": "Händler B",
                            "price_cents": 5290,
                            "shipping_cents": 200,
                            "delivery_workdays": 4,
                            "seller_rating": 4.7,
                            "attributes": {"Ausführung": "Sonderedition"},
                        },
                    ],
                }
            ]
        )
        overview = self.client.get("/")
        self.assertEqual(overview.status_code, 200)
        overview_html = overview.get_data(as_text=True)
        self.assertIn('href="/produkte/produkt-1"', overview_html)
        self.assertIn("3 Angebote", overview_html)
        self.assertNotIn("Gewicht", overview_html)

        detail = self.client.get("/produkte/produkt-1")
        self.assertEqual(detail.status_code, 200)
        detail_html = detail.get_data(as_text=True)
        self.assertIn("Gemeinsame Beschreibung", detail_html)
        self.assertIn("Gewicht", detail_html)
        self.assertIn("Zur Produktübersicht", detail_html)
        self.assertIn("4 Werktage", detail_html)
        self.assertIn("4,7 von 5", detail_html)
        self.assertIn("Sonderedition", detail_html)
        rows = re.findall(r'<tr id="angebot-([^"]+)"[^>]*>(.*?)</tr>', detail_html, re.S)
        self.assertEqual(
            [offer_id for offer_id, _ in rows],
            ["gesamt-guenstiger", "artikel-guenstiger", "unbekannt"],
        )
        self.assertIn("52,90 €", rows[0][1])
        self.assertIn("2,00 €", rows[0][1])
        self.assertIn("54,90 €", rows[0][1])
        self.assertIn("49,90 €", rows[1][1])
        self.assertIn("59,90 €", rows[1][1])
        self.assertRegex(rows[2][1], r"Versandkosten</span>\s*<span[^>]*>Keine Angabe</span>")
        self.assertRegex(rows[2][1], r"Gesamtpreis</span>\s*<strong[^>]*>Keine Angabe</strong>")
        overview_text = re.sub(r"<[^>]*>", "", overview_html)
        self.assertIn("ab 54,90 € inkl. Versand", overview_text)

        catalog = load_catalog()
        self.assertEqual(catalog.cheapest_total_cents("produkt-1"), 5490)
        self.assertIsNone(catalog.offers_for("produkt-1")[-1].total_cents)

    def test_no_offers_and_no_known_total(self):
        self.write_catalog(
            [
                {"id": "ohne-angebote", "name": "Ohne Angebot"},
                {"id": "ohne-versand", "offers": [{"id": "ohne-versandpreis", "price_cents": 4990}]},
            ]
        )
        overview = self.client.get("/").get_data(as_text=True)
        self.assertIn("Aktuell keine Angebote", overview)
        self.assertIn("Gesamtpreis:", overview)
        self.assertNotIn("inkl. Versand</span>", overview)
        detail = self.client.get("/produkte/ohne-angebote").get_data(as_text=True)
        self.assertIn("Aktuell keine Angebote", detail)
        self.assertIsNone(load_catalog().cheapest_total_cents("ohne-versand"))

    def test_prices_brand_and_attribute_values_are_preserved(self):
        data = {
            "products": [
                {
                    "id": "PB-TEST",
                    "name": "Testprodukt",
                    "brand": "Testmarke",
                    "attributes": {"capacity_mah": 5000, "usb_a_output_ports": 0},
                    "offers": [
                        {
                            "id": "PB-TEST-A1",
                            "seller": "Testhändler",
                            "price_cents": 1390,
                            "shipping_cents": 0,
                            "delivery_workdays": 2,
                            "seller_rating": 4.8,
                            "attributes": {"extra_usb_c_cable_included": False},
                        },
                        {"id": "PB-TEST-A2", "price_cents": 1090},
                    ],
                },
            ],
        }
        self.catalog_document = data
        overview = self.client.get("/").get_data(as_text=True)
        self.assertIn("2 Angebote", overview)
        self.assertIn("ab 13,90 € inkl. Versand", re.sub(r"<[^>]*>", "", overview))
        detail = self.client.get("/produkte/PB-TEST").get_data(as_text=True)
        for text in ("5.000 mAh", "Testmarke", "Testhändler", "2 Werktage", "4,8 von 5", ">Nein<", ">0<"):
            self.assertIn(text, detail)

        catalog = load_catalog()
        self.assertEqual(catalog.products["PB-TEST"].features["capacity_mah"], 5000)
        self.assertEqual(
            [offer.total_cents for offer in catalog.offers_for("PB-TEST")],
            [1390, None],
        )

    def test_ten_products_with_two_to_four_offers(self):
        products = [
            {
                "id": f"produkt-{number}",
                "name": f"Produkt {number}",
                "offers": [
                    {"id": f"produkt-{number}-{offset}", "price_cents": 1000 + offset, "shipping_cents": 0}
                    for offset in range(2 + number % 3)
                ],
            }
            for number in range(10)
        ]
        self.write_catalog(products)
        catalog = load_catalog()
        overview = self.client.get("/").get_data(as_text=True)
        for number, product in enumerate(products):
            product_id = product["id"]
            detail_url = f"/produkte/{product_id}"
            with self.subTest(product=product_id):
                self.assertIn(f'href="{detail_url}"', overview)
                self.assertEqual(len(catalog.offers_for(product_id)), 2 + number % 3)
                self.assertEqual(catalog.cheapest_total_cents(product_id), 1000)
                detail = self.client.get(detail_url)
                self.assertEqual(detail.status_code, 200)
                self.assertIn("0,00 €", detail.get_data(as_text=True))
