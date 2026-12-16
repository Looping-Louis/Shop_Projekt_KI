# Lernweg: MCP-Server für den Powerbank-Shop

Kurze Einträge zu Entscheidungen, Alternativen und Überraschungen. Stand: 12.12.2026.

## Verwendete Versionen

| Komponente | Version | Hinweis |
|---|---|---|
| Python | 3.13.7 (lokal getestet) | README verlangt ab 3.10 |
| mcp (offizielles Python-SDK) | 2.3.0 | exakt gepinnt in `requirements.txt` |
| Flask | 3.1.3 | vorher `>=3.1,<4`, jetzt exakt gepinnt |
| pymongo | 4.20.3 | vorher `pymongo[srv]`; das Extra gibt es in 4.20 nicht mehr, dnspython ist jetzt direkte Abhängigkeit |
| pydantic | 2.14.4 | transitiv über mcp |

## Ausgangslage im Repo

- Flask-Shop mit `catalog.py` als gemeinsamer Datenschicht. Das Modul war schon dafür gedacht, dass der „spätere MCP-Server“ `load_catalog()` importiert.
- Seit dem letzten Merge las `catalog.py` **nur noch aus MongoDB Atlas**. Ohne `MONGODB_URI` lief nichts, die README beschrieb aber noch die JSON-Datei.
- Der damalige lokale Demokatalog enthielt 12 synthetische Powerbanks mit je 2–4 Angeboten. Ein Feld für die Verfügbarkeit fehlte.
- `tests/test_shop.py` war nach dem Mongo-Umbau falsch eingerückt und lief gar nicht. Ich habe das in einem eigenen Commit repariert, ohne Inhalt zu ändern.

## Entscheidungen

**Sprache und Struktur.** Ich bleibe bei Python, flachen Modulen im Wurzelverzeichnis und `unittest`, weil das Repo diese Konventionen schon nutzt. pytest kann die Tests trotzdem ausführen. Tool-Beschreibungen sind auf Deutsch wie der Rest des Repos und die Daten („Schwarz“, „Werktage“). Feldnamen sind englisch, mit Einheit im Namen (`price_eur`, `weight_g`).

**Eine Datenquelle.** Alternativen: (a) MCP-Server liest nur Mongo. Dann ist ohne Zugangsdaten weder Entwicklung noch ein Test möglich. (b) MCP-Server liest eine eigene JSON-Datei. Dann gibt es zwei Quellen, und Widersprüche sind möglich. Gewählt: `catalog.py` bleibt die eine Datenschicht für Website und Server. `CATALOG_SOURCE=mongodb|json` wählt nur, woher sie liest. Standard ist `mongodb`, damit sich für Render und die bestehenden Tests nichts ändert. Die Quelle wird explizit gesetzt und nicht automatisch erkannt, damit nicht unbemerkt aus der falschen Quelle gelesen wird. Der Server schreibt die gewählte Quelle beim Start ins Log.

**Datenmodell.**
- Die Lieferzeit bleibt wie im Teamstand eine ganze Zahl an Werktagen (`delivery_workdays`). Die Tools geben sie als `delivery_days_min`/`delivery_days_max` aus, weil `catalog.py` intern schon mit einer Spanne arbeitet (das ältere Format `delivery_days: [2, 4]` wird weiter gelesen).
- `availability` ist `in_stock` oder `out_of_stock`, als String statt Boolean, damit es in der Tool-Ausgabe selbsterklärend ist. Das ist die einzige Ergänzung an den Daten. Alle Angebote sind `in_stock`.
- Der **Gesamtpreis wird nicht gespeichert**. `catalog.py` berechnet ihn bei Bedarf, und nur Variante B gibt ihn aus. Stünde er in den Rohdaten, wäre „A ohne Gesamtpreis“ nur noch eine Frage des Ausblendens. Außerdem könnte er von Preis und Versand abweichen.
- Beträge liegen in den Rohdaten als Cent-Ganzzahlen vor (bestehende Konvention, keine Rundungsfehler). Die Tools geben Euro mit zwei Nachkommastellen aus, weil Sprachmodelle damit natürlicher umgehen.
- Die Website zeigt jetzt auch die Verfügbarkeit, und „ab … inkl. Versand“ zählt nur lieferbare Angebote. Sonst würden Website und MCP-Server sich widersprechen.

**Keine zusätzlichen Fallstricke (Entscheidung 12.12.2026).** Zuerst hatte ich per Skript mit festem Seed weitere Fallstricke in die Daten eingebaut: Lieferzeit als uneinheitlicher Freitext („48h“, „2-3 Tage“), ein Angebot mit sehr hohem Versand, ein Produkt ohne Angebote und ausverkaufte Angebote. Das haben wir wieder entfernt. Die Daten bleiben beim Teamstand, und die Lieferzeit wird nicht als Freitext behandelt. Folgen:
- Die Originaldaten enthalten weiterhin zwei Arten von Stolperstellen, nämlich „niedrigster Artikelpreis ≠ günstigster Gesamtpreis“ bei 9 von 12 Produkten und ähnlich klingende Modelle ([fallstricke.md](fallstricke.md)).
- Der Variantenunterschied „Lieferzeit als Freitext vs. einheitlich in Tagen“ entfällt. A und B unterscheiden sich jetzt in vier statt fünf Punkten, die Lieferzeit ist in beiden gleich.
- Server und Website können ausverkaufte Angebote und Produkte ohne Angebote trotzdem verarbeiten. Getestet wird das mit einem kleinen synthetischen Testkatalog, nicht mit den echten Daten.

**Tool-Zuschnitt (3 Tools).** `search_products` → `get_product_details` → `get_offers` entspricht dem natürlichen Ablauf „finden → verstehen → vergleichen“. Jedes Tool beantwortet genau eine Frage.
- `category`-Parameter weggelassen: Es gibt nur eine Kategorie, der Parameter wäre nur Rauschen. Die Kategorie steht in den Produktdetails.
- `compare_offers` weggelassen: Es liefert keine Information, die `get_offers` nicht schon hat. Bei Bedarf ruft der Agent `get_offers` mehrmals auf. Weniger Tools bedeutet auch weniger Unterschiede, die man auswerten muss.
- Die Suche ist bewusst einfach: Jedes Suchwort, das im Text vorkommt, gibt einen Punkt (Oder-Suche mit Ranking). Eine Und-Suche hätte bei natürlichsprachigen Anfragen zu oft 0 Treffer geliefert. Nachteil: Bei kurzen Zahlen wie „10“ kommen viele schwache Treffer mit.

**Variantenunterschiede.** Details und Hypothesen in [mcp_varianten.md](mcp_varianten.md). Kernentscheidung: In beiden Varianten dieselben Tool-Namen und derselbe Zuschnitt, abweichend von „A: wenige/grobe Tools“. Begründung: Sonst käme ein weiterer Unterschied hinzu, und man könnte noch schlechter sagen, woran ein Unterschied liegt. Variante A sortiert Angebote nach `offer_id` und nicht nach Gesamtpreis, weil schon die Sortierung eine vorberechnete Hilfe wäre. Die Varianten sind zwei kleine Registrierungsfunktionen über derselben Fachlogik und kein Code-Duplikat. So sieht man die Unterschiede in [mcp_server.py](../mcp_server.py) direkt nebeneinander.

**Fehlerbehandlung.** Fachliche Fehler (unbekannte ID, ungültiger Wert) werfen in `mcp_tools.py` einen `ShopToolError`. Der Server macht daraus je nach Variante eine knappe oder eine ausführliche `ToolError`-Meldung. Das SDK schickt sie als normales Tool-Ergebnis mit `is_error=True`, ohne Stacktrace. Technische Fehler (Katalog nicht ladbar) ergeben in beiden Varianten dieselbe Meldung, die Details landen im Server-Log auf stderr.

**Transport.** Standard ist stdio: Der Agent startet den Server als Unterprozess, ohne Port, Netzwerk oder Authentifizierung. Zusätzlich gibt es `--transport http` (Streamable HTTP unter `/mcp`) für den Fall, dass der Agent in einem anderen Prozess oder auf einem anderen Rechner läuft. Das kostet nur eine Zeile, weil das SDK beides mitbringt. SSE habe ich nicht angeboten, laut SDK-Doku ist es abgelöst.

**Nur lesend.** Kein Tool schreibt. Die Tools tragen `read_only_hint=True` als Annotation, und ein Test prüft, dass die Katalogdatei nach Tool-Aufrufen unverändert ist.

## Unerwartetes

- **mcp 2.x ist nicht mehr API-kompatibel zu 1.x.** `FastMCP` heißt jetzt `MCPServer` (`from mcp.server import MCPServer`). Der alte Import `mcp.server.fastmcp` bricht absichtlich mit einem Hinweis auf den Migrationsleitfaden ab. Fehler heißen `MCPError` statt `McpError`, Felder sind snake_case (`structured_content`, `is_error`, `read_only_hint`). Code aus Tutorials und von Sprachmodellen (meist 1.x) läuft also nicht ohne Anpassung. Das bestätigt den Hinweis aus der Aufgabe, generierten Code gegen die Doku zu prüfen.
- **Rückgabetyp entscheidet über strukturierte Ausgabe.** `-> dict` liefert in 2.3.0 nur Text, `-> dict[str, Any]` liefert zusätzlich `structured_content`. Mit `structured_output=True` bricht `-> dict` sogar beim Registrieren ab. Gefunden durch Ausprobieren mit dem In-Memory-Client.
- **Schema-Validierung vor dem Tool.** Werte außerhalb der im Schema angegebenen Grenzen (z. B. `max_results=0` in B) lehnt das SDK ab, bevor unsere Funktion läuft. Die Meldung kommt dann von pydantic („Input should be greater than or equal to 1“) und nicht aus unserem Text. Sie ist lesbar, aber technischer. Ich habe die Grenzen trotzdem im Schema gelassen, weil das Modell sie dort schon vor dem Aufruf sieht.
- Das SDK stellt jeder Fehlermeldung „Error executing tool <name>: “ voran.
- Das SDK liest in 2.x keine `MCP_*`-Umgebungsvariablen und keine `.env` mehr. `MCP_VARIANT` ist deshalb ausschließlich unsere eigene Variable.
- Bei stdio ist stdout der Protokollkanal. Ein `print()` im Server würde das Protokoll stören, deshalb gehen alle Logs nach stderr.

## Wie geprüft

- 40 Tests (`python -m unittest discover -s tests`): bestehende Shop-Tests sowie beide Varianten über den echten In-Memory-Client des SDK (Treffer, keine Treffer, unbekannte ID, Gesamtpreis, Filter, Hinweise, ausverkauft und ohne Angebote mit synthetischem Testkatalog, nur lesend, Datenanforderungen).
- Manuell über stdio als Unterprozess mit `scripts/try_mcp_client.py` (beide Varianten) und über `--transport http` mit einem URL-Client.
- Den MCP Inspector habe ich nicht selbst bedient (er braucht Node/npx und eine Browser-Oberfläche). Der Aufruf steht in der README.
- MongoDB als Quelle konnte ich nicht gegen Atlas testen, weil ich keine Zugangsdaten habe. Der Mongo-Pfad ist unverändert und durch die bestehenden Shop-Tests (Fake-Collection) abgedeckt.

# Lernweg: KI-Einkaufsagent

Entscheidungen und Ergebnisse stehen ausführlich in [agent.md](agent.md). Hier nur, was unterwegs überrascht hat. Stand: 16.12.2026.

## Verwendete Versionen

| Komponente | Version | Hinweis |
|---|---|---|
| Python | 3.12.16 | macOS 27, Apple M4, 24 GB |
| mcp | 2.3.0 | Client aus demselben SDK wie der Server |
| openai (Python-Paket) | 3.68.0 | nur als Client für die OpenAI-kompatible Schnittstelle von Ollama |
| Ollama | 0.40.22 | über Homebrew, Messungen vom 12. und 13.12. mit 0.40.21 |
| qwen3.5:9b | d63f830f28d5 | Standardmodell |
| llama3.1:8b | 46e0c10c039e | Vergleichsmodell |

## Unerwartetes

- **Kleine Modelle füllen Felder, die leer bleiben sollen.** Llama erfand zum Auftrag „Nuvora Slim 10, höchstens 27 Euro“ neun Pflichtmerkmale, darunter „Farbe Schwarz“ und „Gewicht 200 g“. Das Ergebnis war ein falsches „kein passendes Angebot“. Die Anweisung „Erfinde nichts dazu“ half nicht, ein einziges Beispiel mit vielen leeren Feldern schon.
- **Richtige Zahlen können eine falsche Aussage ergeben.** „Das günstigste Angebot kostet 24,80 €“ enthielt nur echte Zahlen, das günstigste kostete aber 23,90 €. Ein reiner Zahlenabgleich merkt das nicht. Deshalb gibt das Programm Bestwerte und Preisabstand vor, prüft entsprechende Aussagen und lässt den Text bei Fehlern einmal neu schreiben. Gefunden haben wir solche Sätze nur, weil wir die Texte gelesen haben. Alle Läufe galten als richtig.
- **Ein richtiges Ergebnis heißt nicht, dass jeder Schritt klappt.** Llama rief in der Testreihe nie selbst Angebote ab. Aufgefallen ist das nur, weil das Protokoll bei jedem MCP-Aufruf festhält, ob er vom Modell oder vom Programm kam.
- **Ollama schneidet lange Eingaben ab**, wenn die Kontextgröße zu klein ist. Über die OpenAI-kompatible Schnittstelle lässt sie sich nicht je Anfrage setzen, nur beim Start mit `OLLAMA_CONTEXT_LENGTH`. Der Kurzcheck prüft sie deshalb.
- **Port 5000 ist auf macOS oft belegt** (AirPlay-Empfang). Die Vorführung nutzt 5001.
- **Laufzeiten schwanken stark.** Nachts dauerten einzelne Läufe ein Mehrfaches, der Rechner lief dabei zeitweise im Akkubetrieb und im Ruhezustand. Wiederholte Aufträge sind schneller, weil Ollama den gemeinsamen Anfang der Eingabe zwischenspeichert.

## Gesamtprüfung am 15.12.2026

- **Nach dem Zusammenführen war die Testsuite rot, obwohl jeder Zweig für sich grün war.** Die Agenten-Tests stammten aus dem erweiterten Katalog vom 13.12. (13 Produkte, ausverkaufte Angebote, Lieferzeit „2-3 Tage“). Am 14.12. wurde der Katalog auf 12 Produkte zurückgesetzt. Beide Stände kamen sauber zusammen, aber die Tests passten nicht mehr dazu. Sonderfälle wie „ausverkauft“ und „ohne Angebote“ prüfen die Agenten-Tests deshalb jetzt auf dem synthetischen Testkatalog der MCP-Tests. Die echten Daten nutzen sie nur für Fälle, die es dort sicher gibt.
- **Ein Format statt zwei.** `catalog.py` las noch das frühere flache Format, das nur Tests verwendeten. Seit es entfernt ist, gibt es eine Leseregel weniger. Ob das Verhalten gleich blieb, habe ich vorher und nachher an allen MCP-Antworten beider Varianten, allen Shop-Seiten und den Entscheidungen zu den Demo-Aufträgen verglichen: keine Abweichung.
- **Erst messen, dann optimieren.** Laut Protokollen brauchen alle MCP-Aufrufe eines Auftrags zusammen etwa 0,03 s, das Sprachmodell den Rest der 10 bis 60 s. Ein Zwischenspeicher im Server hätte also nichts gebracht.
- **Erst die Live-Vorführung zeigte einen neuen Fehler.** Alle Tests waren grün, trotzdem endete Demo-Auftrag 1 mit Qwen in einer Rückfrage. Qwen trug einen Aufpreis pro Werktag ein, den der Auftrag nicht nennt, und die neue Aufpreis-Regel fragte deshalb nach. Die Tests hatten diesen Fall nicht abgedeckt, weil das simulierte Modell solche Werte nur liefert, wenn ein Test sie vorgibt. Jetzt verwirft das Programm den Wert mit Hinweis, ein Test hält den Fall fest.
- **Das Soll steht jetzt im Protokoll**, aber erst nach dem Lauf. So lassen sich Testreihen mit `scripts/auswertung.py` auszählen, ohne die Aufträge noch einmal zuzuordnen. Ein Test stellt sicher, dass der Agent das Soll nicht zu sehen bekommt.

## Nach der Antwort von Prof. Nanopoulos am 16.12.2026

- **Die Antwort hat den Versuchsumfang festgelegt:** voller Testsatz mit beiden Modellen, drei Wiederholungen bei Temperatur 0, Trefferquote je Auftrag, mindestens zwei Prüfmodi mit vollem Testsatz. Daraus ist [versuchsplan.md](versuchsplan.md) entstanden. Das Werkzeug hält dafür jetzt Temperatur und Datenquelle im Protokoll fest, und die Auswertung zeigt je Auftrag, wie stabil das Ergebnis war.
- **Echte Firmennamen in Atlas.** Erst der direkte Lesevergleich zeigte, dass in Atlas echte Namen eines bekannten Unternehmens und eines Vereins als Händler stehen. Das verstößt gegen § 1.4 und wäre mit jedem Lauf an ein kommerzielles Modell gegangen. Die neuen erfundenen Namen sollen glaubwürdig klingen, aber nichts verraten: Aus „Postenmarkt West“ wurde „Technikmarkt West“, weil „Posten“ schon nach Billiganbieter klingt.
- **„Gemeinsamer Katalogzugriff“ war zu ungenau formuliert.** Website und MCP-Server teilen sich den Code und die Quelle, aber keinen Prozess und keine Verbindung. Ein Teammitglied hat die Formulierung zu Recht hinterfragt. Das Nachverfolgen im Code ergab: Die Sache stimmte, die Beschreibung nicht ([projektstand.md](projektstand.md#datenwege-und-katalogzugriff)).
- **Der Ruhezustand verfälscht Zeiten unbemerkt.** Ein Lauf meldete 80,7 s, dauerte aber rund 13 Minuten, weil der Rechner zwischendurch schlief. Pythons `perf_counter` zählt unter macOS die Schlafzeit nicht mit. Seitdem laufen Reihen mit `caffeinate -i`.
- **Qwen nutzt einen neuen Filter von selbst.** Für den Bewertungsfilter von B wurden weder Prompt noch Agent geändert, Tool-Beschreibung und Schema reichten. Im Modus `model+code` wählte Qwen dagegen bei „Preis am wichtigsten“ das schnellste statt des günstigsten Angebots. Die Vorliebe hatte es selbst richtig erkannt.
- **Für die Demo braucht es keine Weboberfläche.** Das Problem waren die stillen Wartezeiten und dass der Unterschied zwischen A und B nur im Protokoll stand. Beides löst die Terminalausgabe jetzt selbst.
