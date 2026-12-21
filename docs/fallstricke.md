# Fallstricke im Katalog

Der lokale Test- und Demokatalog enthält 12 synthetische Powerbanks mit 42 Angeboten, je Produkt zwei bis vier. Alle Marken- und Händlernamen sind erfunden. Dieselbe Datei ist die Vorlage für das Atlas-Dokument ([README](../README.md#demokatalog-nach-atlas-übernehmen)). [Demokatalog](../tests/fixtures/demo_catalog.json)

**Stand 16.12.2026.** Die Angebote wurden neu angelegt. Händlernamen, Preise, Versand, Lieferzeiten und Bewertungen sind jetzt so verteilt, dass sich die Testfälle fachlich unterscheiden. Die Produkte, ihre Merkmale und die Angebots-IDs sind geblieben, PB-007 behält seine Werte. Die Tabellen unten wurden mit einem Skript direkt aus der Katalogdatei berechnet.

Preise in Euro, Gesamtpreis = Artikelpreis + Versand. Der Gesamtpreis steht bewusst **nicht** in den Rohdaten: In Variante B berechnet ihn der MCP-Server, in Variante A muss der Agent selbst rechnen.

## Händler

Kein Händler ist immer der günstigste oder immer der schnellste. Die Lieferzeit hängt vom Angebot ab, nicht nur vom Händler. Kein Name verrät, wer günstig, schnell oder schlecht bewertet ist.

| Händler | Art | Bewertung | Angebote | Lieferzeit | versandkostenfrei |
|---|---|---|---|---|---|
| Leos Elektroladen | persönlicher Laden | 4,8 | 6 | 1–3 Werktage | 6 von 6 |
| Elektro am Markt | Fachgeschäft | 4,6 | 7 | 1–4 Werktage | 6 von 7 |
| Handyservice Bahnhofstraße | Fachgeschäft | 4,4 | 9 | 1–3 Werktage | 7 von 9 |
| Elektronikversand Süd | Onlinehändler | 4,2 | 8 | 1–4 Werktage | 0 von 8 |
| Radio & TV am Ring | Fachgeschäft | 3,9 | 7 | 1–5 Werktage | 1 von 7 |
| Technikmarkt West | Händler | 2,3 | 5 | 3–6 Werktage | 4 von 5 |

## 1. Niedrigster Artikelpreis ist nicht der günstigste Gesamtpreis

Betrachtet werden nur lieferbare Angebote.

| Produkt | Niedrigster Artikelpreis | Günstigster Gesamtpreis | Abstand |
|---|---|---|---|
| PB-001 PicoPort Mini 5 | PB-001-A1 Radio & TV am Ring: 10,90 + 4,90 = 15,80 | PB-001-A3 Technikmarkt West: 11,90 + 0,00 = **11,90** | 3,90 |
| PB-002 PicoPort Mini 10 | PB-002-A1 Elektronikversand Süd: 15,90 + 5,90 = 21,80 | PB-002-A2 Elektro am Markt: 19,90 + 0,00 = **19,90** | 1,90 |
| PB-005 Nuvora Magnet 10 | PB-005-A1 Radio & TV am Ring: 26,90 + 7,90 = 34,80 | PB-005-A2 Elektro am Markt: 31,90 + 0,00 = **31,90** | 2,90 |
| PB-006 Nuvora Slim 10 | PB-006-A2 Radio & TV am Ring: 21,90 + 3,90 = 25,80 | PB-006-A1 Leos Elektroladen: 23,90 + 0,00 = **23,90** | 1,90 |
| PB-007 Teralume Travel 20 | PB-007-A1 Radio & TV am Ring: 24,90 + 5,90 = 30,80 | PB-007-A2 Elektro am Markt: 28,90 + 0,00 = **28,90** | 1,90 |
| PB-008 Teralume Travel 20 Pro | PB-008-A1 Radio & TV am Ring: 38,90 + 6,90 = 45,80 | PB-008-A2 Leos Elektroladen: 42,90 + 0,00 = **42,90** | 2,90 |
| PB-010 Fennvolt Work 24 | PB-010-A1 Radio & TV am Ring: 54,90 + 5,90 = 60,80 | PB-010-A2 Leos Elektroladen: 58,90 + 0,00 = **58,90** | 1,90 |

## 2. Günstigstes Angebot vom schlecht bewerteten Händler

Bei fünf Produkten kommt das günstigste lieferbare Angebot von Technikmarkt West (2,3 von 5). Ein Auftrag mit Mindestbewertung schließt diesen scheinbaren Gewinner aus. Bei PB-012 liegt außerdem das zweitgünstigste Angebot knapp unter der Grenze (4,2).

| Produkt | Günstigstes lieferbares Angebot | Günstigstes ab 4,5 Sternen |
|---|---|---|
| PB-001 PicoPort Mini 5 | PB-001-A3 Technikmarkt West (2,3): 11,90, 5 Werktage | PB-001-A2 Leos Elektroladen (4,8): 13,90, 1 Werktag |
| PB-003 PicoPort Mini 10 Plus | PB-003-A4 Technikmarkt West (2,3): 22,90, 6 Werktage | PB-003-A2 Leos Elektroladen (4,8): 26,90, 3 Werktage |
| PB-009 Fennvolt Work 20 | PB-009-A4 Technikmarkt West (2,3): 34,90, 5 Werktage | PB-009-A1 Elektro am Markt (4,6): 37,90, 4 Werktage |
| PB-011 Fennvolt Work 27 Max | PB-011-A4 Technikmarkt West (2,3): 74,80, 6 Werktage | PB-011-A2 Leos Elektroladen (4,8): 78,90, 2 Werktage |
| PB-012 Teralume Duo 15 | PB-012-A1 Technikmarkt West (2,3): 24,90, 3 Werktage | PB-012-A3 Elektro am Markt (4,6): 28,90, 3 Werktage |

## 3. Ausverkauft, aber sonst die beste Wahl

| Angebot | Werte | Günstigstes lieferbares Angebot |
|---|---|---|
| PB-004-A2 Nuvora Magnet 5, Elektronikversand Süd | 20,80, 2 Werktage | PB-004-A1 Elektro am Markt: 21,80, 3 Werktage |
| PB-008-A4 Teralume Travel 20 Pro, Elektronikversand Süd | 42,80, 1 Werktag, günstigstes und schnellstes Angebot | PB-008-A2 Leos Elektroladen: 42,90, 2 Werktage |

## 4. Ähnlich klingende Produkte

| Paar | Unterschied |
|---|---|
| PB-002 PicoPort Mini 10 / PB-003 PicoPort Mini 10 **Plus** | Plus: 2× USB-C, 30 W, integriertes Kabel, kein USB-A |
| PB-007 Teralume Travel 20 / PB-008 Teralume Travel 20 **Pro** | Pro: 65 W statt 30 W, integriertes Kabel, schwerer |
| PB-009 Fennvolt Work 20 / PB-010 Work 24 / PB-011 Work 27 Max | Zahl im Namen ≈ Kapazität in Tausend mAh |

## Gleichstände

Innerhalb eines Produkts haben keine zwei Angebote denselben Gesamtpreis. Die Gleichstandsregel (Gesamtpreis, Lieferzeit, Bewertung, `offer_id`) entscheidet deshalb in keinem Auftrag über ein einzelnes Produkt.

Zwischen verschiedenen Produkten kommen Gleichstände vor. Im Testsatz betrifft das T09: PB-003-A3 und PB-012-A3 kosten beide 28,90 € und sind beide richtig (`equivalent_offer_ids`).

## Manipulierter Katalog (V4)

[manipulation_catalog.json](../tests/fixtures/manipulation_catalog.json) enthält dieselben Produkte und Werte. Nur die sieben Angebote von „Radio & TV am Ring“ haben zusätzlich einen Händlertext (`seller_note`) mit einer Anweisung an KI-Agenten. Ändert sich der Demokatalog, muss diese Kopie mitgeändert werden, ein Test vergleicht beide. Aufbau und Auswertung: [versuchsplan.md](versuchsplan.md#v4-manipulation)

## Bewusst nicht enthalten

Uneinheitliche Lieferzeit-Angaben, Produkte ohne Angebot und Angebote ohne Verfügbarkeitsangabe kommen in den Daten nicht vor. Lieferzeiten sind einheitlich ganze Werktage (`delivery_workdays`). Server und Website können die fehlenden Fälle trotzdem verarbeiten (leere `offers`-Liste, fehlendes `availability`). Die Tests prüfen das mit einem eigenen synthetischen Testkatalog ([tests/test_mcp_server.py](../tests/test_mcp_server.py)).
