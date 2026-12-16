# Projektstand gegen die Anforderungen

Stand: 15.12.2026, Code von `main` (fa923b3) mit den Änderungen der Gesamtprüfung. Grundlage sind die Projektbeschreibung (Thema 1, Abschnitte 1.4 bis 2.5) und die Aufgabenverteilung für sechs Personen.

**erfüllt** = im Repo vorhanden und geprüft, **teilweise** = vorhanden, aber mit Lücke, **offen** = fehlt im Repo.

## Ablauf Katalog → Shop → MCP → Agent

| Übergang | Stand | Beleg |
|---|---|---|
| Katalog → Shop und MCP-Server | erfüllt. Auf Render lesen beide über dieselbe Datenschicht aus MongoDB Atlas. Lokale Demos können `CATALOG_SOURCE=json` setzen | [catalog.py](../catalog.py), [tests/test_shop.py](../tests/test_shop.py), [tests/test_mcp_server.py](../tests/test_mcp_server.py) |
| Shop und MCP zeigen dieselben Werte | erfüllt | [scripts/demo_check.py](../scripts/demo_check.py) vergleicht die Angebote des Demo-Produkts, [agent.md](agent.md#weitere-prüfungen) vier Empfehlungen mit der Shop-Seite |
| MCP → Agent | erfüllt. Der Agent importiert keine Shop-Module, ein Test sichert das ab | [tests/test_agent.py](../tests/test_agent.py), [agent.md](agent.md) |
| MongoDB Atlas | teilweise. Lesen funktioniert. Der am 13.12. gemessene Atlas-Stand ergibt seit dem 14.12. rechnerisch denselben Katalog wie die lokale Datei, der Lesevergleich steht noch aus. Der Agent lief nie gegen Atlas | [agent.md](agent.md#weitere-prüfungen) |

## Je Rolle

### Person 1: Produktdaten

| Anforderung | Stand | Beleg |
|---|---|---|
| Eine Kategorie, mindestens 10 Produkte mit je 2 bis 4 Angeboten | erfüllt: Powerbanks, 12 Produkte, 36 Angebote (10 × 3, 1 × 2, 1 × 4) | [Demokatalog](../tests/fixtures/demo_catalog.json) |
| Preis, Versand, Lieferzeit, Händlerbewertung, Merkmale | erfüllt, bei allen Angeboten vorhanden | [Demokatalog](../tests/fixtures/demo_catalog.json), [README.md](../README.md) |
| Gemeinsame Datenstruktur | erfüllt, ein verschachteltes Format für Datei und MongoDB | [README.md](../README.md) |
| Fallstricke | teilweise: niedriger Artikelpreis mit hohem Versand (9 Produkte) und ähnlich klingende Modelle. „Uneinheitliche Angaben“ nennt die Projektbeschreibung als Beispiel, sie wurden am 12.12. bewusst entfernt. Das muss im Bericht begründet werden | [fallstricke.md](fallstricke.md) |

### Person 2: Website

| Anforderung | Stand | Beleg |
|---|---|---|
| Übersicht mit Namen und Preisen, Detailseite mit Merkmalen, alle Angebote mit Versand und Lieferzeit | erfüllt | [app.py](../app.py), [templates/](../templates/), [tests/test_shop.py](../tests/test_shop.py) |
| Produktbilder | offen. Die Aufgabenverteilung nennt Bilder, die Projektbeschreibung nicht (§ 2.2: Produktliste und Produktseite mit allen Angeboten) | – |
| Dieselben Daten wie der MCP-Server | erfüllt | siehe Ablauf oben |

### Person 3: MCP-Server

| Anforderung | Stand | Beleg |
|---|---|---|
| Python, drei bis vier lesende Tools, sorgfältige Beschreibungen | erfüllt: `search_products`, `get_product_details`, `get_offers`, alle mit `read_only_hint` | [mcp_server.py](../mcp_server.py), [mcp_varianten.md](mcp_varianten.md) |
| Zwei Varianten der Schnittstelle (§ 2.4) | erfüllt: A minimal, B mit Gesamtpreis, Filtern und Hinweisen. Hypothesen H1 bis H4 vorab notiert | [mcp_varianten.md](mcp_varianten.md) |
| Testen, ob die Daten stimmen | erfüllt, 35 Tests über den echten MCP-Client | [tests/test_mcp_server.py](../tests/test_mcp_server.py) |

### Person 4: Agent

| Anforderung | Stand | Beleg |
|---|---|---|
| Sprachmodell per Konfiguration austauschbar, lokal und kommerziell | erfüllt: Qwen und Llama lokal, `gpt-4o-mini` über dieselbe Schnittstelle | [agent.md](agent.md#konfiguration) |
| Auftrag in natürlicher Sprache, harte Vorgaben getrennt von gewichteten Vorlieben | erfüllt | [agent.md](agent.md#bewertungsregeln) |
| Nur MCP, nie die Datenbank | erfüllt, per Test abgesichert | [tests/test_agent.py](../tests/test_agent.py) |
| Empfehlung mit Begründung oder „kein passendes Angebot“ | erfüllt, Zahlen der Begründung werden mit den Daten abgeglichen | [agent.md](agent.md#entscheidungen) |
| „Wer prüft die Vorgaben?“ (§ 2.4) | erfüllt als Werkzeug: `--mode code`, `model+code`, `model`. Messung bisher nur mit 5 Entwicklungsaufträgen | [agent.md](agent.md#ergebnisse) |

### Person 5: Testsatz und Versuche

| Anforderung | Stand | Beleg |
|---|---|---|
| Mindestens 20 Aufträge mit vorab berechnetem Soll: eindeutige Fälle, Zielkonflikte, Fallstricke, unerfüllbare Aufträge | **offen**. Im Repo stehen nur 5 Aufträge, mit denen die Prompts entwickelt wurden. Sie zählen nicht als unabhängiger Testsatz | [demo/auftraege.json](../demo/auftraege.json) |
| Jeder Auftrag mehrfach | Werkzeug bereit: `--orders`, `--repeat`, Soll und Ergebnis im Protokoll | [agent.md](agent.md#testreihen-für-person-5) |
| Mindestens zwei Modelle, idealerweise kommerziell und lokal | teilweise: Qwen und Llama mit 5 Aufträgen, `gpt-4o-mini` als Stichprobe (5 Läufe, nur B und `code`) | [agent.md](agent.md#ergebnisse) |
| Mindestens zwei MCP-Varianten | teilweise: A und B mit 5 Aufträgen. Für einen belastbaren Vergleich fehlen Testsatz und Wiederholungen | [agent.md](agent.md#ergebnisse) |
| Mindestens eine weitere Forschungsfrage | **offen**, noch nicht gewählt. Ohne Codeänderung machbar: Formulierung (Deutsch/Englisch, präzise/umgangssprachlich) über die Auftragsdatei oder Manipulation über eine Katalogkopie mit versteckter Anweisung im Angebotstext (`CATALOG_PATH`) | – |

### Person 6: Auswertung, Business-Bezug, Bericht

| Anforderung | Stand | Beleg |
|---|---|---|
| Ergebnisse in Tabellen oder Diagrammen | Werkzeug bereit: Tabellen je Modell, Variante, Modus und je Auftrag | [scripts/auswertung.py](../scripts/auswertung.py) |
| Fehleranalyse | teilweise: Fehlerstellen der Entwicklungsläufe dokumentiert | [agent.md](agent.md#wo-fehler-entstanden) |
| Modell- und Variantenvergleich, KMU-Bezug, Empfehlungen für Shop-Betreiber, Grenzen | **offen** (Grenzen des Agenten stehen in [agent.md](agent.md#grenzen)) | – |
| Untersuchungsbericht, Reflexion | **offen** | – |

### Alle

| Anforderung | Stand | Beleg |
|---|---|---|
| Prototyp mit kurzer Anleitung | erfüllt | [README.md](../README.md), [demo.md](demo.md) |
| Lernweg im Repo | teilweise: Einträge für MCP-Server und Agent, keine für Daten, Website, Testsatz und Auswertung | [lernweg.md](lernweg.md) |
| Versionen festgehalten, keine API-Schlüssel im Repo | erfüllt: exakt gepinnte Pakete, `.env` in `.gitignore`, Suche nach Schlüsseln ohne Fund (15.12.2026) | [requirements.txt](../requirements.txt), [.gitignore](../.gitignore) |
| Abschlusspräsentation mit Live-Demo | Demo vorbereitet und am 15.12.2026 geprüft, Präsentation offen | [demo.md](demo.md) |

## Widersprüche und Abweichungen

| Thema | Was gilt wo | Vorschlag |
|---|---|---|
| Zahl der zusätzlichen Forschungsfragen | Projektbeschreibung § 2.4 und Aufgabenverteilung: mindestens eine. Themenvorstellung: mindestens zwei | beim Betreuer nachfragen oder vorsorglich zwei wählen |
| Fallstrick „uneinheitliche Angaben“ | § 2.3 nennt ihn als Beispiel, das Team hat ihn am 12.12. bewusst entfernt | Begründung in den Bericht |
| Produktbilder | Aufgabenverteilung ja, Projektbeschreibung nein | entscheiden, ob Platzhalter reichen |
| Fehlende Verfügbarkeit | Bewertungsregel „Unbekannt heißt nicht erfüllt“. Seit dem 14.12. gilt ein Angebot ohne Verfügbarkeitsangabe aber als lieferbar, wenn die Lieferzeit bekannt ist. Die Website zeigt dann „Lieferbar“, obwohl der Datensatz nichts dazu sagt. Die lokale Datei ist nicht betroffen, nur ältere Stände wie der in Atlas | Regel bestätigen und im Bericht begründen, oder Atlas mit `availability` neu befüllen und die Regel zurücknehmen |
| Fester Aufpreis pro Werktag | Seit dem 15.12. entscheidet und begründet bei solchen Aufträgen in jedem Modus das Programm. Ein vom Modell erfundener Aufpreis führte bei Demo-Auftrag 1 zu einer Rückfrage, das ist behoben | solche Aufträge im Vergleich „Wer prüft?“ getrennt auswerten |
| Ergebnisse vom 12./13.12. | gemessen mit 13 Produkten, heute 12. Das Soll der 5 Aufträge ist gleich geblieben | die eigentliche Messreihe auf dem endgültigen Katalog fahren |

## Was das Team liefern oder entscheiden muss

1. **Testsatz** (Person 5): mindestens 20 Aufträge mit Soll nach den [Bewertungsregeln](agent.md#bewertungsregeln), festgelegt vor den Läufen.
2. **Forschungsfragen** (alle): weitere Frage wählen, Zahl klären.
3. **Versuche** (Person 5): Testsatz mehrfach mit mindestens zwei Modellen und beiden Varianten. Kostenpflichtige Läufe vorher abstimmen. Die fünf Demo-Aufträge kosteten mit `gpt-4o-mini` rund 0,8 US-Cent.
4. **Auswertung, Business-Bezug, Bericht** (Person 6), mit [scripts/auswertung.py](../scripts/auswertung.py) als Ausgangspunkt.
5. **Atlas** (Person 1 bis 3): Lesevergleich mit dem Demokatalog wiederholen und die Verfügbarkeitsregel entscheiden. [Demokatalog](../tests/fixtures/demo_catalog.json)
6. **Lernweg** (Person 1, 2, 5, 6): eigene Einträge in [lernweg.md](lernweg.md).
7. **Präsentation** (alle), Demo nach [demo.md](demo.md).
