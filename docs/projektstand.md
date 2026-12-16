# Projektstand gegen die Anforderungen

Stand: 16.12.2026, Code von `main` (dd6ca23) mit den Änderungen vom 16.12. (neuer Demokatalog, Bewertungsfilter, Demo-Ausgabe, Versuchswerkzeug). Grundlage sind die Projektbeschreibung (Thema 1, Abschnitte 1.4 bis 2.5), die Aufgabenverteilung für sechs Personen und die Antwort von Prof. Nanopoulos auf die Fragen des Teams.

**erfüllt** = im Repo vorhanden und geprüft, **teilweise** = vorhanden, aber mit Lücke, **offen** = fehlt im Repo.

## Ablauf Katalog → Shop → MCP → Agent

| Übergang | Stand | Beleg |
|---|---|---|
| Katalog → Shop und MCP-Server | erfüllt. Beide importieren `catalog.py` und lesen bei jeder Anfrage aus der eingestellten Quelle: auf Render MongoDB Atlas, lokal mit `CATALOG_SOURCE=json` die Demodatei. Einzelheiten unter [Datenwege](#datenwege-und-katalogzugriff) | [catalog.py](../catalog.py), [tests/test_shop.py](../tests/test_shop.py), [tests/test_mcp_server.py](../tests/test_mcp_server.py) |
| Shop und MCP zeigen dieselben Werte | erfüllt. Der Kurzcheck vergleicht seit dem 16.12. alle Produkte und alle Angebote, und zwar Händler, Gesamtpreis, Lieferzeit, Bewertung und Verfügbarkeit. Eine absichtlich veränderte Katalogkopie hat er erkannt | [scripts/demo_check.py](../scripts/demo_check.py), [agent.md](agent.md#weitere-prüfungen) |
| MCP → Agent | erfüllt. Der Agent importiert keine Shop-Module, ein Test sichert das ab | [tests/test_agent.py](../tests/test_agent.py), [agent.md](agent.md) |
| MongoDB Atlas | erfüllt. Am 16.12. hat das Team das Atlas-Dokument durch die neue Demodatei ersetzt (`_id` beibehalten). Danach lesend geprüft: Render-Shop und Render-MCP zeigen dieselben 12 Produkte mit 42 Angeboten, und der Render-MCP liefert Feld für Feld dieselben Angebote und Produktdetails wie die lokale Datei. Den Bewertungsfilter hat der Render-MCP erst nach dem Push des Codes | [README.md](../README.md#demokatalog-nach-atlas-übernehmen) |

## Datenwege und Katalogzugriff

Anlass war die Formulierung „Gemeinsamer Katalogzugriff für Website und MCP-Server“ im Kopf von `catalog.py`. Sie stammt aus der Gesamtprüfung vom 15.12. (Commit e6eaa5f), und das Team hat sie zu Recht hinterfragt. Am 16.12. wurde im Code nachverfolgt, wer seine Daten woher bekommt.

| Komponente | Bekommt die Daten über | Lokal (Demo, Tests, Versuche) | Auf Render |
|---|---|---|---|
| Website ([app.py](../app.py)) | `load_catalog()` bei jedem Seitenaufruf | Datei, wenn `CATALOG_SOURCE=json` | Atlas |
| MCP-Server ([mcp_server.py](../mcp_server.py)) | `load_catalog()` bei jedem Tool-Aufruf | Datei, gestartet vom Agenten über stdio mit dessen `CATALOG_*`-Variablen | Atlas, eigener Dienst mit eigener `MONGODB_URI` (nur Variante B) |
| Agent ([agent.py](../agent.py)) | nur die MCP-Tools | lokaler MCP-Server über stdio | Render-MCP über `--mcp-url` |

**Warum ein gemeinsames Modul, und wer nutzt es?** `catalog.py` wird von Website und MCP-Server genutzt, die als getrennte Prozesse laufen, lokal wie auf Render. Gemeinsam sind der Code, also Einlesen, Prüfen, Gesamtpreis und Verfügbarkeitsregel, und die eingestellte Quelle. Eine gemeinsame Verbindung, einen gemeinsamen Prozess oder einen Zwischenspeicher gibt es nicht. So verlangt es § 2.3: „speist damit Website und MCP-Server aus einer Datenquelle, erkennt Widersprüche zwischen beiden“. Würde jede Seite die Rohdaten selbst auslegen, könnten Shop und Schnittstelle bei derselben Quelle verschiedene Preise zeigen. Der Agent nutzt das Modul nicht.

**Was heißt „lokal“?** Gemeint sind zwei Dinge, die nicht voneinander abhängen.

- *Der JSON-Katalog* ist eine Datei mit demselben Aufbau wie das Atlas-Dokument.
  - **Wozu:** für Tests ohne Zugangsdaten und Netz, für die Vorführung ohne Internet und für Versuchsreihen mit eingefrorenem Datenstand. Dass das nötig ist, zeigt Atlas selbst: Der Stand dort wich am 13.12. und am 16.12. von der Datei ab.
  - **Ohne ihn:** Jeder Testlauf bräuchte Zugangsdaten zu Atlas. Versuchsergebnisse hingen dann von einer Datenbank ab, die jede Person im Team ändern kann.
- *Der lokal gestartete MCP-Server* ist derselbe Server wie auf Render. Der Agent startet ihn als Unterprozess und spricht über stdio mit ihm. Das ist ebenfalls MCP, nur ohne Netz.
  - **Wozu:** Auf Render läuft nur Variante B, der Vergleich von A und B braucht also den lokalen Server. Außerdem entfällt der Kaltstart von Render (bis zu einer Minute), und die Vorführung läuft ohne Internet.
  - **Ohne ihn:** Der A/B-Vergleich bräuchte einen zweiten Render-Dienst. Die Vorführung hinge dann von Netz und Kaltstart ab.
- Beides lässt sich kombinieren: Der lokale MCP-Server kann mit `CATALOG_SOURCE=mongodb` auch Atlas lesen.

**Bezieht der Agent seine Daten in jeder Konfiguration nur über MCP?** Ja.
- Mit stdio und mit `--mcp-url` ruft er nur `search_products`, `get_product_details` und `get_offers` auf. Er importiert kein Shop-Modul ([Test](../tests/test_agent.py)), und seine Prompts enthalten keine Katalogdaten.
- Die Variablen `CATALOG_*` und `MONGODB_*` reicht er nur an den Server weiter, den er startet. Ins Protokoll schreibt er seit dem 16.12. Quelle und Dateipfad, nie die `MONGODB_URI`.
- Den Shop-Link baut er nur als Adresse für das Publikum zusammen, er liest die Seite nicht.
- Nur der Kurzcheck liest Shop und MCP-Server direkt, um sie zu vergleichen. Er ist ein Prüfwerkzeug, kein Teil des Agenten.

**Nutzen Shop und MCP beim gewählten Start denselben Katalogstand?**
- *Lokal* ja, wenn beide Terminals `CATALOG_SOURCE=json` gesetzt haben. Ohne `CATALOG_PATH` lesen beide dieselbe Datei, und zwar bei jeder Anfrage neu. Eine Änderung an der Datei wirkt also sofort auf beide. Fehlt die Variable in einem Terminal, liest diese Seite Atlas oder meldet einen Fehler. Das deckt der Kurzcheck auf.
- *Auf Render* ja, wenn bei beiden Diensten dieselbe `MONGODB_URI` hinterlegt ist. Sie wird in Render von Hand eingetragen (`sync: false`). Die Prüfung nach dem Upload am 16.12. ergab Gleichstand für 12 Produkte und 42 Angebote, auch mit der lokalen Datei.
- Läuft der lokale Agent gegen den Render-MCP, verlinkt er auf den Render-Shop und bleibt damit beim selben Stand.

**Wie würde der Dozent das bewerten?**

| Vorgabe | Bewertung | Beleg |
|---|---|---|
| § 2.2: Der Agent nutzt nur die Schnittstelle, nie die Datenbank | erfüllt | Aufbau oben, Trennungstest |
| § 2.3: Website und MCP-Server aus einer Datenquelle, Widersprüche erkennen | erfüllt | `catalog.py`, Kurzcheck über alle Angebote, Render-Prüfung vom 16.12. |
| § 1.4: keine echten Unternehmensdaten | erfüllt seit dem 16.12. Bis dahin standen in Atlas drei echte Namen von Unternehmen bzw. Vereinen als Händler, einer davon mit Bewertung 1,8. Diese Daten wären mit jedem Lauf auch an kommerzielle Modelle gegangen | Atlas durch die Demodatei mit erfundenen Händlern ersetzt, Render danach geprüft |
| § 1.7: durchdachter Testaufbau, belegte Ergebnisse | teilweise. Läufe vor dem 16.12. halten die Datenquelle nicht fest. Laut Doku liefen sie mit der Datei, belegen lässt sich das nur dadurch | seit dem 16.12. `settings.data` im Protokoll, Spalte „Daten“ in der Auswertung |

**Selbstkritik.** Die Formulierung vom 15.12. legte einen gemeinsamen Zugriff im Sinne einer Verbindung oder eines Dienstes nahe. Der Docstring von `catalog_source()` sagte „immer aus derselben Quelle“, das stimmt aber nur bei gleicher Umgebung. Beides ist jetzt präzisiert, ebenso die README-Überschrift. Der Kurzcheck verglich nur ein Produkt und nur Preise, und das Protokoll hielt die Datenquelle nicht fest. Beides ist behoben. In der Sache war die Änderung vom 15.12. richtig: Ein gemeinsames Modul sichert die einheitliche Auslegung, und Render liest Atlas mit dem aktuellen Format fehlerfrei.

## Je Rolle

### Person 1: Produktdaten

| Anforderung | Stand | Beleg |
|---|---|---|
| Eine Kategorie, mindestens 10 Produkte mit je 2 bis 4 Angeboten | erfüllt: Powerbanks, 12 Produkte, 42 Angebote (6 × 3, 6 × 4) | [Demokatalog](../tests/fixtures/demo_catalog.json) |
| Preis, Versand, Lieferzeit, Händlerbewertung, Merkmale | erfüllt, bei allen Angeboten vorhanden, Verfügbarkeit ebenfalls | [Demokatalog](../tests/fixtures/demo_catalog.json), [README.md](../README.md) |
| Synthetische Daten (§ 1.4) | erfüllt, alle Händler erfunden, lokal und seit dem 16.12. auch in Atlas | [README.md](../README.md#demokatalog-nach-atlas-übernehmen) |
| Gemeinsame Datenstruktur | erfüllt, ein verschachteltes Format für Datei und MongoDB | [README.md](../README.md) |
| Fallstricke | teilweise. Vorhanden sind: Versandfalle bei 7 Produkten, günstigstes Angebot schlecht bewertet bei 5, zwei ausverkaufte Angebote, die sonst gewinnen würden, und ähnlich klingende Modelle. „Uneinheitliche Angaben“ nennt die Projektbeschreibung als Beispiel. Sie wurden am 12.12. bewusst entfernt, das muss im Bericht begründet werden | [fallstricke.md](fallstricke.md) |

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
| Zwei Varianten der Schnittstelle (§ 2.4) | erfüllt: A minimal, B mit Gesamtpreis, Filtern (seit dem 16.12. auch nach Händlerbewertung) und Hinweisen. Hypothesen H1 bis H4 vorab notiert | [mcp_varianten.md](mcp_varianten.md) |
| Testen, ob die Daten stimmen | erfüllt, 37 Tests über den echten MCP-Client | [tests/test_mcp_server.py](../tests/test_mcp_server.py) |

### Person 4: Agent

| Anforderung | Stand | Beleg |
|---|---|---|
| Sprachmodell per Konfiguration austauschbar, lokal und kommerziell | erfüllt: Qwen und Llama lokal, `gpt-4o-mini` über dieselbe Schnittstelle | [agent.md](agent.md#konfiguration) |
| Auftrag in natürlicher Sprache, harte Vorgaben getrennt von gewichteten Vorlieben | erfüllt | [agent.md](agent.md#bewertungsregeln) |
| Nur MCP, nie die Datenbank | erfüllt, per Test abgesichert | [tests/test_agent.py](../tests/test_agent.py) |
| Empfehlung mit Begründung oder „kein passendes Angebot“ | erfüllt, Zahlen der Begründung werden mit den Daten abgeglichen | [agent.md](agent.md#entscheidungen) |
| „Wer prüft die Vorgaben?“ (§ 2.4) | erfüllt als Werkzeug: `--mode code`, `model+code`, `model`. Laut Professor mindestens zwei Modi vergleichen, die dritte lohnt sich. Alle drei sind eingebaut und am 16.12. live gelaufen | [agent.md](agent.md#entscheidungen), [versuchsplan.md](versuchsplan.md) |
| Demo zeigt, welche Tools der Agent aufruft und was er empfiehlt | erfüllt: erkannte Vorgaben, jeder MCP-Aufruf mit Aufrufer, Fortschritt mit Sekunden, mit `--show-offers` die gelieferten Angebote, Rangliste und Ausschlussgründe | [demo.md](demo.md) |

### Person 5: Testsatz und Versuche

| Anforderung | Stand | Beleg |
|---|---|---|
| Mindestens 20 Aufträge mit vorab berechnetem Soll: eindeutige Fälle, Zielkonflikte, Fallstricke, unerfüllbare Aufträge | **offen**. Im Repo stehen nur die 6 Demo-Aufträge. Mit ihnen wurden die Prompts entwickelt, als unabhängiger Testsatz zählen sie nicht. Format mit Auftragsart festgelegt | [versuchsplan.md](versuchsplan.md#testsatz-person-5) |
| Jeder Auftrag mehrfach, Temperatur dokumentiert, Treffer je Auftrag | Werkzeug bereit: `--repeat`, `--runs-dir`, Temperatur und Datenquelle im Protokoll, Auswertung je Auftrag mit „Ergebnisse ×n“ | [versuchsplan.md](versuchsplan.md), [scripts/auswertung.py](../scripts/auswertung.py) |
| Modellvergleich: voller Testsatz mit beiden Modellen (Professor) | **offen**, geplant als V1: Qwen und `gpt-4o-mini`, `model+code`, 120 Läufe. Bisher nur die Vorstudie mit 5 Aufträgen | [versuchsplan.md](versuchsplan.md#versuchsreihen) |
| Prüfvarianten: mindestens zwei, ein Modell, voller Testsatz (Professor) | **offen**, geplant als V2 mit Qwen und allen drei Modi, Modellwahl begründet | [versuchsplan.md](versuchsplan.md#versuchsreihen) |
| Mindestens zwei MCP-Varianten | **offen**, geplant als V3 (A gegen B, voller Testsatz) | [versuchsplan.md](versuchsplan.md#versuchsreihen) |
| Mindestens eine weitere Forschungsfrage | **offen**, noch nicht gewählt. Darf auf einer vorab festgelegten Teilmenge mit allen Auftragsarten laufen. Vorschlag in V4 | [versuchsplan.md](versuchsplan.md#versuchsreihen) |

### Person 6: Auswertung, Business-Bezug, Bericht

| Anforderung | Stand | Beleg |
|---|---|---|
| Ergebnisse in Tabellen oder Diagrammen | Werkzeug bereit: Tabellen je Modell, Temperatur, Datenquelle, Variante und Modus, je Auftragsart und je Auftrag | [scripts/auswertung.py](../scripts/auswertung.py) |
| Fehleranalyse | teilweise: Fehlerstellen der Entwicklungsläufe dokumentiert | [agent.md](agent.md#wo-fehler-entstanden) |
| Modell- und Variantenvergleich, KMU-Bezug, Empfehlungen für Shop-Betreiber, Grenzen | **offen** (Grenzen des Agenten stehen in [agent.md](agent.md#grenzen)) | – |
| Untersuchungsbericht, Reflexion | **offen** | – |

### Alle

| Anforderung | Stand | Beleg |
|---|---|---|
| Prototyp mit kurzer Anleitung | erfüllt | [README.md](../README.md), [demo.md](demo.md) |
| Lernweg im Repo | teilweise: Einträge für MCP-Server und Agent, keine für Daten, Website, Testsatz und Auswertung | [lernweg.md](lernweg.md) |
| Versionen festgehalten, keine API-Schlüssel im Repo | erfüllt: exakt gepinnte Pakete, `.env` in `.gitignore`, Suche nach Schlüsseln ohne Fund (16.12.2026) | [requirements.txt](../requirements.txt), [.gitignore](../.gitignore) |
| Abschlusspräsentation mit Live-Demo | Demo vorbereitet und am 16.12.2026 mit dem neuen Katalog geprüft, Präsentation offen | [demo.md](demo.md) |

## Widersprüche und Abweichungen

| Thema | Was gilt wo | Vorschlag |
|---|---|---|
| Zahl der zusätzlichen Forschungsfragen | Projektbeschreibung § 2.4 und Aufgabenverteilung: mindestens eine. Themenvorstellung: mindestens zwei | beim Betreuer nachfragen oder vorsorglich zwei wählen |
| Fallstrick „uneinheitliche Angaben“ | § 2.3 nennt ihn als Beispiel, das Team hat ihn am 12.12. bewusst entfernt | Begründung in den Bericht |
| Produktbilder | Aufgabenverteilung ja, Projektbeschreibung nein | entscheiden, ob Platzhalter reichen |
| Fehlende Verfügbarkeit | Bewertungsregel „Unbekannt heißt nicht erfüllt“. Seit dem 14.12. gilt ein Angebot ohne Verfügbarkeitsangabe aber als lieferbar, wenn die Lieferzeit bekannt ist. Seit dem Upload am 16.12. hat jedes Angebot auch in Atlas `availability`, die Regel greift nur noch bei künftigen Lücken | Regel im Bericht begründen oder zurücknehmen |
| Fester Aufpreis pro Werktag | Seit dem 15.12. entscheidet und begründet bei solchen Aufträgen in jedem Modus das Programm | solche Aufträge im Vergleich „Wer prüft?“ getrennt auswerten |
| Ergebnisse vom 12. bis 15.12. | gemessen mit dem alten Katalog (13, dann 12 Produkte, alte Händlernamen und Preise). Seit dem 16.12. sind Händler und Werte neu. Die Soll-Angebote der fünf alten Demo-Aufträge sind dieselben geblieben, nur bei „versandkosten“ sinkt der Preis von 32,90 € auf 31,90 € | Vorstudie im Bericht als solche kennzeichnen, die eigentlichen Reihen auf dem neuen Katalog fahren |

## Was das Team liefern oder entscheiden muss

1. **Code pushen** (Person 1 bis 3): Atlas ist seit dem 16.12. aktuell und geprüft. Erst mit dem Push hat der Render-MCP den Bewertungsfilter. Danach den Kurzcheck gegen Render wiederholen ([README](../README.md#demokatalog-nach-atlas-übernehmen)). Wer Atlas künftig ändert, ändert auch die Demodatei, sonst weichen Versuche und Render voneinander ab.
2. **Testsatz** (Person 5): mindestens 20 Aufträge auf dem neuen Katalog, Format und Regeln in [versuchsplan.md](versuchsplan.md#testsatz-person-5), committet vor dem ersten Lauf.
3. **Forschungsfragen** (alle): weitere Frage wählen, Zahl klären, Teilmenge festlegen.
4. **Versuche** (Person 5): Reihen V1 bis V3 nach [versuchsplan.md](versuchsplan.md). Kostenpflichtige Läufe mit `gpt-4o-mini` erst nach Freigabe.
5. **Auswertung, Business-Bezug, Bericht** (Person 6), mit [scripts/auswertung.py](../scripts/auswertung.py) als Ausgangspunkt.
6. **Lernweg** (Person 1, 2, 5, 6): eigene Einträge in [lernweg.md](lernweg.md).
7. **Präsentation** (alle), Demo nach [demo.md](demo.md).
