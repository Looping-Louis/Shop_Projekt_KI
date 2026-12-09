# Shopping Agent

Der Shop für das DHBW-Projekt zeigt den gemeinsamen Produktkatalog und vergleicht Händlerangebote anhand ihrer Gesamtpreise inklusive Versand.

## Lokal starten

Im Projektverzeichnis mit Python ab Version 3.10 ausführen.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m flask --app app run
```

Der Katalog ist unter [http://127.0.0.1:5000/](http://127.0.0.1:5000/) erreichbar. Der laufende Shop benötigt keine externen Dienste oder API-Schlüssel.

## Katalog befüllen

Die Datei [data/catalog.json](data/catalog.json) enthält die Liste `products`. Pro Produkt einen Eintrag in dieser Liste ergänzen. Die Händlerangebote gehören jeweils in die Liste `offers` des zugehörigen Produkts. Nach dem Speichern genügt es, die Seite neu zu laden.

- Produkt- und Angebots-IDs sind jeweils im gesamten Katalog eindeutig und stabil. Sie beginnen mit einem Buchstaben oder einer Ziffer und dürfen ASCII-Buchstaben, Ziffern, Bindestriche und Unterstriche enthalten. Die Beispiel-ID `produkt-01` ergibt die URL `/produkte/produkt-01`.
- Gemeinsame Eigenschaften stehen in `attributes` am Produkt, angebotsspezifische Eigenschaften in `attributes` am Angebot. Werte können Texte, Zahlen, Wahrheitswerte oder `null` sein. In der Übersicht erscheinen die ersten drei Produktmerkmale in Dateireihenfolge.
- `price_cents` und `shipping_cents` sind ganze Eurocentbeträge. Der Wert `0` in `shipping_cents` steht für kostenlosen Versand. Bei fehlenden Werten das Feld weglassen oder `null` eintragen. Ein Gesamtpreis ist nur berechenbar, wenn beide Beträge vorhanden sind.
- `delivery_workdays` gibt die Lieferzeit in ganzen Werktagen an. `seller_rating` ist eine Zahl von 0 bis 5.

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
          "seller_rating": 4.7,
          "attributes": {"Angebotsmerkmal": "Wert A"}
        },
        {
          "id": "angebot-02",
          "seller": "Händler B",
          "price_cents": 5490,
          "shipping_cents": 0,
          "delivery_workdays": 1,
          "seller_rating": 4.5,
          "attributes": {"Angebotsmerkmal": "Wert B"}
        }
      ]
    }
  ]
}
```

Der Katalogzugriff unterstützt weiterhin das bisherige Format mit einer separaten `offers`-Liste. Dort verweist `product_id` auf das Produkt. Die entsprechenden Felder heißen `merchant`, `item_price_cents`, `delivery_days`, `merchant_rating` und `features`. `delivery_days` ist ein Intervall in Werktagen, etwa `[2, 4]`.

## Gemeinsamer Katalogzugriff

`catalog.py` ist von Flask unabhängig. Der spätere MCP-Server kann `load_catalog()` aus diesem Modul importieren. Standardmäßig liest die Funktion dieselbe JSON-Datei wie der Shop. `catalog.products` enthält die Produkte nach ID. `catalog.offers_for(product_id)` liefert die Angebote nach Gesamtpreis aufsteigend. Angebote mit unbekanntem Gesamtpreis folgen am Ende. `offer.total_cents` und `catalog.cheapest_total_cents(product_id)` geben den jeweiligen Centbetrag oder `None` zurück.

## Tests

```sh
.venv/bin/python -m unittest discover -s tests -v
```

Die Tests verwenden temporäre Katalogdateien.
