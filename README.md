# Shopping Agent

Der Shop für das DHBW-Projekt zeigt den gemeinsamen Produktkatalog und vergleicht Händlerangebote anhand ihrer Gesamtpreise inklusive Versand. Ein [MCP-Server](#mcp-server) bietet dieselben Daten einem KI-Agenten über lesende Tools an, in zwei Varianten für die Untersuchung. Der [KI-Einkaufsagent](#ki-einkaufsagent) nimmt einen frei formulierten Auftrag entgegen, fragt den Shop über MCP ab und begründet seine Empfehlung.

**MongoDB Atlas ist die Datenquelle für den veröffentlichten Shop und den MCP-Server auf Render.** Der Agent ruft die Angebote über den konfigurierten MCP-Server ab.

## Lokal mit Demodaten starten

Im Projektverzeichnis mit Python ab Version 3.10 ausführen.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
export CATALOG_SOURCE=json        # synthetische Demodaten
.venv/bin/python -m flask --app app run --port 5001
```

Unter Windows heißt der Interpreter `.venv\Scripts\python`, und die Variable wird in PowerShell mit `$env:CATALOG_SOURCE = "json"` gesetzt.

Der lokale Shop und die Produktlinks des lokal gestarteten Agenten verwenden Port 5001. Unter macOS ist Port 5000 häufig für AirPlay belegt. [Lokaler Shop](http://127.0.0.1:5001/)

## Datenquelle

Website und MCP-Server sind getrennte Prozesse, lokal wie auf Render. Beide importieren [catalog.py](catalog.py) und lesen bei jeder Anfrage über `load_catalog()` neu, ohne Zwischenspeicher. Gemeinsam sind der Code und die Datenquelle. Der Agent nutzt `catalog.py` nicht, er bekommt alle Daten über die MCP-Tools. Woher gelesen wird, legt `CATALOG_SOURCE` fest:

| `CATALOG_SOURCE` | Quelle | Weitere Variablen |
|---|---|---|
| `mongodb` (Standard, so läuft Render) | MongoDB Atlas | `MONGODB_URI`, optional `MONGODB_DATABASE`, `MONGODB_COLLECTION` |
| `json` (Tests und lokale Demo) | [Synthetischer Demokatalog](tests/fixtures/demo_catalog.json) | optional `CATALOG_PATH` |

Website und MCP-Server müssen mit derselben Einstellung laufen, sonst sehen sie unterschiedliche Daten. [scripts/demo_check.py](scripts/demo_check.py) vergleicht beide für alle Produkte, lokal und mit `MCP_URL`/`SHOP_URL` auch auf Render. Eine Vorlage steht in [.env.example](.env.example). Zugangsdaten gehören nie ins Repo: `.env` steht in `.gitignore`, und die Anwendungen lesen `.env` nicht selbst ein.

## Katalogformat

Für Änderungen am Live-Katalog bearbeitet ihr das Katalogdokument in MongoDB Atlas. Es enthält die Liste `products` mit einem Eintrag pro Produkt. Die Händlerangebote stehen in der Liste `offers` des jeweiligen Produkts. Shop und MCP-Server lesen aus Atlas bei der nächsten Abfrage den aktuellen Stand.

- Produkt- und Angebots-IDs sind jeweils im gesamten Katalog eindeutig und stabil. Sie beginnen mit einem Buchstaben oder einer Ziffer und dürfen ASCII-Buchstaben, Ziffern, Bindestriche und Unterstriche enthalten. Die Beispiel-ID `produkt-01` ergibt die URL `/produkte/produkt-01`.
- Gemeinsame Eigenschaften stehen in `attributes` am Produkt, angebotsspezifische Eigenschaften in `attributes` am Angebot. Werte können Texte, Zahlen, Wahrheitswerte oder `null` sein. In der Übersicht erscheinen die ersten drei Produktmerkmale in Dateireihenfolge.
- `price_cents` und `shipping_cents` sind ganze Eurocentbeträge. Der Wert `0` in `shipping_cents` steht für kostenlosen Versand. Bei fehlenden Werten das Feld weglassen oder `null` eintragen. Ein Gesamtpreis ist nur berechenbar, wenn beide Beträge vorhanden sind.
- `delivery_workdays` gibt die Lieferzeit in ganzen Werktagen an. `seller_rating` ist eine Zahl von 0 bis 5.
- `availability` ist `in_stock` (lieferbar) oder `out_of_stock` (ausverkauft). Fehlt die Angabe, gilt eine vorhandene Lieferzeit als Hinweis auf Lieferbarkeit.
- Einen Gesamtpreis bitte **nicht** eintragen. Er wird aus Preis und Versand berechnet (siehe [docs/lernweg.md](docs/lernweg.md)).

Die mitgelieferten Daten sind synthetisch, auch die Händlernamen sind erfunden. Welche Stolperstellen für den Agenten-Testsatz sie schon enthalten, steht in [docs/fallstricke.md](docs/fallstricke.md).

### Demokatalog nach Atlas übernehmen

[tests/fixtures/demo_catalog.json](tests/fixtures/demo_catalog.json) ist die geprüfte Vorlage für das Atlas-Dokument (Stand 16.12.2026: 12 Produkte, 42 Angebote, fiktive Händler). Ersetzt den Inhalt des vorhandenen Dokuments und behaltet seine `_id`, legt also kein zweites Dokument an: `catalog.py` liest das erste Dokument mit `products`. In mongosh im Projektverzeichnis:

```js
use Nanopoulus_Projekt
db.Thema1.countDocuments({products: {$exists: true}})        // muss 1 sein
db.Thema1.replaceOne({products: {$exists: true}},
                     JSON.parse(fs.readFileSync("tests/fixtures/demo_catalog.json", "utf8")))
```

`replaceOne` behält die `_id` des gefundenen Dokuments. Im Atlas Data Explorer geht dasselbe über „Edit Document“: alles außer `_id` durch den Dateiinhalt ersetzen. Danach prüft der Kurzcheck Render gegen Render, nur lesend:

```sh
MCP_URL=https://projekt-nano-powerbank-mcp.onrender.com/mcp SHOP_URL=https://shop-projekt-ki.onrender.com \
  .venv/bin/python scripts/demo_check.py --no-model
```

Er muss 12 Produkte und 42 Angebote melden. Den Bewertungsfilter von Variante B (`min_seller_rating`) hat der Render-MCP erst nach dem Push des Codes.

Das folgende Beispiel zeigt ein Produkt mit zwei Angeboten.

```json
{
  "products": [
    {
      "id": "produkt-01",
      "name": "Produktname",
      "description": "Kurze Beschreibung des Produkts.",
      "attributes": {"Gemeinsames Merkmal": "Wert"},
      "offers": [
        {
          "id": "angebot-01",
          "seller": "Händler A",
          "price_cents": 4990,
          "shipping_cents": 1000,
          "delivery_workdays": 3,
          "availability": "in_stock",
          "seller_rating": 4.7,
          "attributes": {"Angebotsmerkmal": "Wert A"}
        },
        {
          "id": "angebot-02",
          "seller": "Händler B",
          "price_cents": 5490,
          "shipping_cents": 0,
          "delivery_workdays": 1,
          "availability": "out_of_stock",
          "seller_rating": 4.5,
          "attributes": {"Angebotsmerkmal": "Wert B"}
        }
      ]
    }
  ]
}
```

Andere Formate liest `catalog.py` nicht. Das frühere Format mit einer separaten `offers`-Liste nutzten nur noch Tests und wurde am 15.12.2026 entfernt.

## Katalogmodul

`catalog.py` ist von Flask unabhängig. Website und MCP-Server importieren es jeweils in ihrem eigenen Prozess. `catalog.products` enthält die Produkte nach ID. `catalog.offers_for(product_id)` liefert die Angebote nach Gesamtpreis aufsteigend. Angebote mit unbekanntem Gesamtpreis folgen am Ende. `offer.total_cents` und `catalog.cheapest_total_cents(product_id)` (nur lieferbare Angebote) geben den jeweiligen Centbetrag oder `None` zurück. `offer.delivery_days` ist die Lieferzeit als (min, max) Werktage, `offer.in_stock` ist `True`, `False` oder `None`.

## MCP-Server

[mcp_server.py](mcp_server.py) ist ein MCP-Server mit dem offiziellen Python-SDK (`mcp==2.3.0`, Klasse `MCPServer`). Er bietet ausschließlich lesende Tools an. Bestellung, Bezahlung und Konten gibt es nicht.

### Starten

```sh
export CATALOG_SOURCE=json                     # oder MONGODB_URI setzen
.venv/bin/python mcp_server.py --variant B     # stdio (Standard)
.venv/bin/python mcp_server.py --variant A --transport http --port 8000   # Streamable HTTP unter http://127.0.0.1:8000/mcp
```

Bei stdio wartet der Server still auf Nachrichten über stdin/stdout. Normalerweise startet ihn der Agent selbst als Unterprozess. Logs (Variante, Datenquelle) erscheinen auf stderr.

Einbinden in einen MCP-Client (übliches `mcpServers`-Format, Pfade anpassen):

```json
{
  "mcpServers": {
    "powerbank-shop": {
      "command": "/pfad/zum/repo/.venv/bin/python",
      "args": ["/pfad/zum/repo/mcp_server.py", "--variant", "A"],
      "env": {"CATALOG_SOURCE": "json"}
    }
  }
}
```

### Variante wählen

`--variant A|B` oder die Umgebungsvariable `MCP_VARIANT` (das CLI-Argument hat Vorrang, Standard ist `B`).

- **A „minimal“**: knappe Beschreibungen, Artikelpreis und Versand getrennt, kein Gesamtpreis, Angebote nach ID sortiert, keine Filter, knappe Fehlermeldungen.
- **B „reichhaltig“**: ausführliche Beschreibungen (inkl. Hinweis auf Versandkosten), `total_price_eur`, Angebote nach Gesamtpreis sortiert, Filter für Gesamtpreis, Lieferzeit, Verfügbarkeit und Händlerbewertung, Fehlermeldungen mit Lösungshinweis.

Die genaue Gegenüberstellung mit Hypothesen steht in [docs/mcp_varianten.md](docs/mcp_varianten.md).

### Tools

| Tool | Parameter | Liefert |
|---|---|---|
| `search_products` | `query` (leer = alle), `max_results` (1–50, Standard 10) | Kurzinfo je Treffer: `product_id`, `name`, `brand`, `description` (ohne Angebote) |
| `get_product_details` | `product_id` | Beschreibung, Kategorie, Merkmale (`attributes`, Einheit im Namen, z. B. `capacity_mah`) |
| `get_offers` | `product_id`; nur B zusätzlich: `max_total_price_eur`, `max_delivery_days`, `in_stock_only`, `min_seller_rating` (0–5) | Alle Angebote: `offer_id`, `seller`, `price_eur`, `shipping_eur`, `delivery_days_min`/`_max` (Werktage), `seller_rating` (0–5), `availability`, `attributes`. A nach `offer_id` sortiert. B zusätzlich: `total_price_eur`, nach Gesamtpreis sortiert, `offers_total`/`offers_returned`, ggf. `note` |

Alle Tools geben JSON zurück (`structured_content` und denselben Inhalt als Text). Bei unbekannter ID oder ungültigem Parameter kommt ein Tool-Ergebnis mit `is_error: true` und einer lesbaren Meldung zurück, kein Stacktrace.

### Manuell testen

Mit dem mitgelieferten Client, der den Server über stdio startet:

```sh
.venv/bin/python scripts/try_mcp_client.py --variant A                      # Tools und Schemas anzeigen
.venv/bin/python scripts/try_mcp_client.py --variant B get_offers '{"product_id": "PB-005"}'
.venv/bin/python scripts/try_mcp_client.py --variant B search_products '{"query": "Travel 20"}'
```

Oder im [MCP Inspector](https://github.com/modelcontextprotocol/inspector), der Node.js und `npx` braucht und eine Browser-Oberfläche öffnet:

```sh
CATALOG_SOURCE=json npx @modelcontextprotocol/inspector .venv/bin/python mcp_server.py --variant B
```

### Auf Render deployen

Wenn der Agent lokal läuft, muss der MCP-Server nicht deployt werden, weil der Agent ihn selbst über stdio startet. Ein deployter Server lohnt sich nur, wenn der Client woanders läuft, z. B. ein Agent auf einem anderen Rechner oder ein MCP-Client mit Remote-URL.

[render.yaml](render.yaml) enthält dafür neben dem Shop einen zweiten Web-Service, `projekt-nano-powerbank-mcp`. Er startet den Server mit Streamable HTTP:

```sh
python mcp_server.py --transport http --host 0.0.0.0 --port $PORT
```

Der Server ist danach unter `https://projekt-nano-powerbank-mcp.onrender.com/mcp` erreichbar. Die genaue Adresse zeigt das Render-Dashboard.

- **Umgebungsvariablen**: `MCP_VARIANT` ist in `render.yaml` auf `B` gesetzt. `MONGODB_URI` fragt Render beim Anlegen ab (`sync: false`). Tragt denselben Wert wie beim Shop ein, damit beide Services dieselben Daten sehen.
- **`--host 0.0.0.0` ist Pflicht.** Mit dem Standard `127.0.0.1` ist der Server von außen nicht erreichbar. Außerdem schaltet das SDK dann einen DNS-Rebinding-Schutz ein, der nur `localhost` als Host-Header annimmt.
- **Kein Health-Check**: Weder `/` noch `/mcp` beantworten einen einfachen GET mit 200. Deshalb hat der Service keinen `healthCheckPath`.
- **Free-Plan**: Nach etwa 15 Minuten ohne Anfragen fährt Render den Service herunter. Der erste Aufruf danach braucht dann rund eine Minute. Vor einer Vorführung einmal aufrufen. MCP-Sitzungen liegen im Speicher und gehen bei einem Neustart verloren. Der Client muss sich dann neu verbinden.
- **Offen erreichbar**: Der Server hat keine Anmeldung. Das ist vertretbar, weil alle Tools nur lesen und der Katalog ohnehin im Shop öffentlich ist. Jeder mit der URL kann die Tools aber aufrufen.
- **Beide Varianten online**: Kopiert den Service-Block in `render.yaml`, z. B. mit dem Namen `projekt-nano-powerbank-mcp-a` und `MCP_VARIANT: A`. Jede Variante bekommt dann ihre eigene URL.

Den Agenten gegen den deployten Server laufen lassen (`--variant` muss zur Variante des Servers passen):

```sh
.venv/bin/python agent.py --mcp-url https://projekt-nano-powerbank-mcp.onrender.com/mcp --variant B "Nuvora Slim 10, höchstens 27 Euro"
```

Mit dieser MCP-Adresse verlinkt der Agent auf den veröffentlichten Shop. Mit `--shop-url` oder `SHOP_URL` könnt ihr eine eigene Shop-Adresse setzen. [Shop auf Render](https://shop-projekt-ki.onrender.com)

## KI-Einkaufsagent

[agent.py](agent.py) versteht einen Auftrag in natürlicher Sprache, ruft Produkte und Angebote über den MCP-Server ab und empfiehlt ein Angebot oder sagt klar, dass keines passt. Das Sprachmodell läuft lokal über [Ollama](https://ollama.com/), andere OpenAI-kompatible Anbieter lassen sich per Umgebungsvariable einstellen.

```sh
ollama pull qwen3.5:9b                                     # einmalig, 7,6 GB
OLLAMA_CONTEXT_LENGTH=16384 ollama serve                   # eigenes Terminal

export CATALOG_SOURCE=json
.venv/bin/python scripts/demo_check.py                     # ist alles bereit?
.venv/bin/python agent.py "Nuvora Slim 10, höchstens 27 Euro, in 4 Werktagen, der Preis ist am wichtigsten"
.venv/bin/python agent.py                                  # Dialog
.venv/bin/python agent.py --show-offers "..."              # zeigt zusätzlich, welche Angebote jedes get_offers lieferte
.venv/bin/python agent.py --orders demo/auftraege.json --repeat 3   # Testreihe mit Protokollen in laeufe/
.venv/bin/python agent.py --orders demo/auftraege.json --runs-dir laeufe/probe   # eigener Ordner je Versuchsreihe
.venv/bin/python scripts/auswertung.py                     # Protokolle als Tabellen (Läufe, richtig, Fehler, Dauer)
```

Den MCP-Server startet der Agent selbst. Mit `--variant A|B` wählt man die Schnittstelle, mit `--mode code|model+code|model`, wer die Vorgaben prüft.

Für OpenAI nutzt der Agent `gpt-6-luna` über Chat Completions. Er setzt `reasoning_effort="none"`, damit Luna die Shop-Funktionen aufrufen kann. [OpenAI-Konfiguration](docs/agent.md#openai-statt-ollama)

- [docs/demo.md](docs/demo.md): Startfolge und Ablauf der Vorführung
- [docs/agent.md](docs/agent.md): Aufbau, Regeln, Laufprotokoll, Testergebnisse und Grenzen
- [docs/versuchsplan.md](docs/versuchsplan.md): Versuchsreihen für den Bericht, mit Befehlen, Laufzahlen und Dauer

## Tests

```sh
.venv/bin/python -m unittest discover -s tests -v
```

Die Tests setzen ihre Datenquelle selbst und laufen deshalb unabhängig davon, ob in der Shell `CATALOG_SOURCE` gesetzt ist. Sie brauchen weder Netz noch Sprachmodell.

- Shop-Tests ([tests/test_shop.py](tests/test_shop.py)): MongoDB ist durch eine Fake-Collection ersetzt.
- Die MCP-Tests prüfen beide Varianten über den In-Memory-Client des SDK mit dem lokalen Demokatalog. Für Sonderfälle wie „ausverkauft“ und „ohne Angebote“ verwenden sie zusätzliche Testdaten. [MCP-Tests](tests/test_mcp_server.py)
- Agenten-Tests ([tests/test_agent.py](tests/test_agent.py)): derselbe echte Server, aber ein simuliertes Sprachmodell.
- [tests/test_auswertung.py](tests/test_auswertung.py): das Auswertungsskript mit künstlichen Protokollen.

## Weitere Dokumentation

- [docs/projektstand.md](docs/projektstand.md): Anforderungen je Rolle, was erfüllt ist und was fehlt
- [docs/agent.md](docs/agent.md): KI-Einkaufsagent
- [docs/demo.md](docs/demo.md): Vorführung
- [docs/versuchsplan.md](docs/versuchsplan.md): Versuchsreihen nach der Antwort von Prof. Nanopoulos
- [docs/mcp_varianten.md](docs/mcp_varianten.md): Unterschiede A/B und Hypothesen
- [docs/fallstricke.md](docs/fallstricke.md): Stolperstellen, die schon in den Katalogdaten stecken
- [docs/lernweg.md](docs/lernweg.md): Entscheidungen, Alternativen, Versionen, Überraschungen
