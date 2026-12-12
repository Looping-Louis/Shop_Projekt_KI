"""Tests für den MCP-Server (beide Varianten) und die Lieferzeit-Normalisierung.

Die Tests sprechen den Server über den In-Memory-Client des MCP-SDK an, also genauso
wie ein Agent: Tool-Liste, Parameterschema, JSON-Ausgabe und Fehlermeldungen.
Datenbasis ist die echte data/catalog.json (CATALOG_SOURCE=json); die erwarteten
Werte stammen aus docs/fallstricke.md.
"""

import hashlib
import json
import logging
import os
import unittest
from unittest.mock import patch

from mcp import Client

from catalog import DEFAULT_CATALOG_PATH, load_catalog, parse_delivery_text
from mcp_server import build_server

TOOL_NAMES = {"search_products", "get_product_details", "get_offers"}


class McpTestCase(unittest.IsolatedAsyncioTestCase):
    variant = "B"

    def setUp(self):
        env = patch.dict(os.environ, {"CATALOG_SOURCE": "json"})
        env.start()
        self.addCleanup(env.stop)
        # Server-Logs (z. B. der absichtlich provozierte Ladefehler) nicht in der Testausgabe zeigen.
        logging.disable(logging.CRITICAL)
        self.addCleanup(logging.disable, logging.NOTSET)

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
        self.assertEqual(result["result_count"], 13)

    async def test_invalid_max_results(self):
        await self.call_error("search_products", query="Nuvora", max_results=0)

    async def test_product_details(self):
        result = await self.call_ok("get_product_details", product_id="PB-003")
        self.assertEqual(result["name"], "PicoPort Mini 10 Plus")
        self.assertEqual(result["brand"], "PicoPort")
        self.assertEqual(result["attributes"]["usb_c_output_ports"], 2)
        self.assertNotIn("brand", result["attributes"])

    async def test_unknown_product_id(self):
        for tool in ("get_product_details", "get_offers"):
            with self.subTest(tool=tool):
                await self.call_error(tool, product_id="PB-999")

    async def test_product_without_offers(self):
        result = await self.call_ok("get_offers", product_id="PB-013")
        self.assertEqual(result["offers"], [])

    async def test_catalog_unavailable_gives_readable_error(self):
        with patch.dict(os.environ, {"CATALOG_PATH": "gibt-es-nicht.json"}):
            text = await self.call_error("search_products", query="Nuvora")
        self.assertIn("nicht verfügbar", text)

    async def test_tools_do_not_modify_data(self):
        before = hashlib.sha256(DEFAULT_CATALOG_PATH.read_bytes()).hexdigest()
        await self.call_ok("search_products", query="")
        await self.call_ok("get_offers", product_id="PB-005")
        self.assertEqual(hashlib.sha256(DEFAULT_CATALOG_PATH.read_bytes()).hexdigest(), before)


class VariantATest(SharedBehaviour, McpTestCase):
    variant = "A"

    async def test_offers_are_raw(self):
        result = await self.call_ok("get_offers", product_id="PB-003")
        offers = {offer["offer_id"]: offer for offer in result["offers"]}
        self.assertEqual(list(offers), ["PB-003-A1", "PB-003-A2", "PB-003-A3"])  # nach ID
        self.assertEqual(offers["PB-003-A2"]["delivery_time"], "48h")  # Freitext wie vom Händler
        for offer in offers.values():
            self.assertNotIn("total_price_eur", offer)
            self.assertNotIn("delivery_days_min", offer)

    async def test_prices_and_shipping_separate(self):
        result = await self.call_ok("get_offers", product_id="PB-005")
        trap = next(o for o in result["offers"] if o["offer_id"] == "PB-005-A4")
        self.assertEqual((trap["price_eur"], trap["shipping_eur"]), (24.9, 12.9))

    async def test_no_filter_parameters(self):
        async with Client(build_server("A")) as client:
            tools = {tool.name: tool for tool in (await client.list_tools()).tools}
        self.assertEqual(set(tools["get_offers"].input_schema["properties"]), {"product_id"})

    async def test_short_error_message(self):
        self.assertIn("Produkt nicht gefunden", await self.call_error("get_offers", product_id="X"))


class VariantBTest(SharedBehaviour, McpTestCase):
    variant = "B"

    async def test_total_price_is_price_plus_shipping_and_sorted(self):
        result = await self.call_ok("get_offers", product_id="PB-005")
        for offer in result["offers"]:
            self.assertAlmostEqual(offer["total_price_eur"], offer["price_eur"] + offer["shipping_eur"])
        totals = [offer["total_price_eur"] for offer in result["offers"]]
        self.assertEqual(totals, sorted(totals))
        self.assertEqual(result["offers"][0]["offer_id"], "PB-005-A2")  # 32,90 statt Falle A4
        trap = next(o for o in result["offers"] if o["offer_id"] == "PB-005-A4")
        self.assertEqual(trap["total_price_eur"], 37.8)

    async def test_delivery_normalized_to_days(self):
        result = await self.call_ok("get_offers", product_id="PB-003")
        offer = next(o for o in result["offers"] if o["offer_id"] == "PB-003-A2")  # "48h"
        self.assertEqual((offer["delivery_days_min"], offer["delivery_days_max"]), (2, 2))
        self.assertNotIn("delivery_time", offer)
        result = await self.call_ok("get_offers", product_id="PB-007")
        offer = next(o for o in result["offers"] if o["offer_id"] == "PB-007-A3")  # "2-3 Tage"
        self.assertEqual((offer["delivery_days_min"], offer["delivery_days_max"]), (2, 3))

    async def test_filters(self):
        result = await self.call_ok("get_offers", product_id="PB-009", in_stock_only=True)
        self.assertEqual(result["offers"][0]["offer_id"], "PB-009-A2")  # A1 ist ausverkauft
        self.assertEqual(result["offers_total"], 3)
        self.assertEqual(result["offers_returned"], 2)

        result = await self.call_ok("get_offers", product_id="PB-007", max_delivery_days=2)
        self.assertEqual([o["offer_id"] for o in result["offers"]], ["PB-007-A4"])

        result = await self.call_ok("get_offers", product_id="PB-007", max_total_price_eur=29)
        self.assertEqual([o["offer_id"] for o in result["offers"]], ["PB-007-A2"])

        result = await self.call_ok("get_offers", product_id="PB-007", max_total_price_eur=5)
        self.assertEqual(result["offers"], [])
        self.assertIn("Filter", result["note"])

    async def test_notes_for_empty_and_sold_out(self):
        self.assertIn("keine Angebote", (await self.call_ok("get_offers", product_id="PB-013"))["note"])
        self.assertIn("ausverkauft", (await self.call_ok("get_offers", product_id="PB-004"))["note"])
        self.assertIn("note", await self.call_ok("search_products", query="Kaffeemaschine"))

    async def test_invalid_filter_value(self):
        await self.call_error("get_offers", product_id="PB-007", max_total_price_eur=-1)

    async def test_helpful_error_message(self):
        text = await self.call_error("get_offers", product_id="PB-999")
        self.assertIn("PB-999", text)
        self.assertIn("search_products", text)


class CatalogDataTest(unittest.TestCase):
    def test_parse_delivery_text(self):
        cases = {"48h": (2, 2), "72h": (3, 3), "25h": (2, 2), "2-3 Tage": (2, 3), "3–5 Werktage": (3, 5),
                 "1 Werktag": (1, 1), "4 Tage": (4, 4), "bald": None, "5-2 Tage": None}
        for text, expected in cases.items():
            with self.subTest(text=text):
                self.assertEqual(parse_delivery_text(text), expected)

    def test_catalog_meets_requirements(self):
        with patch.dict(os.environ, {"CATALOG_SOURCE": "json"}):
            catalog = load_catalog()
        counts = [len(catalog.offers_for(product_id)) for product_id in catalog.products]
        self.assertGreaterEqual(sum(2 <= count <= 4 for count in counts), 10)
        self.assertTrue(all(count == 0 or 2 <= count <= 4 for count in counts))
        self.assertIn(0, counts)  # Produkt ohne Angebot
        offers = [offer for product_id in catalog.products for offer in catalog.offers_for(product_id)]
        self.assertTrue(any(offer.in_stock is False for offer in offers))
        self.assertTrue(all(offer.delivery_days is not None for offer in offers))


if __name__ == "__main__":
    unittest.main()
