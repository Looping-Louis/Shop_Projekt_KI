# MCP-Schnittstelle: Variante A und B

Ein Server, zwei Varianten. Gewählt wird mit `--variant A|B` oder `MCP_VARIANT=A|B`. Beide Varianten nutzen dieselbe Datenschicht ([catalog.py](../catalog.py)) und dieselbe Fachlogik ([mcp_tools.py](../mcp_tools.py)). Die Unterschiede stehen nur in `register_variant_a` und `register_variant_b` in [mcp_server.py](../mcp_server.py).

## Was sich unterscheidet

| # | Aspekt | Variante A „minimal“ | Variante B „reichhaltig“ | Hypothese |
|---|---|---|---|---|
| 1 | Tool- und Parameterbeschreibungen | Ein Satz pro Tool („Sucht Produkte.“), Parameter ohne Beschreibung | Ausführlich: Zweck, Einheiten, Wertebereiche, Hinweis „Versandkosten sind für den Preisvergleich relevant“, Warnung vor ähnlich klingenden Modellen, Bedeutung von `out_of_stock` | **H1**: Mit präzisen Beschreibungen ruft der Agent die Tools seltener falsch auf und berücksichtigt häufiger die richtigen Kriterien (Versand, Verfügbarkeit). |
| 2 | Gesamtpreis | Nur `price_eur` und `shipping_eur`. Angebote nach `offer_id` sortiert | Zusätzlich `total_price_eur` (= Preis + Versand). Angebote nach Gesamtpreis aufsteigend sortiert | **H2**: Mit vorberechnetem Gesamtpreis tappt der Agent seltener in die Falle „niedriger Artikelpreis, hohe Versandkosten“ (Fallstrick 1). In A muss er selbst addieren und vergisst das manchmal oder verrechnet sich. |
| 3 | Lieferzeit | Freitext wie vom Händler: `delivery_time` = `"48h"`, `"2-3 Tage"`, `"4 Werktage"` | Einheitlich in Werktagen: `delivery_days_min`, `delivery_days_max` | **H3**: Fragen wie „in höchstens 2 Tagen“ werden in B häufiger richtig beantwortet (Fallstrick 3). |
| 4 | Filter | `get_offers(product_id)` ohne Filter | `get_offers(product_id, max_total_price_eur?, max_delivery_days?, in_stock_only?)`. Wertebereiche stehen im Schema (z. B. `max_results` 1–50) | **H4**: Filter sparen Aufrufe und Tokens. Ein falsch gesetzter Filter kann aber passende Angebote verstecken. Deshalb meldet B `offers_total` und `offers_returned`. |
| 5 | Fehlermeldungen und Hinweise | Knapp: „Produkt nicht gefunden.“, „Ungültiger Parameter: max_results.“ | Mit Ursache und nächstem Schritt („Unbekannte product_id 'PB-999' … Nutze search_products …“). Ein `note` bei leerem Ergebnis, ohne Angebote oder bei komplett ausverkauftem Produkt | **H5**: In B findet der Agent nach einem Fehler häufiger allein wieder zurück (z. B. nach einer geratenen ID), und er erfindet seltener Angebote für PB-013 (Fallstrick 4). |

## Was bewusst gleich ist

Folgendes ist in beiden Varianten identisch. Ein Unterschied im Agentenerfolg kann also nicht davon kommen:

- **Tools**: dieselben drei Tools mit denselben Namen (`search_products`, `get_product_details`, `get_offers`). Die Projektbeschreibung sieht für A „wenige/grobe Tools“ vor. Wir legen das als „dieselben wenigen Tools, aber grob“ aus (ohne Filter, Rohwerte). Eine unterschiedliche Tool-Anzahl wäre ein zusätzlicher Unterschied, der die Auswertung verwässert.
- **Suche und Produktdetails**: gleiche Ausgabe, gleiche Trefferlogik. Nur Beschreibung, Fehlermeldung und `note` bei 0 Treffern unterscheiden sich.
- **Weitere Angebotsfelder**: `offer_id`, `seller`, `seller_rating`, `availability`, `attributes` sind in beiden Varianten enthalten. Auch A zeigt also, dass ein Angebot ausverkauft ist. B erklärt es zusätzlich und bietet einen Filter.
- **Servername** `powerbank-shop`, ohne Variantenkennung, damit das Modell die Variante nicht am Namen erkennt.
- **Tool-Annotationen** (`read_only_hint=True` usw.), **Datenbasis** und **Verhalten bei technischen Fehlern** (Katalog nicht erreichbar).

## Ausgabe von `get_offers` im Vergleich (PB-005, Auszug)

Variante A:

```json
{"offer_id": "PB-005-A4", "seller": "Akkuwabe", "price_eur": 24.9, "shipping_eur": 12.9,
 "delivery_time": "5-7 Tage", "seller_rating": 3.9, "availability": "in_stock", "attributes": {...}}
```

Variante B:

```json
{"offer_id": "PB-005-A4", "seller": "Akkuwabe", "price_eur": 24.9, "shipping_eur": 12.9,
 "total_price_eur": 37.8, "delivery_days_min": 5, "delivery_days_max": 7,
 "seller_rating": 3.9, "availability": "in_stock", "attributes": {...}}
```

## Hinweis zur Auswertung

A und B unterscheiden sich in fünf Punkten gleichzeitig. Ein Gesamtunterschied lässt sich deshalb nur dem Bündel zuschreiben. Den einzelnen Punkten kommt man über die Fallstricke näher: Fallstrick 1 betrifft vor allem H2, Fallstrick 3 vor allem H3, Fallstrick 4 und 5 vor allem H1 und H5 (siehe [fallstricke.md](fallstricke.md)). Soll ein einzelner Punkt sauber isoliert werden, lässt sich eine weitere Variante (z. B. „B ohne Gesamtpreis“) als zusätzliche `register_variant_…`-Funktion ergänzen, ohne Datenschicht oder Fachlogik zu ändern.
