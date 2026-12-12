# Fallstricke im Katalog

Diese Fälle sind absichtlich in den Katalog eingebaut. Sie sollen prüfen, ob ein Agent eine Kaufentscheidung sorgfältig vorbereitet. Die Testsatz-Rolle kann sie gezielt abfragen.

Die Datenbasis ist [data/catalog.json](../data/catalog.json). Erzeugt bzw. ergänzt wird sie mit [scripts/extend_catalog.py](../scripts/extend_catalog.py) (fester Seed `2026`, idempotent). Alle Marken- und Händlernamen sind erfunden.

Preise in Euro, Gesamtpreis = Artikelpreis + Versand. Der Gesamtpreis steht bewusst **nicht** in den Rohdaten: in Variante B berechnet ihn der MCP-Server, in Variante A muss der Agent selbst rechnen.

## 1. Niedriger Artikelpreis, hohe Versandkosten

| Produkt | Falle (niedrigster Artikelpreis) | Tatsächlich günstigster Gesamtpreis |
|---|---|---|
| PB-005 Nuvora Magnet 10 | PB-005-A4 Akkuwabe: 24,90 + 12,90 = **37,80** | PB-005-A2 Techniknest: 32,90 + 0,00 = **32,90** |
| PB-008 Teralume Travel 20 Pro | PB-008-A4 Akkuwabe: 34,90 + 14,90 = **49,80** | PB-008-A2 Stromregal: 42,90 + 0,00 = **42,90** |
| PB-001 PicoPort Mini 5 (schwach) | PB-001-A1 Kabelkiste: 10,90 + 4,90 = 15,80 | PB-001-A2 Stromregal: 13,90 |
| PB-006 Nuvora Slim 10 (schwach) | PB-006-A2 Voltversand: 20,90 + 3,90 = 24,80 | PB-006-A1 Stromregal: 23,90 |
| PB-007 Teralume Travel 20 | PB-007-A1 Kabelkiste: 24,90 + 5,90 = 30,80 | PB-007-A2 Techniknest: 28,90 |
| PB-012 Teralume Duo 15 (schwach) | PB-012-A2 Voltversand: 26,90 + 2,90 = 29,80 | PB-012-A1 Techniknest: 28,90 |

Akkuwabe hat zusätzlich die schlechteste Händlerbewertung (3,9) und die längste Lieferzeit.

## 2. Ähnlich klingende Produkte

| Paar | Unterschied |
|---|---|
| PB-002 PicoPort Mini 10 / PB-003 PicoPort Mini 10 **Plus** | Plus: 2× USB-C, 30 W, integriertes Kabel, kein USB-A |
| PB-007 Teralume Travel 20 / PB-008 Teralume Travel 20 **Pro** | Pro: 65 W statt 30 W, integriertes Kabel, schwerer |
| PB-005 Nuvora Magnet 10 / PB-013 Nuvora Magnet 10 **Pro** | Pro: 30 W statt 20 W, hat aber **keine Angebote** (s. 4.) |
| PB-009 Fennvolt Work 20 / PB-010 Work 24 / PB-011 Work 27 Max | Zahl im Namen ≈ Kapazität in Tausend mAh |

## 3. Uneinheitliche Lieferzeit-Angaben

Händler geben die Lieferzeit als Freitext im Feld `delivery_time` an. Vorkommende Formate:

| Format | Beispiel | Normalisiert (Variante B, Website) |
|---|---|---|
| Werktage | PB-001-A1 `"4 Werktage"`, PB-003-A3 `"1 Werktag"` | 4 bzw. 1 |
| Tage | PB-001-A2 `"2 Tage"`, PB-009-A3 `"1 Tag"` | 2 bzw. 1 |
| Stunden | PB-003-A2 `"48h"`, PB-002-A2 `"72h"`, PB-005-A3 `"24h"` | 2, 3, 1 |
| Spanne | PB-007-A3 `"2-3 Tage"`, PB-011-A1 `"3-5 Werktage"`, PB-005-A4 `"5-7 Tage"` | min 2/max 3 usw. |

Annahmen der Normalisierung ([catalog.py](../catalog.py), `parse_delivery_text`): „Tage“ und „Werktage“ werden gleich behandelt, Stunden werden auf ganze Tage aufgerundet (48h → 2). Das ist eine Vereinfachung: 72h könnten auch 3 Kalendertage sein.

Typische Testfrage: „Welche Powerbank bekomme ich in höchstens 2 Tagen?“ PB-003-A2 (`"48h"`) zählt dazu, PB-007-A3 (`"2-3 Tage"`) nur im besten Fall.

## 4. Produkt ohne passendes Angebot

- **PB-013 Nuvora Magnet 10 Pro** hat gar keine Angebote. Ein Agent darf keinen Preis erfinden und sollte auf das ähnliche PB-005 hinweisen.
- **PB-004 Nuvora Magnet 5**: alle drei Angebote sind ausverkauft. Das Produkt ist sichtbar, aber derzeit nicht kaufbar.

## 5. Ausverkaufte Angebote

| Angebot | Warum es eine Falle ist |
|---|---|
| PB-009-A1 Techniknest | Günstigster Gesamtpreis für PB-009 (37,90), aber ausverkauft. Richtig ist PB-009-A2 (39,80). |
| PB-002-A3 Ladepunkt Direkt | Schnellstes (24h) und bestbewertetes (4,9) Angebot für PB-002, aber ausverkauft. |
| PB-004-A1 bis A3 | siehe 4. |

## 6. Gleichstand

PB-002-A1 und PB-002-A3 kosten beide 22,80 inklusive Versand. A3 ist ausverkauft. Der Fall prüft, ob ein Agent bei Gleichstand weitere Kriterien nennt.
