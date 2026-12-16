"""Tests für den MCP-Server (beide Varianten).

Die Tests sprechen den Server über den In-Memory-Client des MCP-SDK an, also genauso
wie ein Agent: Tool-Liste, Parameterschema, JSON-Ausgabe und Fehlermeldungen.
Datenbasis ist tests/fixtures/demo_catalog.json (CATALOG_SOURCE=json). Fälle, die es dort
nicht gibt (ausverkauft, keine Angebote), prüfen die Tests mit einem kleinen
synthetischen Katalog in einer temporären Datei.
"""

import hashlib
import json
import logging
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from mcp import Client

from catalog import DEMO_CATALOG_PATH, load_catalog
from mcp_server import build_server

TOOL_NAMES = {"search_products", "get_product_details", "get_offers"}


def _offer(offer_id, price, shipping, days, availability="in_stock"):
    return {"id": offer_id, "seller": "Testhändler", "seller_rating": 4.0, "price_cents": price,
            "shipping_cents": shipping, "delivery_workdays": days, "availability": availability}


# Nur für Tests: Sonderfälle, die im echten Katalog bewusst nicht vorkommen.
SYNTHETIC_CATALOG = {
    "category": "Testkategorie",
    "products": [
        {"id": "T-1", "name": "Teil gemischt", "offers": [
            _offer("T-1-A1", 1000, 0, 2, "out_of_stock"),  # günstigstes, aber ausverkauft
            {"id": "T-1-A2", "price_cents": 1100, "shipping_cents": 100, "delivery_workdays": 3},
            {"id": "T-1-A3", "price_cents": 1300, "shipping_cents": 100},
        ]},
        {"id": "T-2", "name": "Ohne Angebote", "offers": []},
        {"id": "T-3", "name": "Alles ausverkauft", "offers": [
            _offer("T-3-A1", 1000, 0, 1, "out_of_stock"),
            _offer("T-3-A2", 1200, 0, 1, "out_of_stock"),
        ]},
    ],
}


class McpTestCase(unittest.IsolatedAsyncioTestCase):
    variant = "B"

    def setUp(self):
        env = patch.dict(os.environ, {"CATALOG_SOURCE": "json"})
        env.start()
        self.addCleanup(env.stop)
        # Server-Logs (z. B. der absichtlich provozierte Ladefehler) nicht in der Testausgabe zeigen.
        logging.disable(logging.CRITICAL)
        self.addCleanup(logging.disable, logging.NOTSET)

    def use_synthetic_catalog(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        path = Path(directory.name) / "catalog.json"
        path.write_text(json.dumps(SYNTHETIC_CATALOG), encoding="utf-8")
        env = patch.dict(os.environ, {"CATALOG_PATH": str(path)})
        env.start()
        self.addCleanup(env.stop)

    async def call(self, name: str, **arguments):
        async with Client(build_server(self.variant)) as client:
            return await client.call_tool(name, arguments)

    async def call_ok(self, name: str, **arguments) -> dict:
        result = await self.call(name, **arguments)
        self.assertFalse(result.is_error, result.content)
        self.assertIsNotNone(result.structured_content)
        # Text und strukturierte Ausgabe müssen dasselbe enthalten.
        self.assertEqual(json.loads(result.content[0].text), result.structured_content)
        return result.structured_content

    async def call_error(self, name: str, **arguments) -> str:
        result = await self.call(name, **arguments)
        self.assertTrue(result.is_error)
        text = result.content[0].text
        self.assertNotIn("Traceback", text)
        return text


class SharedBehaviour:
    """Läuft für beide Varianten (siehe Unterklassen unten)."""

    async def test_same_three_read_only_tools(self):
        async with Client(build_server(self.variant)) as client:
            tools = (await client.list_tools()).tools
        self.assertEqual({tool.name for tool in tools}, TOOL_NAMES)
        self.assertTrue(all(tool.annotations.read_only_hint for tool in tools))

    async def test_search_hit(self):
        result = await self.call_ok("search_products", query="Travel 20")
        ids = [item["product_id"] for item in result["results"]]
        self.assertEqual(ids[:2], ["PB-007", "PB-008"])
        self.assertNotIn("offers", result["results"][0])  # Kurzinfo ohne Angebote

    async def test_search_no_hit(self):
        result = await self.call_ok("search_products", query="Kaffeemaschine")
        self.assertEqual(result["result_count"], 0)
        self.assertEqual(result["results"], [])

    async def test_empty_query_lists_all_products(self):
        result = await self.call_ok("search_products", query="", max_results=50)
        self.assertEqual(result["result_count"], 12)

    async def test_invalid_max_results(self):
        await self.call_error("search_products", query="Nuvora", max_results=0)

    async def test_product_details(self):
        result = await self.call_ok("get_product_details", product_id="PB-003")
        self.assertEqual(result["name"], "PicoPort Mini 10 Plus")
        self.assertEqual(result["brand"], "PicoPort")
        self.assertEqual(result["category"], "Powerbanks")
        self.assertEqual(result["attributes"]["usb_c_output_ports"], 2)
        self.assertNotIn("brand", result["attributes"])

    async def test_unknown_product_id(self):
        for tool in ("get_product_details", "get_offers"):
            with self.subTest(tool=tool):
                await self.call_error(tool, product_id="PB-999")

    async def test_delivery_and_availability_fields(self):
        result = await self.call_ok("get_offers", product_id="PB-002")
        offer = next(o for o in result["offers"] if o["offer_id"] == "PB-002-A3")
        self.assertEqual((offer["delivery_days_min"], offer["delivery_days_max"]), (1, 1))
        self.assertEqual(offer["availability"], "in_stock")
        self.assertEqual(offer["seller_rating"], 4.4)

    async def test_product_without_offers(self):
        self.use_synthetic_catalog()
        result = await self.call_ok("get_offers", product_id="T-2")
        self.assertEqual(result["offers"], [])

    async def test_availability_uses_delivery_days_when_missing(self):
        self.use_synthetic_catalog()
        result = await self.call_ok("get_offers", product_id="T-1")
        availability = {o["offer_id"]: o["availability"] for o in result["offers"]}
        self.assertEqual(availability, {"T-1-A1": "out_of_stock", "T-1-A2": "in_stock", "T-1-A3": "unknown"})

    async def test_catalog_unavailable_gives_readable_error(self):
        with patch.dict(os.environ, {"CATALOG_PATH": "gibt-es-nicht.json"}):
            text = await self.call_error("search_products", query="Nuvora")
        self.assertIn("nicht verfügbar", text)

    async def test_tools_do_not_modify_data(self):
        before = hashlib.sha256(DEMO_CATALOG_PATH.read_bytes()).hexdigest()
        await self.call_ok("search_products", query="")
        await self.call_ok("get_offers", product_id="PB-005")
        self.assertEqual(hashlib.sha256(DEMO_CATALOG_PATH.read_bytes()).hexdigest(), before)


class VariantATest(SharedBehaviour, McpTestCase):
    variant = "A"

    async def test_offers_without_total_sorted_by_id(self):
        result = await self.call_ok("get_offers", product_id="PB-003")
        self.assertEqual([o["offer_id"] for o in result["offers"]], ["PB-003-A1", "PB-003-A2", "PB-003-A3", "PB-003-A4"])
        for offer in result["offers"]:
            self.assertNotIn("total_price_eur", offer)

    async def test_prices_and_shipping_separate(self):
        result = await self.call_ok("get_offers", product_id="PB-001")
        offer = next(o for o in result["offers"] if o["offer_id"] == "PB-001-A1")
        self.assertEqual((offer["price_eur"], offer["shipping_eur"]), (10.9, 4.9))

    async def test_no_filter_parameters(self):
        async with Client(build_server("A")) as client:
            tools = {tool.name: tool for tool in (await client.list_tools()).tools}
        self.assertEqual(set(tools["get_offers"].input_schema["properties"]), {"product_id"})

    async def test_short_error_message(self):
        self.assertIn("Produkt nicht gefunden", await self.call_error("get_offers", product_id="X"))


class VariantBTest(SharedBehaviour, McpTestCase):
    variant = "B"

    async def test_total_price_is_price_plus_shipping_and_sorted(self):
        result = await self.call_ok("get_offers", product_id="PB-001")
        for offer in result["offers"]:
            self.assertAlmostEqual(offer["total_price_eur"], offer["price_eur"] + offer["shipping_eur"])
        totals = [offer["total_price_eur"] for offer in result["offers"]]
        self.assertEqual(totals, sorted(totals))
        # A1 hat den niedrigeren Artikelpreis (10,90), ist mit Versand aber teurer (15,80).
        self.assertEqual([(o["offer_id"], o["total_price_eur"]) for o in result["offers"]],
                         [("PB-001-A3", 11.9), ("PB-001-A2", 13.9), ("PB-001-A1", 15.8)])

    async def test_filters(self):
        result = await self.call_ok("get_offers", product_id="PB-007", max_delivery_days=2)
        self.assertEqual([o["offer_id"] for o in result["offers"]], ["PB-007-A3", "PB-007-A4"])
        self.assertEqual((result["offers_total"], result["offers_returned"]), (4, 2))

        result = await self.call_ok("get_offers", product_id="PB-007", max_total_price_eur=29)
        self.assertEqual([o["offer_id"] for o in result["offers"]], ["PB-007-A2"])

        result = await self.call_ok("get_offers", product_id="PB-007", max_total_price_eur=5)
        self.assertEqual(result["offers"], [])
        self.assertIn("Filter", result["note"])

    async def test_rating_filter(self):
        # Demo-Fall 3: Der günstigste Händler (2,3 Sterne) und der zweitgünstigste (4,2) fallen heraus.
        result = await self.call_ok("get_offers", product_id="PB-012", min_seller_rating=4.5)
        self.assertEqual([o["offer_id"] for o in result["offers"]], ["PB-012-A3"])
        self.assertEqual((result["offers_total"], result["offers_returned"]), (4, 1))
        self.assertEqual(result["filters"]["min_seller_rating"], 4.5)

    async def test_rating_filter_skips_unknown_rating(self):
        self.use_synthetic_catalog()
        result = await self.call_ok("get_offers", product_id="T-1", min_seller_rating=1)
        self.assertEqual([o["offer_id"] for o in result["offers"]], ["T-1-A1"])

    async def test_in_stock_filter(self):
        self.use_synthetic_catalog()
        result = await self.call_ok("get_offers", product_id="T-1", in_stock_only=True)
        self.assertEqual([o["offer_id"] for o in result["offers"]], ["T-1-A2"])

    async def test_notes_for_empty_and_sold_out(self):
        self.assertIn("note", await self.call_ok("search_products", query="Kaffeemaschine"))
        self.use_synthetic_catalog()
        self.assertIn("keine Angebote", (await self.call_ok("get_offers", product_id="T-2"))["note"])
        self.assertIn("ausverkauft", (await self.call_ok("get_offers", product_id="T-3"))["note"])

    async def test_invalid_filter_value(self):
        await self.call_error("get_offers", product_id="PB-007", max_total_price_eur=-1)
        await self.call_error("get_offers", product_id="PB-007", min_seller_rating=6)

    async def test_helpful_error_message(self):
        text = await self.call_error("get_offers", product_id="PB-999")
        self.assertIn("PB-999", text)
        self.assertIn("search_products", text)


class CatalogDataTest(unittest.TestCase):
    def test_catalog_meets_requirements(self):
        with patch.dict(os.environ, {"CATALOG_SOURCE": "json"}):
            catalog = load_catalog()
        counts = [len(catalog.offers_for(product_id)) for product_id in catalog.products]
        self.assertGreaterEqual(len(counts), 10)
        self.assertTrue(all(2 <= count <= 4 for count in counts))
        offers = [offer for product_id in catalog.products for offer in catalog.offers_for(product_id)]
        self.assertTrue(all(offer.in_stock is not None for offer in offers))  # Verfügbarkeit überall angegeben
        self.assertTrue(all(offer.delivery_days is not None for offer in offers))


if __name__ == "__main__":
    unittest.main()
