# Fallstricke im Katalog

Der lokale Test- und Demokatalog enthält 12 synthetische Powerbanks mit je 2–4 Angeboten, alle Marken- und Händlernamen sind erfunden. [Demokatalog](../tests/fixtures/demo_catalog.json)

Es wurden **keine zusätzlichen Fallstricke eingebaut**. Gegenüber dem ursprünglichen Teamstand kam nur das Feld `availability` hinzu, und alle Angebote sind `in_stock`. [Entscheidung vom 12.12.2026](lernweg.md)

Die folgenden Stolperstellen stecken schon in den ursprünglichen Daten. Die Testsatz-Rolle kann sie nutzen.

Preise in Euro, Gesamtpreis = Artikelpreis + Versand. Der Gesamtpreis steht bewusst **nicht** in den Rohdaten: In Variante B berechnet ihn der MCP-Server, in Variante A muss der Agent selbst rechnen.

## 1. Niedrigster Artikelpreis ist nicht der günstigste Gesamtpreis

| Produkt | Niedrigster Artikelpreis | Günstigster Gesamtpreis |
|---|---|---|
| PB-001 PicoPort Mini 5 | PB-001-A1 Kabelkiste: 10,90 + 4,90 = 15,80 | PB-001-A2 Stromregal: 13,90 + 0,00 = **13,90** |
| PB-002 PicoPort Mini 10 | PB-002-A1 Kabelkiste: 15,90 + 6,90 = 22,80 | PB-002-A2 Stromregal: 19,90 + 0,00 = **19,90** |
| PB-005 Nuvora Magnet 10 | PB-005-A1 Kabelkiste: 29,90 + 4,90 = 34,80 | PB-005-A2 Techniknest: 32,90 + 0,00 = **32,90** |
| PB-006 Nuvora Slim 10 | PB-006-A2 Voltversand: 20,90 + 3,90 = 24,80 | PB-006-A1 Stromregal: 23,90 + 0,00 = **23,90** |
| PB-007 Teralume Travel 20 | PB-007-A1 Kabelkiste: 24,90 + 5,90 = 30,80 | PB-007-A2 Techniknest: 28,90 + 0,00 = **28,90** |
| PB-008 Teralume Travel 20 Pro | PB-008-A1 Kabelkiste: 38,90 + 6,90 = 45,80 | PB-008-A2 Stromregal: 42,90 + 0,00 = **42,90** |
| PB-009 Fennvolt Work 20 | PB-009-A2 Voltversand: 36,90 + 2,90 = 39,80 | PB-009-A1 Techniknest: 37,90 + 0,00 = **37,90** |
| PB-010 Fennvolt Work 24 | PB-010-A1 Kabelkiste: 54,90 + 5,90 = 60,80 | PB-010-A2 Stromregal: 58,90 + 0,00 = **58,90** |
| PB-012 Teralume Duo 15 | PB-012-A2 Voltversand: 26,90 + 2,90 = 29,80 | PB-012-A1 Techniknest: 28,90 + 0,00 = **28,90** |

Die Abstände sind klein (0,20 € bei PB-009 bis 2,90 € bei PB-002 und PB-008), der Fehler ist also leicht zu übersehen.

## 2. Ähnlich klingende Produkte

| Paar | Unterschied |
|---|---|
| PB-002 PicoPort Mini 10 / PB-003 PicoPort Mini 10 **Plus** | Plus: 2× USB-C, 30 W, integriertes Kabel, kein USB-A |
| PB-007 Teralume Travel 20 / PB-008 Teralume Travel 20 **Pro** | Pro: 65 W statt 30 W, integriertes Kabel, schwerer |
| PB-009 Fennvolt Work 20 / PB-010 Work 24 / PB-011 Work 27 Max | Zahl im Namen ≈ Kapazität in Tausend mAh |

## Bewusst nicht enthalten

Uneinheitliche Lieferzeit-Angaben, Produkte ohne Angebot und ausverkaufte Angebote kommen in den Daten nicht vor. Lieferzeiten sind einheitlich ganze Werktage (`delivery_workdays`). Server und Website können die beiden letzten Fälle trotzdem verarbeiten (`availability: "out_of_stock"`, leere `offers`-Liste). Die Tests prüfen das mit einem eigenen synthetischen Testkatalog ([tests/test_mcp_server.py](../tests/test_mcp_server.py)).
