"""MCP-Server für den Powerbank-Shop (nur lesende Tools).

Start:
    python mcp_server.py --variant A          # stdio (Standard, für Agenten)
    python mcp_server.py --variant B --transport http --port 8000

Die Variante kommt aus --variant oder der Umgebungsvariable MCP_VARIANT (Standard: B).
Beide Varianten nutzen dieselbe Datenschicht (catalog.py) und dieselbe Fachlogik
(mcp_tools.py). Was sich unterscheidet, steht nur in register_variant_a/_b und ist in
docs/mcp_varianten.md tabellarisch beschrieben.

Bewusst gleich in beiden Varianten (damit Unterschiede im Agentenerfolg nicht daher kommen):
- Servername, Toolnamen und Tool-Zuschnitt (3 Tools),
- Suche und Produktdetails (gleiche Ausgabe),
- Lieferzeit (delivery_days_min/_max in Werktagen) und Verfügbarkeit in den Angeboten,
- Tool-Annotationen (read_only) und das Verhalten bei technischen Fehlern.
"""

import argparse
import logging
import os
import sys
from typing import Annotated, Any, Callable

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import Field

import mcp_tools
from catalog import Catalog, catalog_source, load_catalog

log = logging.getLogger("shop-mcp")

SERVER_NAME = "powerbank-shop"  # bewusst ohne Variantenkennung, damit das Modell sie nicht sieht
VARIANTS = ("A", "B")

# Alle Tools sind rein lesend; das teilen wir Clients auch maschinenlesbar mit.
READ_ONLY = ToolAnnotations(read_only_hint=True, destructive_hint=False,
                            idempotent_hint=True, open_world_hint=False)
# Hinweis zum Rückgabetyp: "-> dict[str, Any]" erzeugt in mcp 2.3.0 strukturierte Ausgabe
# (structured_content + JSON-Text). Ein nacktes "-> dict" liefert nur Text.


def _call(func: Callable[[Catalog], dict], error_text: Callable[[mcp_tools.ShopToolError], str]) -> dict:
    """Lädt den Katalog, führt die Fachfunktion aus und übersetzt Fehler in ToolError.

    ToolError wird vom SDK als Tool-Ergebnis mit is_error=True an den Client geschickt,
    also als lesbare Meldung statt Stacktrace.
    """
    try:
        catalog = load_catalog()
    except Exception:  # Datenquelle nicht erreichbar oder Datei kaputt
        log.exception("Katalog konnte nicht geladen werden")
        raise ToolError("Der Produktkatalog ist derzeit nicht verfügbar. Bitte später erneut versuchen.")
    try:
        return func(catalog)
    except mcp_tools.ShopToolError as error:
        raise ToolError(error_text(error))


# ---------------------------------------------------------------------------
# Variante A: minimal
# ---------------------------------------------------------------------------

def _error_text_a(error: mcp_tools.ShopToolError) -> str:
    # Knapp, aber verständlich (auch A soll keinen Stacktrace zeigen).
    if error.kind == "unknown_product":
        return "Produkt nicht gefunden."
    return f"Ungültiger Parameter: {error.details['parameter']}."


def register_variant_a(server: MCPServer) -> None:
    @server.tool(annotations=READ_ONLY)
    def search_products(query: str, max_results: int = 10) -> dict[str, Any]:
        """Sucht Produkte."""
        return _call(lambda c: mcp_tools.search_products(c, query, max_results), _error_text_a)

    @server.tool(annotations=READ_ONLY)
    def get_product_details(product_id: str) -> dict[str, Any]:
        """Gibt Details zu einem Produkt zurück."""
        return _call(lambda c: mcp_tools.get_product_details(c, product_id), _error_text_a)

    @server.tool(annotations=READ_ONLY)
    def get_offers(product_id: str) -> dict[str, Any]:
        """Gibt die Angebote zu einem Produkt zurück."""
        return _call(lambda c: mcp_tools.get_offers_minimal(c, product_id), _error_text_a)


# ---------------------------------------------------------------------------
# Variante B: reichhaltig
# ---------------------------------------------------------------------------

def _error_text_b(error: mcp_tools.ShopToolError) -> str:
    # Sagt, WAS falsch war und WIE der Agent weitermachen kann.
    if error.kind == "unknown_product":
        return (f"Unbekannte product_id {error.details['product_id']!r}. Produkt-IDs haben die Form "
                "'PB-001'. Nutze search_products, um passende Produkte und ihre IDs zu finden.")
    return f"Ungültiger Wert für {error.details['parameter']}: {error.details['reason']}."


ProductId = Annotated[str, Field(
    description="ID des Produkts aus search_products, z. B. 'PB-001'.")]


def register_variant_b(server: MCPServer) -> None:
    @server.tool(annotations=READ_ONLY)
    def search_products(
        query: Annotated[str, Field(description=(
            "Suchbegriffe, z. B. Marke, Modellname oder Kapazität ('Nuvora', 'Travel 20', '20000'). "
            "Leerer Text liefert alle Produkte."))],
        max_results: Annotated[int, Field(ge=1, le=mcp_tools.MAX_RESULTS_LIMIT,
                                          description="Maximale Anzahl Treffer (1-50).")] = 10,
    ) -> dict[str, Any]:
        """Sucht Produkte (Powerbanks) im Katalog und liefert Kurzinfos ohne Preise.

        Jedes Suchwort, das in Name, Marke, Beschreibung oder Zahlenmerkmalen vorkommt, zählt;
        die besten Treffer kommen zuerst. Achtung: Es gibt ähnlich klingende Modelle (z. B.
        'Mini 10' und 'Mini 10 Plus'); prüfe im Zweifel get_product_details.
        Preise und Lieferzeiten liefert get_offers mit der product_id aus dem Ergebnis.
        """
        def run(catalog: Catalog) -> dict[str, Any]:
            result = mcp_tools.search_products(catalog, query, max_results)
            if result["result_count"] == 0:
                result["note"] = ("Keine Treffer. Versuche weniger oder allgemeinere Suchbegriffe "
                                  "oder eine leere query, um alle Produkte zu sehen.")
            return result
        return _call(run, _error_text_b)

    @server.tool(annotations=READ_ONLY)
    def get_product_details(product_id: ProductId) -> dict[str, Any]:
        """Liefert Beschreibung und technische Merkmale eines Produkts (ohne Angebote).

        Die Einheit steht im Merkmalsnamen: capacity_mah (mAh), weight_g (Gramm),
        max_single_usb_c_output_w und wireless_output_w (Watt; 0 = kein kabelloses Laden),
        usb_c_output_ports/usb_a_output_ports (Anzahl), integrated_usb_c_cable (fest verbautes Kabel).
        """
        return _call(lambda c: mcp_tools.get_product_details(c, product_id), _error_text_b)

    @server.tool(annotations=READ_ONLY)
    def get_offers(
        product_id: ProductId,
        max_total_price_eur: Annotated[float | None, Field(gt=0, description=(
            "Nur Angebote mit Gesamtpreis inkl. Versand bis zu diesem Betrag in Euro."))] = None,
        max_delivery_days: Annotated[int | None, Field(ge=0, description=(
            "Nur Angebote, die spätestens nach so vielen Werktagen ankommen "
            "(verglichen wird delivery_days_max)."))] = None,
        in_stock_only: Annotated[bool, Field(description=(
            "true = ausverkaufte Angebote ausblenden."))] = False,
        min_seller_rating: Annotated[float | None, Field(ge=0, le=5, description=(
            "Nur Angebote von Händlern mit mindestens dieser Bewertung (0 bis 5), "
            "z. B. 4.5 für 'mindestens 4,5 Sterne'."))] = None,
    ) -> dict[str, Any]:
        """Liefert alle Händlerangebote zu einem Produkt, sortiert nach Gesamtpreis (günstigstes zuerst).

        Wichtig für Preisvergleiche: Vergleiche total_price_eur (= price_eur + shipping_eur), nicht
        nur price_eur. Ein niedriger Artikelpreis kann durch hohe Versandkosten teurer sein.
        Lieferzeit in Werktagen: delivery_days_min bis delivery_days_max.
        seller_rating reicht von 0 bis 5. Angebote mit availability 'out_of_stock' sind ausverkauft
        und können nicht gekauft werden. Eine leere Angebotsliste ist möglich; dann steht der
        Grund in 'note'. Mit Filtern stehen in offers_total alle Angebote und in offers_returned
        die gelieferten; Angebote ohne Angabe zum gefilterten Wert fallen heraus.
        """
        return _call(lambda c: mcp_tools.get_offers_rich(
            c, product_id, max_total_price_eur, max_delivery_days, in_stock_only, min_seller_rating),
            _error_text_b)


# ---------------------------------------------------------------------------
# Aufbau und Start
# ---------------------------------------------------------------------------

def build_server(variant: str) -> MCPServer:
    variant = variant.strip().upper()
    if variant not in VARIANTS:
        raise ValueError(f"Unbekannte Variante {variant!r}. Erlaubt: A oder B.")
    server = MCPServer(SERVER_NAME)
    (register_variant_a if variant == "A" else register_variant_b)(server)
    return server


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="MCP-Server für den Powerbank-Shop (nur lesend).")
    parser.add_argument("--variant", default=os.environ.get("MCP_VARIANT", "B"),
                        help="A (minimal) oder B (reichhaltig). Standard: $MCP_VARIANT oder B.")
    parser.add_argument("--transport", choices=["stdio", "http"], default="stdio",
                        help="stdio (Standard) oder http (Streamable HTTP unter /mcp).")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args(argv)
    # Bei stdio ist stdout der Protokollkanal. Logs dürfen deshalb nur nach stderr.
    logging.basicConfig(stream=sys.stderr, level=logging.INFO, format="%(levelname)s %(message)s")

    try:
        server = build_server(args.variant)
        source = catalog_source()
    except (ValueError, RuntimeError) as error:
        parser.error(str(error))
    log.info("Starte %s, Variante %s, Datenquelle %s, Transport %s",
             SERVER_NAME, args.variant.upper(), source, args.transport)

    if args.transport == "http":
        server.run(transport="streamable-http", host=args.host, port=args.port)
    else:
        server.run()


if __name__ == "__main__":
    main()
