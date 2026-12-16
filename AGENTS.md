# Katalogdaten

- Der veröffentlichte Flask-Shop und der MCP-Server auf Render beziehen ihre Produkt- und Angebotsdaten aus MongoDB Atlas. `CATALOG_SOURCE` hat den Standardwert `mongodb`.
- `tests/fixtures/demo_catalog.json` enthält synthetische Daten für Tests und lokale Demos. Lokale Läufe wählen diesen Katalog ausdrücklich über `CATALOG_SOURCE=json`.
- Prüfe Aussagen über aktuelle Produkte, Preise, Händler und Verfügbarkeit am laufenden MCP-Server oder direkt in MongoDB Atlas.
