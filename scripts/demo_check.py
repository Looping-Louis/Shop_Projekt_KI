"""Kurzer Funktionscheck vor der Vorführung.

Prüft Sprachmodell, beide MCP-Varianten, Shop-Website und ob Shop und MCP-Server dieselben
Angebote zeigen. Ändert nichts. Aufruf aus dem Projektverzeichnis:

    CATALOG_SOURCE=json .venv/bin/python scripts/demo_check.py
"""

import asyncio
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

from agent import server_target  # noqa: E402
from agent_llm import Llm, LlmError, LlmSettings  # noqa: E402

SHOP_URL = os.environ.get("SHOP_URL", "http://127.0.0.1:5001")
PRODUCT_ID = "PB-006"  # Produkt der Demo-Fälle
MIN_CONTEXT = 16000
failed = False


def report(ok: bool, name: str, detail: str) -> None:
    global failed
    failed = failed or not ok
    print(f"[{'OK' if ok else 'FEHLER'}] {name}: {detail}", flush=True)


def get(url: str) -> str:
    with urllib.request.urlopen(url, timeout=5) as response:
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


async def check_mcp(variant: str) -> dict[str, tuple[float, float]]:
    """Gibt je Angebot (Artikelpreis, Versand) zurück."""
    try:
        with open(os.devnull, "w", encoding="utf-8") as log:
            async with Client(server_target(variant, os.environ.get("MCP_URL"), log)) as client:
                result = await client.call_tool("get_offers", {"product_id": PRODUCT_ID})
    except Exception as error:
        report(False, f"MCP-Variante {variant}", f"{type(error).__name__}: {error}")
        return {}
    if result.is_error:
        report(False, f"MCP-Variante {variant}", f"{result.content[0].text} (CATALOG_SOURCE gesetzt?)")
        return {}
    offers = {o["offer_id"]: (o["price_eur"], o["shipping_eur"]) for o in result.structured_content["offers"]}
    report(True, f"MCP-Variante {variant}", f"{len(offers)} Angebote für {PRODUCT_ID}")
    return offers


def check_shop(offers: dict[str, tuple[float, float]]) -> None:
    try:
        html = get(f"{SHOP_URL}/produkte/{PRODUCT_ID}")
    except Exception as error:
        return report(False, "Shop-Website", f"{SHOP_URL} nicht erreichbar ({error})")
    rows = dict(re.findall(r'<tr id="angebot-([^"]+)"[^>]*>(.*?)</tr>', html, re.S))
    same = rows.keys() == offers.keys() and all(
        f"{price + shipping:.2f} €".replace(".", ",") in rows[offer_id] for offer_id, (price, shipping) in offers.items())
    report(same, "Shop-Website", "zeigt dieselben Angebote und Gesamtpreise wie der MCP-Server" if same
           else "weicht vom MCP-Server ab. Laufen beide mit derselben CATALOG_SOURCE?")


async def main() -> int:
    await check_model()
    offers_a, offers_b = await check_mcp("A"), await check_mcp("B")
    if offers_a and offers_b:
        report(offers_a == offers_b, "Datenstand A und B", "gleich" if offers_a == offers_b else "verschieden")
    check_shop(offers_b or offers_a)
    print("\nNicht bereit. Ausweichlösung: agent.py --replay (siehe docs/demo.md)" if failed else "\nBereit für die Vorführung.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
