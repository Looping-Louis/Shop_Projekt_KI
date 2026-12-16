# Vorführung des Einkaufsagenten

Vom frei formulierten Auftrag bis zur begründeten Empfehlung. Aufbau und Regeln des Agenten stehen in [agent.md](agent.md).

## Was bereit sein muss

| Baustein | Wird gebraucht für | Ohne ihn |
|---|---|---|
| Ollama mit geladenem Modell | Auftrag verstehen, Tools aufrufen, Begründung | technischer Fehler, dann Ausweichlösung |
| `mcp_server.py` (startet der Agent selbst) | alle Shopdaten | technischer Fehler, dann Ausweichlösung |
| Shop-Website | Werte vor Publikum abgleichen | Agent läuft weiter, Abgleich nur über die angezeigten Werte |
| gleiche `CATALOG_SOURCE` für Agent und Shop | gleiche Angebote in beiden | der Kurzcheck meldet die Abweichung |

Mit `CATALOG_SOURCE=json` lädt der lokale MCP-Server synthetische Demodaten. Zusammen mit einem lokalen Modell läuft die Vorführung offline. [Demokatalog](../tests/fixtures/demo_catalog.json)

## Einmalig vorbereiten (macOS)

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
brew install ollama
ollama serve                 # in einem eigenen Terminal, für den Download
ollama pull qwen3.5:9b       # 7,6 GB
```

## Startfolge

Drei Terminals, jeweils im Projektverzeichnis. Den Rechner ans Netzteil anschließen, aufgeklappt lassen und andere große Programme schließen.

**Terminal 1: Sprachmodell.** Läuft Ollama schon, dieses zuerst beenden. Die Kontextgröße lässt sich nur beim Start setzen. Ist sie zu klein, schneidet Ollama lange Tool-Antworten ab.

```sh
OLLAMA_CONTEXT_LENGTH=16384 OLLAMA_KEEP_ALIVE=60m ollama serve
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
.venv/bin/python agent.py
```

Der Kurzcheck prüft das Modell (und lädt es dabei in den Speicher), die Kontextgröße, beide MCP-Varianten und ob der Shop dieselben Angebote zeigt. Am Ende muss „Bereit für die Vorführung.“ stehen.

`agent.py` ohne Auftrag startet einen Dialog. Aufträge lassen sich dort einfügen, eine leere Eingabe beendet ihn. Mit `--variant A` läuft dieselbe Vorführung gegen die minimale Schnittstelle.

## Ablauf

Die Aufträge 1 bis 3 reichen für eine kurze Vorführung. Mit Qwen und Variante B dauerten sie je 17 bis 54 Sekunden, der erste Lauf am längsten. Zuletzt live geprüft am 15.12.2026: alle drei wie im Soll, B 44 bis 54 s, A 44 bis 73 s. Wer sie kurz vorher einmal durchlaufen lässt, wartet vor Publikum meist weniger. Die Wartezeit eignet sich, um die angezeigten Vorgaben und MCP-Aufrufe zu erklären. Das Soll wurde unabhängig vom Agenten aus dem lokalen Demokatalog berechnet, zuletzt am 15.12.2026 für den Stand mit 12 Produkten. Nach Änderungen am Demokatalog muss es neu berechnet werden. [Demokatalog](../tests/fixtures/demo_catalog.json)

**1. Preis am wichtigsten**

> Ich möchte die Nuvora Slim 10. Sie darf inklusive Versand höchstens 27 Euro kosten und muss in spätestens vier Werktagen da sein. Am wichtigsten ist mir der Preis.

Soll: `PB-006-A1`, Stromregal, 23,90 €, 3 Werktage.

**2. Zielkonflikt: derselbe Auftrag, anderer letzter Satz**

> Ich möchte die Nuvora Slim 10. Sie darf inklusive Versand höchstens 27 Euro kosten und muss in spätestens vier Werktagen da sein. Am wichtigsten ist mir eine schnelle Lieferung.

Soll: `PB-006-A3`, Ladepunkt Direkt, 26,90 €, 1 Werktag.

Zu zeigen: Alle drei Angebote erfüllen die harten Vorgaben. Nur die Vorliebe entscheidet. Dann den angezeigten Shop-Link öffnen und Preis, Versand und Lieferzeit vergleichen.

**3. Unerfüllbar**

> Ich brauche die Nuvora Slim 10 für maximal 24 Euro inklusive Versand, und sie muss spätestens nach einem Werktag ankommen.

Soll: kein passendes Angebot. `PB-006-A1` ist günstig genug, braucht aber 3 Werktage. `PB-006-A3` ist schnell genug, kostet aber 26,90 €.

Zu zeigen: „Kein passendes Angebot“ ist ein Ergebnis und etwas anderes als „Technischer Fehler“.

**Zusätzlich, wenn Zeit ist** (freie Suche über alle Produkte, dauert ein bis zwei Minuten):

| Auftrag | Soll | Besonderheit |
|---|---|---|
| Ich suche eine Powerbank, die mein Handy kabellos mit mindestens 15 Watt lädt. Sie soll insgesamt so günstig wie möglich sein. | `PB-005-A2`, 32,90 € | Ein anderes Angebot hat den niedrigeren Artikelpreis, wird mit Versand aber teurer |
| Ich suche eine Powerbank mit mindestens 20.000 mAh und mindestens 65 Watt über USB-C für mein Notebook, höchstens 45 Euro inklusive Versand, Lieferung in höchstens 2 Werktagen. Möglichst günstig. | `PB-009-A2`, 39,80 € | Mehrere harte Vorgaben ohne Produktnamen |

Alle fünf Aufträge stehen mit Soll in [demo/auftraege.json](../demo/auftraege.json). Vorab mehrfach prüfen:

```sh
.venv/bin/python agent.py --orders demo/auftraege.json --repeat 3
```

## Ausweichlösung

Fällt das Modell oder der MCP-Server aus, zeigt der Agent einen früheren echten Lauf. Das braucht weder Modell noch Server:

```sh
.venv/bin/python agent.py --replay demo/aufzeichnungen/preis.json
.venv/bin/python agent.py --replay demo/aufzeichnungen/lieferzeit.json
.venv/bin/python agent.py --replay demo/aufzeichnungen/unerfuellbar.json
```

Über und unter der Ausgabe steht „AUFZEICHNUNG vom …, KEIN LIVE-LAUF“. Das auch mündlich sagen. Läuft der Shop noch, lassen sich die Werte weiterhin dort abgleichen.

## Wenn etwas nicht klappt

| Meldung | Ursache | Abhilfe |
|---|---|---|
| „Das Sprachmodell ist unter … nicht erreichbar“ | Ollama läuft nicht | Terminal 1 starten |
| „model … not found“ | Modell nicht geladen | `ollama pull qwen3.5:9b` |
| „Kontextgröße: … Token“ zu klein | Ollama ohne `OLLAMA_CONTEXT_LENGTH` gestartet | Ollama beenden und wie oben starten |
| „Produktkatalog … nicht verfügbar“ | `CATALOG_SOURCE` fehlt in diesem Terminal | `export CATALOG_SOURCE=json` |
| Shop weicht vom MCP-Server ab | Shop und Agent nutzen verschiedene Quellen | beide mit derselben `CATALOG_SOURCE` starten |
| „Address already in use“ | Port belegt | anderen Port wählen und `SHOP_URL` passend setzen |

Das Log des MCP-Servers liegt in `laeufe/mcp_server.log`.
