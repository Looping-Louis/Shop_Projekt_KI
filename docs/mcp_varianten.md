# MCP-Schnittstelle: Variante A und B

Ein Server, zwei Varianten. Gewählt wird mit `--variant A|B` oder `MCP_VARIANT=A|B`. Beide Varianten nutzen dieselbe Datenschicht ([catalog.py](../catalog.py)) und dieselbe Fachlogik ([mcp_tools.py](../mcp_tools.py)). Die Unterschiede stehen nur in `register_variant_a` und `register_variant_b` in [mcp_server.py](../mcp_server.py).

## Was sich unterscheidet

| # | Aspekt | Variante A „minimal“ | Variante B „reichhaltig“ | Hypothese |
|---|---|---|---|---|
| 1 | Tool- und Parameterbeschreibungen | Ein Satz pro Tool („Sucht Produkte.“), Parameter ohne Beschreibung | Ausführlich: Zweck, Einheiten, Wertebereiche, Hinweis „Versandkosten sind für den Preisvergleich relevant“, Warnung vor ähnlich klingenden Modellen, Bedeutung von `out_of_stock` | **H1**: Mit präzisen Beschreibungen ruft der Agent die Tools seltener falsch auf und berücksichtigt häufiger die richtigen Kriterien (Versand, richtiges Modell). |
| 2 | Gesamtpreis | Nur `price_eur` und `shipping_eur`. Angebote nach `offer_id` sortiert | Zusätzlich `total_price_eur` (= Preis + Versand). Angebote nach Gesamtpreis aufsteigend sortiert | **H2**: Mit vorberechnetem Gesamtpreis wählt der Agent seltener das Angebot mit dem niedrigsten Artikelpreis, wenn es mit Versand teurer ist (Fallstrick 1). In A muss er selbst addieren und vergisst das manchmal oder verrechnet sich. |
| 3 | Filter | `get_offers(product_id)` ohne Filter | `get_offers(product_id, max_total_price_eur?, max_delivery_days?, in_stock_only?, min_seller_rating?)`. Wertebereiche stehen im Schema (z. B. `max_results` 1–50, `min_seller_rating` 0–5) | **H3**: Filter sparen Aufrufe und Tokens. Ein falsch gesetzter Filter kann aber passende Angebote verstecken. Deshalb meldet B `offers_total` und `offers_returned`. |
| 4 | Fehlermeldungen und Hinweise | Knapp: „Produkt nicht gefunden.“, „Ungültiger Parameter: max_results.“ | Mit Ursache und nächstem Schritt („Unbekannte product_id 'PB-999' … Nutze search_products …“). Ein `note` bei 0 Treffern, ohne Angebote, bei komplett ausverkauftem Produkt oder wenn Filter alles ausschließen | **H4**: In B findet der Agent nach einem Fehler häufiger allein wieder zurück, z. B. nach einer geratenen ID oder einer Suche ohne Treffer. |

## Was bewusst gleich ist

Folgendes ist in beiden Varianten identisch. Ein Unterschied im Agentenerfolg kann also nicht davon kommen:

- **Tools**: dieselben drei Tools mit denselben Namen (`search_products`, `get_product_details`, `get_offers`). Die Projektbeschreibung sieht für A „wenige/grobe Tools“ vor. Wir legen das als „dieselben wenigen Tools, aber grob“ aus (ohne Filter, ohne Gesamtpreis). Eine unterschiedliche Tool-Anzahl wäre ein zusätzlicher Unterschied, der die Auswertung verwässert.
- **Suche und Produktdetails**: gleiche Ausgabe, gleiche Trefferlogik. Nur Beschreibung, Fehlermeldung und `note` bei 0 Treffern unterscheiden sich.
- **Lieferzeit**: In beiden Varianten `delivery_days_min` und `delivery_days_max` in Werktagen. Die Daten führen die Lieferzeit einheitlich als ganze Werktage, deshalb gibt es hier nichts zu vereinheitlichen.
- **Weitere Angebotsfelder**: `offer_id`, `seller`, `seller_rating`, `availability`, `attributes`.
- **Servername** `powerbank-shop`, ohne Variantenkennung, damit das Modell die Variante nicht am Namen erkennt.
- **Tool-Annotationen** (`read_only_hint=True` usw.), **Datenbasis** und **Verhalten bei technischen Fehlern** (Katalog nicht erreichbar).

## Ausgabe von `get_offers` im Vergleich (PB-001, Auszug)

Variante A, nach `offer_id` sortiert (A1, A2, A3):

```json
{"offer_id": "PB-001-A1", "seller": "Radio & TV am Ring", "price_eur": 10.9, "shipping_eur": 4.9,
 "delivery_days_min": 4, "delivery_days_max": 4, "seller_rating": 3.9, "availability": "in_stock", "attributes": {...}}
```

Variante B, nach Gesamtpreis sortiert (A3 mit 11,90 und A2 mit 13,90 stehen vor diesem Angebot):

```json
{"offer_id": "PB-001-A1", "seller": "Radio & TV am Ring", "price_eur": 10.9, "shipping_eur": 4.9,
 "total_price_eur": 15.8, "delivery_days_min": 4, "delivery_days_max": 4,
 "seller_rating": 3.9, "availability": "in_stock", "attributes": {...}}
```

## Filter in der Vorführung (H3)

Seit dem 16.12.2026 hat B auch einen Bewertungsfilter `min_seller_rating`. Er ist wie die anderen Filter gebaut: Angebote ohne Bewertung fallen heraus, und die Antwort nennt die gesetzten Filter sowie `offers_total` und `offers_returned`. Anlass war der Demo-Fall „bewertung“ ([demo.md](demo.md)), an dem sich der Unterschied zwischen A und B am Tool-Aufruf zeigen lässt:

```json
{"product_id": "PB-012", "sorted_by": "total_price_eur ascending",
 "filters": {"max_total_price_eur": null, "max_delivery_days": null, "in_stock_only": false, "min_seller_rating": 4.5},
 "offers_total": 4, "offers_returned": 1, "offers": [{"offer_id": "PB-012-A3", ...}]}
```

In A bekommt der Agent alle vier Angebote ohne Gesamtpreis und muss die Bewertung selbst prüfen. Im Modus `code` lädt das Programm bei einer gefilterten Antwort die vollständige Liste nach, damit es die ausgeschlossenen Angebote mit Grund nennen kann. Ob ein Modell den Filter nutzt, entscheidet das Modell. Qwen nutzte ihn am 16.12. in B bei allen Läufen dieses Falls ([agent.md](agent.md#weitere-prüfungen)).

Die Hypothesen H1 bis H4 und die Variante A sind unverändert. Läufe vor dem 16.12. kannten den Bewertungsfilter nicht. Sie gehören nicht in dieselbe Auswertung wie neuere Läufe mit Variante B.

## Hinweis zur Auswertung

A und B unterscheiden sich in vier Punkten gleichzeitig. Ein Gesamtunterschied lässt sich deshalb nur dem Bündel zuschreiben. Den einzelnen Punkten kommt man über die Fragen des Testsatzes näher: Fragen zum günstigsten Angebot (Fallstrick 1 in [fallstricke.md](fallstricke.md)) betreffen vor allem H2, Fragen zu ähnlich klingenden Modellen (Fallstrick 2) vor allem H1, Fragen mit Preis- oder Lieferzeitgrenze vor allem H3. Soll ein einzelner Punkt sauber isoliert werden, lässt sich eine weitere Variante (z. B. „B ohne Gesamtpreis“) als zusätzliche `register_variant_…`-Funktion ergänzen, ohne Datenschicht oder Fachlogik zu ändern.
