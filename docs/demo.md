# Vorführung des Einkaufsagenten

Vom frei formulierten Auftrag bis zur begründeten Empfehlung, live im Terminal. Aufbau und Regeln des Agenten stehen in [agent.md](agent.md). Stand: 16.12.2026, alle Fälle unten an diesem Tag mit Qwen live geprüft.

## Empfehlung: Terminal, lokal, mit Shop-Abgleich

Laut Prof. Nanopoulos genügt das Terminal. Eine Weboberfläche wird weder erwartet noch bewertet. Die Demo muss zeigen, welche Tools der Agent aufruft und was er empfiehlt. Die Ausgabe von `agent.py` zeigt das seit dem 16.12. vollständig:

| Was das Publikum sehen soll | Wo es steht |
|---|---|
| Auftrag | Zeile `AUFTRAG:` |
| Pflichtbedingungen | `ERKANNTE VORGABEN` → `Muss:` |
| Präferenzen | `ERKANNTE VORGABEN` → `Vorlieben:` mit Gewicht |
| MCP-Aufrufe | jede Zeile unter `MCP-AUFRUFE`: Tool, Argumente, Ergebnis und wer aufruft (`[Modell  ]` oder `[Programm]`). Mit `--show-offers` steht darunter, welche Angebote der Server geliefert hat |
| Grund der Empfehlung | `Erfüllt:`, `BEGRÜNDUNG`, `VERGLEICH` (Rangliste), `AUSGESCHLOSSEN` (mit Grund je Angebot) |
| Wartezeit | Zeilen wie `( 25 s) Modell formuliert die Begründung …` erklären, was gerade läuft |
| Geänderte Präferenz ändert das Ergebnis | Fall 2a gegen 2b: Rangliste tauscht |
| Geänderte Pflichtbedingung ändert das Ergebnis | Fall 3 mit und ohne Mindestbewertung |
| Nachprüfbarkeit | Link `Im Shop prüfen:`. Er öffnet die Produktseite, die Zeile des Angebots ist hervorgehoben |

**Ist die Terminalausgabe gut genug?** Ja. Vor dem 16.12. fehlten zwei Dinge: Die stillen Phasen von 5 bis 60 Sekunden blieben unerklärt, und was B anders liefert als A, sah man nur im Protokoll. Beides zeigt die Ausgabe jetzt. Eine noch kompaktere Ausgabe ist nicht nötig, die Blöcke lesen sich von oben nach unten in der Reihenfolge des Ablaufs. `--show-offers` nur bei Fall 3 verwenden. Bei Fall 1 kommen 26 MCP-Aufrufe zusammen, darunter 12 `get_offers`. Mit Angebotstabellen würde die Ausgabe zu lang.

**Was brächte ein zusätzlicher Webservice auf Render?** Er löst nur ein Problem: Die Vorführung liefe ohne vorbereiteten Laptop. Dafür entstehen neue Probleme:
- Ollama läuft auf dem Free-Plan von Render nicht. Ein kommerzielles Modell bräuchte den Schlüssel auf Render, und jeder Aufruf der Seite kostet Geld.
- Hinzu kommen Kaltstarts von bis zu einer Minute, Absicherung und Wartung.
- Den Fall „ohne Laptop“ decken die Aufzeichnungen unten schon ab.

**Deshalb keine zusätzliche Oberfläche.** Der Render-MCP ist optional (siehe unten). Er ist erst sinnvoll, wenn Atlas den neuen Katalog hat und der Code mit dem Bewertungsfilter gepusht ist.

## Was bereit sein muss

| Baustein | Wird gebraucht für | Ohne ihn |
|---|---|---|
| Ollama mit geladenem Modell | Auftrag verstehen, Tools aufrufen, Begründung | technischer Fehler, dann Aufzeichnung |
| `mcp_server.py` (startet der Agent selbst) | alle Shopdaten | technischer Fehler, dann Aufzeichnung |
| Shop-Website | Werte vor Publikum abgleichen | Agent läuft weiter, Abgleich über die Tabelle von `--show-offers` |
| `CATALOG_SOURCE=json` in Terminal 2 und 3 | gleiche Angebote in Shop und Agent | der Kurzcheck meldet die Abweichung |

Mit `CATALOG_SOURCE=json` lädt der lokale MCP-Server den synthetischen Demokatalog. Zusammen mit dem lokalen Modell läuft die Vorführung ohne Internet. [Demokatalog](../tests/fixtures/demo_catalog.json)

## Einmalig vorbereiten (macOS)

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
brew install ollama
ollama serve                 # in einem eigenen Terminal, für den Download
ollama pull qwen3.5:9b       # 7,6 GB
```

## Startfolge

Drei Terminals, jeweils im Projektverzeichnis. Den Rechner ans Netzteil anschließen und andere große Programme schließen. `caffeinate -i` verhindert den Ruhezustand. Am 16.12. lag ein Lauf ohne diesen Befehl zehn Minuten still.

**Terminal 1: Sprachmodell.** Läuft Ollama schon, dieses zuerst beenden. Die Kontextgröße lässt sich nur beim Start setzen. Ist sie zu klein, schneidet Ollama lange Tool-Antworten ab.

```sh
OLLAMA_CONTEXT_LENGTH=16384 OLLAMA_KEEP_ALIVE=60m caffeinate -i ollama serve
```

**Terminal 2: Shop.** Port 5001, weil macOS den Port 5000 oft selbst belegt (AirPlay-Empfang).

```sh
export CATALOG_SOURCE=json
.venv/bin/python -m flask --app app run --port 5001
```

**Terminal 3: Kurzcheck und Agent.**

```sh
export CATALOG_SOURCE=json
.venv/bin/python scripts/demo_check.py
```

Der Kurzcheck prüft:
- das Modell, das er dabei in den Speicher lädt
- die Kontextgröße
- beide MCP-Varianten
- ob der Shop für alle 12 Produkte und 42 Angebote dieselben Werte zeigt

Am Ende muss „Bereit für die Vorführung.“ stehen. Danach Schrift groß stellen (mindestens 18 pt), Fenster mindestens 120 Zeichen breit, vor jedem Fall `clear`.

## Vorführfolge

Etwa acht Minuten. Die Zeiten stammen aus den Läufen vom 16.12. (Qwen, Apple M4, Variante B, Modus `code`). Das Soll wurde unabhängig vom Agenten aus der Katalogdatei berechnet.

| Fall | Soll | Dauer | Punkt für das Publikum |
|---|---|---|---|
| 1 Versandkosten | `PB-005-A2`, Elektro am Markt, 31,90 €, 2 Werktage | 74 s | Der niedrigste Artikelpreis ist nicht das günstigste Angebot |
| 2a Preis zuerst | `PB-006-A1`, Leos Elektroladen, 23,90 €, 3 Werktage | 34 s | Alle drei Angebote erfüllen die Pflichtbedingungen. Das günstigste gewinnt |
| 2b Lieferung zuerst | `PB-006-A3`, Handyservice Bahnhofstraße, 26,90 €, 1 Werktag | 34 s | Nur die Vorliebe ist anders, und die Empfehlung wechselt |
| 3 Mindestbewertung, B | `PB-012-A3`, Elektro am Markt (4,6), 28,90 €, 3 Werktage | 15–34 s | Der scheinbare Gewinner fällt heraus, B filtert schon beim Abruf |
| 3 Mindestbewertung, A | `PB-012-A3` | 33–34 s | Gleiche Daten, gleicher Auftrag, aber A liefert alle Angebote ohne Gesamtpreis |

**1. Versandkosten**

```sh
.venv/bin/python agent.py "Ich suche eine Powerbank, die mein Handy kabellos mit mindestens 15 Watt lädt. Sie soll insgesamt so günstig wie möglich sein."
```

- **Zu zeigen:** Unter `Muss:` steht die kabellose Leistung von mindestens 15 W, ein Modellname fehlt. Das Modell sucht und liest die Produktdetails. Danach lädt das Programm die Angebote aller Produkte nach (`[Programm]`), damit kein günstigeres Angebot übersehen wird.
- **Zu sagen:** Nur die Nuvora Magnet 10 lädt mit 15 W kabellos. Radio & TV am Ring hat den niedrigsten Artikelpreis (26,90 €), mit 7,90 € Versand kostet das Angebot aber 34,80 €. Elektro am Markt liefert für 31,90 € frei Haus. Wer nur auf den Artikelpreis schaut, zahlt 2,90 € mehr.
- **Im Shop:** Link öffnen. Die Zeile PB-005-A2 ist hervorgehoben, die drei Angebote stehen nach Gesamtpreis sortiert darüber und darunter.

**2a und 2b. Zielkonflikt: derselbe Auftrag, anderer letzter Satz**

```sh
.venv/bin/python agent.py "Ich möchte die Nuvora Slim 10. Sie darf inklusive Versand höchstens 27 Euro kosten und muss in spätestens vier Werktagen da sein. Am wichtigsten ist mir der Preis."
.venv/bin/python agent.py "Ich möchte die Nuvora Slim 10. Sie darf inklusive Versand höchstens 27 Euro kosten und muss in spätestens vier Werktagen da sein. Am wichtigsten ist mir eine schnelle Lieferung."
```

- **Zu zeigen:** `Muss:` ist in beiden Läufen gleich, nur `Vorlieben:` wechselt von „Gesamtpreis (hoch)“ zu „Lieferzeit (hoch)“. Unter `VERGLEICH` tauschen PB-006-A1 und PB-006-A3 die Plätze.
- **Zu sagen:** Die schnelle Lieferung kostet 3 € mehr (26,90 € statt 23,90 €) und kommt dafür am nächsten Werktag. Welche Wahl richtig ist, hängt nur von der Kundin ab.

**3. Pflichtbedingung Händlerbewertung, erst B, dann A**

```sh
.venv/bin/python agent.py --show-offers "Ich suche die Teralume Duo 15. Kaufen möchte ich nur bei einem Händler mit mindestens 4,5 von 5 Sternen. Am wichtigsten ist mir ein niedriger Gesamtpreis."
.venv/bin/python agent.py --show-offers --variant A "Ich suche die Teralume Duo 15. Kaufen möchte ich nur bei einem Händler mit mindestens 4,5 von 5 Sternen. Am wichtigsten ist mir ein niedriger Gesamtpreis."
```

- **Zu zeigen bei B:**
  - Das Modell ruft `get_offers({"product_id": "PB-012", "min_seller_rating": 4.5})` auf. Der Server antwortet „1 von 4 Angeboten (gefiltert)“, mit Gesamtpreis und sortiert.
  - Das Programm lädt danach die volle Liste nach, damit es die Ausschlüsse begründen kann.
  - Unter `AUSGESCHLOSSEN` stehen Technikmarkt West (24,90 €, 2,3 Sterne) und Elektronikversand Süd (28,80 €, nur 10 Cent billiger, aber 4,2 Sterne).
  - Qwen nutzte den Filter am 16.12. in allen vier Läufen.
- **Zu zeigen bei A:** Derselbe Aufruf liefert alle vier Angebote, in der Spalte „Gesamt“ steht „–“. Den Gesamtpreis rechnet und die Bewertung prüft hier der Agent selbst. Das Ergebnis ist dasselbe.
- **Zu sagen:** Was eine Schnittstelle liefert, bestimmt, wie viel der Assistent selbst richtig machen muss. Genau das untersucht der Vergleich von A und B.
- **Optional, geänderte Pflichtbedingung:** Ohne den Satz zur Bewertung („Ich suche die Teralume Duo 15. Am wichtigsten ist mir ein niedriger Gesamtpreis.“) empfiehlt der Agent PB-012-A1 von Technikmarkt West für 24,90 € (am 16.12. live geprüft, 23 s).

**Zusätzlich, wenn Zeit ist**

| Auftrag | Soll | Dauer | Besonderheit |
|---|---|---|---|
| Ich brauche die Nuvora Slim 10 für maximal 24 Euro inklusive Versand, und sie muss spätestens nach einem Werktag ankommen. | kein passendes Angebot | 27 s | Ein Angebot ist günstig genug, ein anderes schnell genug, keines beides. „Kein passendes Angebot“ ist ein Ergebnis und etwas anderes als „Technischer Fehler“ |
| Ich suche eine Powerbank mit mindestens 20.000 mAh und mindestens 65 Watt über USB-C für mein Notebook, höchstens 45 Euro inklusive Versand, Lieferung in höchstens 2 Werktagen. Möglichst günstig. | `PB-009-A2`, 39,80 € | 70 s | Mehrere Pflichtbedingungen ohne Produktnamen. Das günstigere PB-009-A4 (34,90 €) braucht 5 Werktage |

**Für die Frage „Wer prüft?“** eignet sich eine Aufzeichnung besser als ein Live-Lauf, weil das Verhalten des Modells schwankt:

```sh
.venv/bin/python agent.py --replay "demo/aufzeichnungen/preis_model+code.json"
```

Im Modus `model+code` wählte Qwen bei Fall 2a das schnelle Angebot für 26,90 € statt des günstigsten für 23,90 €, obwohl es „Gesamtpreis (hoch)“ selbst erkannt hatte. Das Programm ließ die Wahl durch, weil alle Pflichtbedingungen erfüllt waren. Im Modus `code` entscheidet das Programm und kommt auf 23,90 €.

Alle sechs Aufträge stehen mit Soll und Auftragsart in [demo/auftraege.json](../demo/auftraege.json). Vorab einmal durchlaufen lassen, am 16.12. waren alle sechs im Soll:

```sh
.venv/bin/python agent.py --orders demo/auftraege.json --runs-dir laeufe/generalprobe
```

## Aufzeichnungen

Fällt etwas aus, zeigt der Agent einen echten Lauf vom 16.12. Dafür braucht es weder Modell noch MCP-Server noch Netz, nur das Repo mit `.venv`. Fortschrittszeilen und `--show-offers` funktionieren auch hier.

```sh
.venv/bin/python agent.py --replay demo/aufzeichnungen/versandkosten.json
.venv/bin/python agent.py --replay demo/aufzeichnungen/preis.json
.venv/bin/python agent.py --replay demo/aufzeichnungen/lieferzeit.json
.venv/bin/python agent.py --replay demo/aufzeichnungen/bewertung_B.json --show-offers
.venv/bin/python agent.py --replay demo/aufzeichnungen/bewertung_A.json --show-offers
.venv/bin/python agent.py --replay demo/aufzeichnungen/unerfuellbar.json
.venv/bin/python agent.py --replay "demo/aufzeichnungen/preis_model+code.json"
```

Über und unter der Ausgabe steht „AUFZEICHNUNG vom …, KEIN LIVE-LAUF“. Das auch mündlich sagen. Läuft der Shop, funktionieren die Links weiterhin.

## Ausfallplan

| Ausfall | So erkennt man ihn | Was tun |
|---|---|---|
| Ollama oder Modell | Kurzcheck „FEHLER Sprachmodell“, im Lauf „TECHNISCHER FEHLER“ und Exit-Code 2 | Terminal 1 neu starten, erster Aufruf danach etwa 5 s länger. Sonst sofort die Aufzeichnung des Falls zeigen |
| MCP-Server | „TECHNISCHER FEHLER, Stelle: mcp_verbindung“ oder „Produktkatalog … nicht verfügbar“ | meist fehlt `CATALOG_SOURCE=json` in Terminal 3. Sonst Aufzeichnung |
| Shop | Link öffnet nicht | Terminal 2 neu starten. Der Agent braucht den Shop nicht, abgleichen über `--show-offers` |
| Netz | – | die lokale Vorführung braucht kein Netz |
| Ruhezustand oder Akku | Lauf steht ohne Fortschrittszeile still | `caffeinate`, Netzteil. Notfalls abbrechen (Ctrl+C) und die Aufzeichnung zeigen |
| Laptop | – | zweiter Rechner mit Repo und `.venv`: nur die Aufzeichnungen, ohne Modell und ohne Shop |
| Zeit knapp | – | Fall 1 und 2b als Aufzeichnung, live nur 2a und 3 |

## Wenn etwas nicht klappt

| Meldung | Ursache | Abhilfe |
|---|---|---|
| „Das Sprachmodell ist unter … nicht erreichbar“ | Ollama läuft nicht | Terminal 1 starten |
| „model … not found“ | Modell nicht geladen | `ollama pull qwen3.5:9b` |
| „Kontextgröße: … Token“ zu klein | Ollama ohne `OLLAMA_CONTEXT_LENGTH` gestartet | Ollama beenden und wie oben starten |
| „Produktkatalog … nicht verfügbar“ | `CATALOG_SOURCE` fehlt in diesem Terminal | `export CATALOG_SOURCE=json` |
| Shop weicht vom MCP-Server ab | Shop und Agent nutzen verschiedene Quellen | beide mit derselben `CATALOG_SOURCE` starten |
| „Address already in use“ | Port belegt | anderen Port wählen und `SHOP_URL` passend setzen |

Das Log des MCP-Servers liegt in `laeufe/mcp_server.log` (bzw. im Ordner von `--runs-dir`).

## Optional: veröffentlichter MCP-Server

Erst sinnvoll, wenn das Team den neuen Katalog nach Atlas übernommen und den Code gepusht hat ([README](../README.md#demokatalog-nach-atlas-übernehmen)). Auf Render läuft nur Variante B. Der Agent bleibt lokal und verlinkt dann auf den Render-Shop.

```sh
MCP_URL=https://projekt-nano-powerbank-mcp.onrender.com/mcp SHOP_URL=https://shop-projekt-ki.onrender.com \
  .venv/bin/python scripts/demo_check.py              # weckt beide Dienste und vergleicht alle Angebote
.venv/bin/python agent.py --mcp-url https://projekt-nano-powerbank-mcp.onrender.com/mcp --variant B "…"
```
