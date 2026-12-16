"""Kurzer Funktionscheck vor der Vorführung.

Prüft Sprachmodell, MCP-Server und Shop-Website und vergleicht für ALLE Produkte, ob Shop und
MCP-Server dieselben Angebote zeigen (Händler, Gesamtpreis, Lieferzeit, Bewertung, Verfügbarkeit).
Ändert nichts. Aufruf aus dem Projektverzeichnis:

    CATALOG_SOURCE=json .venv/bin/python scripts/demo_check.py           # lokal, MCP A und B über stdio

    # veröffentlichte Dienste (Render, MongoDB Atlas), ohne Sprachmodell:
    MCP_URL=https://projekt-nano-powerbank-mcp.onrender.com/mcp \\
    SHOP_URL=https://shop-projekt-ki.onrender.com .venv/bin/python scripts/demo_check.py --no-model

Mit MCP_URL wird nur dieser Server geprüft, in der Variante aus MCP_VARIANT (Standard B).
"""

import argparse
import asyncio
import html
import json
import os
import re
import sys
import time
import urllib.request
from contextlib import aclosing
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mcp import Client  # noqa: E402

from agent import LOCAL_SHOP_URL, server_target  # noqa: E402
from agent_llm import Llm, LlmError, LlmSettings  # noqa: E402

SHOP_URL = os.environ.get("SHOP_URL", LOCAL_SHOP_URL).rstrip("/")
MCP_URL = os.environ.get("MCP_URL")
MIN_CONTEXT = 16000
TIMEOUT = 60  # Render-Dienste brauchen nach einer Pause bis zu einer Minute
Offers = dict[str, dict[str, dict]]  # product_id -> offer_id -> Angebot laut MCP
failed = False


def report(ok: bool, name: str, detail: str) -> None:
    global failed
    failed = failed or not ok
    print(f"[{'OK' if ok else 'FEHLER'}] {name}: {detail}", flush=True)


def get(url: str) -> str:
    with urllib.request.urlopen(url, timeout=TIMEOUT) as response:
        return response.read().decode("utf-8")


async def check_model() -> None:
    settings = LlmSettings.from_env()
    start = time.perf_counter()
    try:
        async with aclosing(Llm(settings)) as llm:
            await llm.chat("check", [{"role": "user", "content": "Antworte nur mit OK."}])
    except LlmError as error:
        return report(False, "Sprachmodell", str(error))
    report(True, "Sprachmodell", f"{settings.model} antwortet nach {time.perf_counter() - start:.1f} s (danach ist es geladen)")

    if ":11434" in settings.base_url:  # nur Ollama kann die Kontextgröße melden
        loaded = json.loads(get(settings.base_url.removesuffix("/v1") + "/api/ps"))["models"]
        context = next((m.get("context_length", 0) for m in loaded if m["name"] == settings.model), 0)
        report(context >= MIN_CONTEXT, "Kontextgröße", f"{context} Token"
               + ("" if context >= MIN_CONTEXT else ". Ollama mit OLLAMA_CONTEXT_LENGTH=16384 starten, "
                                                     "sonst werden Tool-Antworten abgeschnitten"))


async def read_mcp(variant: str) -> Offers:
    """Alle Produkte über search_products, dann je Produkt get_offers."""
    name = f"MCP-Variante {variant}" + (f" ({MCP_URL})" if MCP_URL else "")
    offers: Offers = {}
    try:
        with open(os.devnull, "w", encoding="utf-8") as log:
            async with Client(server_target(variant, MCP_URL, log)) as client:
                found = await client.call_tool("search_products", {"query": "", "max_results": 50})
                if found.is_error:
                    report(False, name, f"{found.content[0].text} (CATALOG_SOURCE gesetzt?)")
                    return {}
                for item in found.structured_content["results"]:
                    result = await client.call_tool("get_offers", {"product_id": item["product_id"]})
                    if result.is_error:
                        report(False, name, result.content[0].text)
                        return {}
                    offers[item["product_id"]] = {o["offer_id"]: o for o in result.structured_content["offers"]}
    except Exception as error:
        report(False, name, f"{type(error).__name__}: {error}")
        return {}
    report(True, name, f"{len(offers)} Produkte, {sum(map(len, offers.values()))} Angebote")
    return offers


def same_values(offers_a: Offers, offers_b: Offers) -> None:
    """A und B lesen dieselben Daten. Nur B rechnet den Gesamtpreis, der muss stimmen."""
    differences = []
    for product_id in sorted(offers_a.keys() | offers_b.keys()):
        a, b = offers_a.get(product_id, {}), offers_b.get(product_id, {})
        for offer_id in sorted(a.keys() | b.keys()):
            rich = dict(b.get(offer_id, {}))
            total = rich.pop("total_price_eur", None)
            if a.get(offer_id) != rich:
                differences.append(offer_id)
            elif total is not None and round(total * 100) != round(rich["price_eur"] * 100) + round(rich["shipping_eur"] * 100):
                differences.append(f"{offer_id} (Gesamtpreis)")
    report(not differences, "Datenstand A und B", "gleich" if not differences else "verschieden: " + ", ".join(differences[:5]))


def euro(value: float) -> str:
    euros, cents = divmod(round(value * 100), 100)
    return f"{euros:,}".replace(",", ".") + f",{cents:02d} €"


def shop_texts(offer: dict) -> list[str]:
    """Was die Shop-Seite für dieses Angebot anzeigen muss, formatiert wie in app.py."""
    texts = [offer["seller"]] if offer.get("seller") else []
    if offer.get("price_eur") is not None and offer.get("shipping_eur") is not None:
        texts.append(euro(offer["price_eur"] + offer["shipping_eur"]))
    low, high = offer.get("delivery_days_min"), offer.get("delivery_days_max")
    if high is not None:
        texts.append(("1 Werktag" if high == 1 else f"{high} Werktage") if low == high else f"{low}–{high} Werktage")
    if offer.get("seller_rating") is not None:
        texts.append(f"{offer['seller_rating']:g} von 5".replace(".", ","))
    texts += {"in_stock": ["Lieferbar"], "out_of_stock": ["Ausverkauft"]}.get(offer.get("availability"), [])
    return texts


def check_shop(offers: Offers) -> None:
    differences, compared = [], 0
    for product_id, expected in offers.items():
        try:
            page = get(f"{SHOP_URL}/produkte/{product_id}")
        except Exception as error:
            return report(False, "Shop-Website", f"{SHOP_URL} nicht erreichbar ({error})")
        rows = {offer_id: " ".join(html.unescape(re.sub(r"<[^>]+>", " ", row)).split())
                for offer_id, row in re.findall(r'<tr id="angebot-([^"]+)"[^>]*>(.*?)</tr>', page, re.S)}
        if rows.keys() != expected.keys():
            differences.append(f"{product_id}: andere Angebote ({', '.join(sorted(rows.keys() ^ expected.keys()))})")
            continue
        for offer_id, offer in expected.items():
            compared += 1
            missing = [text for text in shop_texts(offer) if text not in rows[offer_id]]
            if missing:
                differences.append(f"{offer_id}: Shop zeigt nicht {', '.join(missing)}")
    if differences:
        report(False, "Shop-Website", f"weicht vom MCP-Server ab ({len(differences)} Stellen). "
               "Lesen beide dieselbe Datenquelle (CATALOG_SOURCE)?")
        print("\n".join(f"         - {text}" for text in differences[:8]))
    else:
        report(True, "Shop-Website", f"{SHOP_URL}: {len(offers)} Produkte, {compared} Angebote wie beim MCP-Server "
               "(Händler, Gesamtpreis, Lieferzeit, Bewertung, Verfügbarkeit)")


async def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Funktionscheck vor der Vorführung (nur lesend).")
    parser.add_argument("--no-model", action="store_true", help="Sprachmodell nicht prüfen")
    args = parser.parse_args(argv)
    if not args.no_model:
        await check_model()
    variants = [os.environ.get("MCP_VARIANT", "B").strip().upper()] if MCP_URL else ["A", "B"]
    results = {variant: await read_mcp(variant) for variant in variants}
    if len(results) == 2 and all(results.values()):
        same_values(results["A"], results["B"])
    offers = results.get("B") or next(iter(results.values()))
    if offers:
        check_shop(offers)
    print("\nNicht bereit. Ausweichlösung: agent.py --replay (siehe docs/demo.md)" if failed else "\nBereit für die Vorführung.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
