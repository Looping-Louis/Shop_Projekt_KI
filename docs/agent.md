# KI-Einkaufsagent

Der Agent nimmt einen Kaufauftrag in natürlicher Sprache entgegen, fragt den Shop über MCP ab und empfiehlt ein Angebot oder sagt, dass keines passt. Start und Vorführung stehen in [demo.md](demo.md).

## Vom Auftrag zur Empfehlung

| Schritt | Wer | Was passiert |
|---|---|---|
| 1. Verstehen | Modell | Der Auftrag wird zu harten Vorgaben, Vorlieben und Unklarheiten (festes JSON-Schema). Das Programm warnt, wenn eine Zahl nicht im Auftrag steht. |
| 2. Abrufen | Modell | Das Modell ruft die MCP-Tools des Shops auf, höchstens 8 Runden. |
| 3. Vervollständigen | Programm | Es lädt über MCP nach, was für einen vollständigen Vergleich fehlt (nur Modus `code`). |
| 4. Entscheiden | Programm | Es prüft alle Angebote gegen die harten Vorgaben und ordnet die passenden nach den Vorlieben. |
| 5. Begründen | Modell | Es formuliert die Begründung. Das Programm gleicht sie mit den Daten ab. |

| Datei | Aufgabe |
|---|---|
| [agent.py](../agent.py) | Ablauf, MCP-Client, Prompts, Ausgabe, Laufprotokoll |
| [agent_policy.py](../agent_policy.py) | Vorgaben, Prüfung, Rangfolge. Ohne Modell und MCP testbar |
| [agent_llm.py](../agent_llm.py) | Anbindung des Sprachmodells |

**Shopdaten kommen nur über MCP.** Der Agent importiert nichts aus `catalog.py`, `mcp_tools.py`, `mcp_server.py` oder `app.py`, ein Test sichert das ab. Wie Website, MCP-Server und Agent an ihre Daten kommen, steht in [projektstand.md](projektstand.md#datenwege-und-katalogzugriff).

**Was die Ausgabe zeigt.** Erst die erkannten Vorgaben (Muss, Vorlieben). Dann jeden MCP-Aufruf mit Argumenten, Ergebnis und Aufrufer (Modell oder Programm). Zwischen den Aufrufen steht, welcher Schritt gerade läuft und seit wie vielen Sekunden, zum Beispiel „( 25 s) Modell formuliert die Begründung …“. Am Ende kommen Ergebnis, Begründung, Rangliste und ausgeschlossene Angebote mit Grund. Mit `--show-offers` steht unter jedem `get_offers` eine Tabelle der gelieferten Angebote. Daran sieht man den Unterschied zwischen A und B direkt am Aufruf: Gesamtpreis, Sortierung, Filter.

## Entscheidungen

**Das Programm entscheidet, das Modell versteht und erklärt.** Rechnen und Vergleichen macht das Programm fehlerfrei, kleine Sprachmodelle nicht (siehe [Ergebnisse](#ergebnisse)). Für die Forschungsfrage „Wer prüft die Vorgaben?“ lässt sich das umschalten:

| `--mode` | Wer wählt | Wer prüft |
|---|---|---|
| `code` (Standard) | Programm | Programm |
| `model+code` | Modell. Das Programm korrigiert die Wahl, wenn der Angebotsvergleich ein besseres Angebot ergibt. | Programm prüft Pflichtvorgaben, genannte Werte und Rangfolge. Bei Fehlern in Pflichtvorgaben oder Angaben bekommt das Modell einen zweiten Versuch. |
| `model` | Modell | niemand. Probleme stehen nur im Protokoll |

In `model+code` ergänzt das Programm die MCP-Daten und berechnet die Rangfolge sowohl bei einer gültigen Empfehlung als auch bei „kein passendes Angebot“. Wählt das Modell ein gleichwertiges Angebot, bleibt seine Wahl stehen. Das Protokoll enthält die Modellentscheidung unter `attempts`, die Rangfolge unter `evaluation` und das geprüfte Ergebnis unter `result`.

Nennt der Auftrag einen festen Aufpreis pro eingespartem Werktag oder pro Verbesserung der Händlerbewertung, lädt das Programm in jedem Modus die Angebote, berechnet die Rangfolge und formuliert die Begründung.

**Der Begründungstext wird geprüft.** Verworfen wird ein Text mit Zahlen, die nicht in den Daten stehen, mit einem falschen „günstigste“ oder „schnellste“ oder mit Tagesabständen („zwei Tage länger“), weil die Modelle dabei Abstand und Richtung verwechseln. Das Modell bekommt einmal eine Rückmeldung. Danach erscheint ein Text aus dem Programm, der als solcher gekennzeichnet ist.

Das Ergebnis kann eine Empfehlung, kein passendes Angebot mit den knappsten Alternativen, eine Rückfrage, eine abgelehnte Modellentscheidung oder ein technischer Fehler mit Exit-Code 2 sein.

**Lokales Modell als Standard.** Es kostet nichts, braucht kein Internet und liefert mit festem Seed ähnliche Läufe. Andere Anbieter mit OpenAI-kompatibler Schnittstelle sind über Umgebungsvariablen einstellbar.

## Bewertungsregeln

Diese Regeln muss die Sollrechnung der Versuche teilen, sonst weichen Soll und Agent aus Definitionsgründen ab.

- Gesamtpreis = Artikelpreis + Versand, gerechnet in Cent. Der Höchstpreis gilt inklusive Versand.
- Der Katalog nennt die Lieferzeit in ganzen Werktagen (`delivery_workdays`), beide Varianten geben sie als `delivery_days_min` und `delivery_days_max` aus. Für die Frist zählt die **späteste** Lieferung. „Tage“ im Auftrag gelten wie „Werktage“, 24 Stunden sind 1 Tag.
- Unbekannt heißt nicht erfüllt. `0` und `false` sind dagegen bekannte Werte.
- Nur lieferbare Angebote kommen infrage. Fehlt bei einem Katalogangebot die Verfügbarkeitsangabe, zählt eine vorhandene Lieferzeit als Hinweis auf Lieferbarkeit. Ein ausdrückliches `out_of_stock` hat Vorrang.
- Technische Merkmale stehen am Produkt, Farbe und beigelegtes Kabel am Angebot.
- Eine Farbe direkt vor „Powerbank“ („eine schwarze Powerbank“) ist Pflicht, auch wenn das Modell sie als Wunsch einordnet. Die Ausgabe nennt das als Hinweis. Nicht bei „gern“, „am liebsten“, „kein“ oder „schwarze oder weiße“ im selben Satzteil.
- Vorlieben ergeben eine gewichtete Summe: hoch 3, mittel 2, niedrig 1. Je Kriterium bekommt das beste passende Angebot 1 Punkt, das schlechteste 0, dazwischen linear.
- Eine ausdrückliche Regel wie „bei gleicher Händlerbewertung gewinnt der günstigere Preis“ legt eine Reihenfolge fest. Das Programm vergleicht zuerst die Bewertung. Der Gesamtpreis entscheidet bei gleicher Bewertung.
- Ohne Vorliebe zählt der Gesamtpreis. Die Ausgabe nennt diese Annahme.
- Bei einem festen Aufpreis pro eingespartem Werktag vergleicht das Programm in jedem Modus alle passenden Angebote über MCP. Der Vergleichswert ist der Gesamtpreis inklusive Versand plus Aufpreis mal (späteste Lieferzeit in Werktagen minus eins). Weitere Vorlieben zählen bei gleichem Vergleichswert. Angebote ohne bekannten Gesamtpreis oder Lieferzeit scheiden aus. Bei einem mehrdeutigen Betrag fragt der Agent nach. Nennt nur das Modell einen Aufpreis und spricht der Auftrag nirgends von früherer oder schnellerer Lieferung, wird der Wert mit einem Hinweis verworfen.
- Bei einem Aufpreis pro Bewertungsschritt ist der Vergleichswert der Gesamtpreis inklusive Versand plus Aufpreis mal (5 minus Händlerbewertung) geteilt durch den Bewertungsschritt. Gerechnet wird mit dem angegebenen Schritt, zum Beispiel 0,1 Bewertungspunkten. Angebote brauchen einen bekannten Gesamtpreis und eine Händlerbewertung. Bei unklaren Beträgen oder Schritten fragt der Agent nach.
- Gleichstand: Gesamtpreis, Lieferzeit, Händlerbewertung, `offer_id`. Gleichwertig sind Angebote, die bei den Vorlieben und beim Gesamtpreis gleichauf liegen. Nennt der Auftrag selbst eine Regel für den Gleichstand, gilt diese.
- Ein genauer Modellname gewinnt: „Travel 20“ ist nicht „Travel 20 Pro“.

## Testreihen (für Person 5)

Welche Reihen der Bericht braucht und mit welchen Befehlen, steht in [versuchsplan.md](versuchsplan.md).

```sh
export CATALOG_SOURCE=json
.venv/bin/python agent.py --orders testsatz.json --repeat 3 --variant A --mode code --model qwen3.5:9b --runs-dir laeufe/probe
```

Die Datei ist eine JSON-Liste. `expected_offer_id` ist optional, `null` steht für „kein passendes Angebot“. `equivalent_offer_ids` nennt optional weitere Angebote, die nach dem Auftrag genauso richtig sind. `art` (eindeutig, Zielkonflikt, Fallstrick, unerfüllbar) ist optional und ergibt in der Auswertung eine Tabelle je Auftragsart. Das Soll geht nie an den Agenten.

```json
[{"id": "preis", "art": "Zielkonflikt", "order": "Ich möchte …", "expected_offer_id": "PB-006-A1"}]
```

Jeder Lauf ergibt eine Datei in `laeufe/` oder im Ordner von `--runs-dir` (`laeufe/` steht in `.gitignore`):

| Feld | Inhalt |
|---|---|
| `order_id`, `order`, `started_at` | Auftrag und Zeitpunkt |
| `settings`, `versions` | Variante, Modus, Modell, Temperatur, Seed, Versionen. Kein Schlüssel |
| `settings.data` | seit 16.12.2026: MCP-Ziel (`stdio` oder URL), `catalog_source`, `catalog_path`. Nie die `MONGODB_URI` |
| `stages` | seit 16.12.2026: Schritte mit Startzeit in Sekunden, z. B. wann das Modell mit der Begründung begann |
| `policy_raw`, `policy` | Vorgaben wie vom Modell geliefert und nach der Prüfung |
| `tool_calls` | alle MCP-Aufrufe mit Argumenten, Antwort, Dauer und `caller` (`model` oder `code`) |
| `evaluation` | Rangfolge und Ausschlussgründe, wenn das Programm die Angebote vergleicht |
| `attempts` | Modellmodi: jede Wahl des Modells mit gefundenen Problemen |
| `result` | `status` (`empfehlung`, `kein_passendes_angebot`, `rueckfrage`, `pruefung_nicht_bestanden`, `technischer_fehler`) und Angebot |
| `answer` | Begründung, `source` (`model` oder `code`), verworfene Texte |
| `llm_calls`, `seconds`, `error` | Dauer und Tokenzahl je Modellaufruf, Gesamtdauer, Fehlerstelle |

Die Terminalzeile je Testfall zeigt bei einer Empfehlung die Angebots-ID und den Händler.

Für die Auswertung wichtig: Im Modus `code` sagt ein richtiges Ergebnis nichts darüber, ob das Modell die Daten selbst abgerufen hat. Das zeigt nur `caller`.

Das Soll schreibt der Agent erst **nach** dem Lauf als `expected_offer_id` und gegebenenfalls `equivalent_offer_ids` ins Protokoll. Am Ende der Reihe steht „x von y Läufen wie erwartet“. Die Tabellen für die Auswertung erzeugt ein Skript:

```sh
.venv/bin/python scripts/auswertung.py                          # alle Protokolle in laeufe/
.venv/bin/python scripts/auswertung.py laeufe/probe/*.json --orders testsatz.json   # eine Reihe
```

Es gibt Markdown-Tabellen aus: je Modell, Temperatur, Datenquelle, Variante und Modus, je Auftragsart (wenn die Auftragsdatei `art` hat) und je Auftrag. Die Spalten sind Läufe, richtig, Modellwahl richtig, technische Fehler, mittlere Dauer, MCP-Aufrufe durch Modell und Programm und wie oft der Begründungstext vom Programm kam. „richtig“ bewertet das Endergebnis, in `model+code` also nach einer Korrektur durch das Programm. „Modellwahl richtig“ bewertet die erste Wahl des Modells davor und zählt nur Läufe, in denen das Modell gewählt hat. Je Auftrag zeigt „Ergebnisse“, wie oft welches Ergebnis kam, etwa `PB-006-A1 ×3`. Welche Läufe zusammengehören (gleicher Code, gleicher Katalog), entscheidet die Auswahl der Dateien. Läufe vor einer Katalog- oder Codeänderung gehören nicht in dieselbe Tabelle. Läufe vor dem 16.12.2026 stehen unter „Daten: nicht protokolliert“.

Die sechs Aufträge in [demo/auftraege.json](../demo/auftraege.json) wurden zum Entwickeln der Prompts und für die Vorführung benutzt. Sie ersetzen den unabhängigen Testsatz nicht.

## Konfiguration

| Variable | Standard | Bedeutung |
|---|---|---|
| `LLM_BASE_URL` | `http://127.0.0.1:11434/v1` | Adresse des Modellanbieters |
| `LLM_MODEL` | `qwen3.5:9b` lokal, `gpt-6-luna` am OpenAI-Endpunkt | Modell, auch über `--model` |
| `LLM_API_KEY` | leer | nur für kommerzielle Anbieter, nie ins Repo |
| `LLM_TEMPERATURE`, `LLM_SEED` | `0`, `7` | leer = nicht senden. Bei Luna entfällt der veraltete Parameter `seed`. |
| `LLM_REASONING_EFFORT` | `none` | schaltet den Denkmodus aus, leer = nicht senden. Bei Luna sendet der Agent immer `none`. |
| `LLM_TIMEOUT` | `180` | Sekunden je Anfrage |
| `LLM_MAX_TOKENS` | `2048` | Höchstzahl Token je Antwort, leer = keine Grenze. Eine abgeschnittene Antwort ist ein technischer Fehler. So bricht eine Endlosschleife des Modells nach Minuten ab statt am Zeitlimit |
| `SHOP_URL` | veröffentlichter Shop bei Render-MCP, sonst `http://127.0.0.1:5001` | Optionale Adresse für die Produktlinks. `--shop-url` hat Vorrang. |

Der Agent startet den MCP-Server selbst über stdio und gibt ihm nur `CATALOG_*` und `MONGODB_*` weiter, nicht den Modellschlüssel. Mit `--mcp-url http://127.0.0.1:8000/mcp` nutzt er einen laufenden HTTP-Server. `--variant` muss dann zum Server passen.

### OpenAI statt Ollama

```sh
read -rs LLM_API_KEY
export LLM_API_KEY
export CATALOG_SOURCE=json LLM_BASE_URL=https://api.openai.com/v1 LLM_MODEL=gpt-6-luna
.venv/bin/python agent.py "Ich suche eine Powerbank mit USB-C für höchstens 30 Euro."
.venv/bin/python agent.py --variant B --orders demo/auftraege.json
```

Der Agent übergibt die Shop-Funktionen als `tools` an Chat Completions und führt Modellaufrufe dieser Funktionen über seinen MCP-Client aus. Luna benötigt dafür `reasoning_effort="none"`. Die Tokenobergrenze `LLM_MAX_TOKENS` wird als `max_completion_tokens` gesendet. Auftrag und abgerufene Katalogdaten gehen dabei an OpenAI. [GPT-6 Luna in der OpenAI-Dokumentation](https://developers.openai.com/api/docs/models/gpt-6-luna)

## Ergebnisse

**Vorstudie, Stand 12. und 13.12.2026, alter Katalog mit alten Händlernamen** (z. B. „Stromregal“, „Kabelkiste“). Seit dem 16.12. hat der Katalog neue, erfundene Händler und neue Werte ([fallstricke.md](fallstricke.md)). Die Zahlen unten belegen deshalb nur Tendenzen. Die eigentlichen Reihen stehen in [versuchsplan.md](versuchsplan.md).

Gemessen am 12. und 13.12.2026 mit den fünf damaligen Demo-Aufträgen. Der Agent nutzte echte Aufrufe des Sprachmodells und einen lokalen MCP-Server über stdio mit synthetischen Demodaten. Das Soll wurde vorher unabhängig vom Agenten berechnet und nicht angepasst. [Demo-Aufträge](../demo/auftraege.json)

Der lokale Demokatalog hatte zum Messzeitpunkt 13 Produkte und 38 Angebote, vom 14. bis 15.12. dann 12 Produkte und 36 Angebote, seit dem 16.12. 12 Produkte und 42 Angebote. Die Soll-Angebote der fünf damaligen Aufträge sind auch im neuen Katalog dieselben, am 16.12. unabhängig nachgerechnet. Preise und Händler in den Tabellen unten gelten für den Stand vom 13.12. Die OpenAI-Protokolle zu diesem Stand liegen lokal in `laeufe/` und dokumentieren Variante B im Modus `code`. [Aktueller Demokatalog](../tests/fixtures/demo_catalog.json)

**Umgebung:** Apple M4, 24 GB, macOS 27. Python 3.12.16, mcp 2.3.0, openai 3.68.0, Ollama 0.40.21, Kontext 16.384 Token, Temperatur 0, Seed 7, Denkmodus aus.

### Wer entscheidet? Läufe mit richtigem Ergebnis

| Modell | Variante | `code` | `model+code` | `model` |
|---|---|---|---|---|
| qwen3.5:9b | A | 15 von 15 | 5 von 5 | 4 von 5 |
| qwen3.5:9b | B | 15 von 15 | 4 von 5 | 4 von 5 |
| llama3.1:8b | A | 15 von 15 | 1 von 5 | 0 von 5 |
| llama3.1:8b | B | 15 von 15 | 1 von 5 | 0 von 5 |

`code` lief mit drei Wiederholungen je Auftrag, die beiden anderen Modi nur einmal. Das sind Hinweise und keine belastbaren Quoten, erst recht nicht für einen Vergleich von A und B.

Nach dieser Reihe wurde nur noch die Prüfung der Begründungstexte geändert (Prompt und Abgleich), nicht Verstehen, Abruf oder Auswahl. Mit der endgültigen Prüfung liefen danach alle fünf Aufträge noch einmal mit Qwen auf A und B: 10 von 10 richtig, alle Begründungen von Hand gelesen und inhaltlich richtig.

### Stichprobe mit gpt-4o-mini

Am 13.12.2026 liefen die fünf Aufträge je einmal mit dem kommerziellen Modell `gpt-4o-mini`: Variante B, Modus `code`, `CATALOG_SOURCE=json`, Temperatur 0, Seed 7. Alle fünf Ergebnisse entsprachen dem Soll, technische Fehler gab es keine.

Die Läufe brauchten zusammen 47.679 Eingabe- und 1.498 Ausgabetoken. Das entsprach rund 0,8 US-Cent bei den damaligen Listenpreisen von 0,15 $ je Million Eingabetoken und 0,60 $ je Million Ausgabetoken.

| Auftrag | Ergebnis | Dauer | MCP-Aufrufe vom Modell | MCP-Aufrufe vom Programm |
|---|---|---|---|---|
| preis | PB-006-A1 | 10,7 s | 4 | 1 |
| lieferzeit | PB-006-A3 | 9,4 s | 4 | 1 |
| unerfuellbar | kein passendes Angebot | 7,5 s | 3 | 2 |
| versandfalle | PB-005-A2 | 9,2 s | 5 | 24 |
| freie_suche | PB-009-A2 | 10,2 s | 7 | 24 |

- **Verstehen und Begründen:** Alle Vorgaben wurden richtig erkannt. Die fünf Begründungen sind von Hand gelesen, inhaltlich richtig und brauchten keinen zweiten Versuch.
- **Abruf:** Alle 23 Tool-Aufrufe des Modells waren gültig. Anders als Llama rief es in jedem Lauf selbst `get_offers` auf.
- **„freie_suche“ gelang nur dank des Programms.** Das Modell bekam das richtige Produkt PB-009 nie zu sehen (siehe nächster Abschnitt).

Das richtige Ergebnis ist also eine Leistung von Modell und Programm zusammen. Für einen Vergleich mit Qwen und Llama reicht ein Lauf je Auftrag nicht, außerdem fehlen Variante A und die beiden Modellmodi.

### Wo Fehler entstanden

| Stelle | Beobachtung | Folge |
|---|---|---|
| Verstehen | Llama erfand ohne Beispiel im Prompt bis zu neun Pflichtmerkmale und meldete fälschlich „kein passendes Angebot“ | Beispiel ergänzt. Danach wurden die fünf Aufträge richtig gelesen, ein freier Zusatzauftrag aber weiterhin nicht |
| Abruf | Llama rief `get_product_details` mit einer Liste `product_ids` auf und wiederholte den Fehler siebenmal | Hinweis im Prompt, der Fehler trat nicht mehr auf |
| Abruf | Llama rief in keinem Lauf der Reihe selbst `get_offers` auf | im Modus `code` lädt das Programm nach, in den Modellmodi fehlen die Angebote |
| Abruf | `gpt-4o-mini` suchte bei „freie_suche“ nach „Powerbank 20000mAh 65W USB-C“ und bekam 10 der damals 13 Produkte, PB-009 war nicht dabei. Die drei Produkte, die es danach prüfte, hatten kein passendes Angebot | im Modus `code` lädt das Programm alle Produkte nach und findet PB-009-A2. In den Modellmodi hätte das richtige Angebot gefehlt |
| Auswahl | Ohne Angebotsdaten erfand Llama Angebote („O-001“, 24,99 €) | `model+code` erkennt das, `model` gibt sie aus |
| Auswahl | Qwen wählte (B, „preis“) 24,80 € als „günstigstes“ Angebot, obwohl 23,90 € in derselben Antwort stand | `model+code` erkannte das damals nicht, weil alle harten Vorgaben erfüllt waren. Seit dem 17.12. prüft das Programm auch die Rangfolge und korrigiert die Wahl |
| Auswahl | Qwen wählte (A, „freie_suche“, Modus `model`) 41,90 € statt 39,80 € und begründete das mit der schnelleren Lieferung | verlangt war „möglichst günstig“ |
| Verstehen | Qwen setzte am 15.12. beim Auftrag „preis“ einen Aufpreis von 1 € pro eingespartem Werktag, der im Auftrag nicht vorkommt. Der Agent antwortete mit einer Rückfrage statt mit PB-006-A1 | Wert wird jetzt mit Hinweis verworfen. Eine Rückfrage kommt nur noch, wenn der Auftrag von früherer oder schnellerer Lieferung spricht |
| Begründung | Qwen schrieb „das günstigste … 24,80 €“, „drei Werktage länger“ (richtig: zwei) und „die einzige Variante“ (richtig: eine von drei) | Prüfung und zweiter Versuch ergänzt |
| Auswahl | Qwen wählte am 16.12. (neuer Katalog, B, „preis“, Modus `model+code`) PB-006-A3 für 26,90 € mit „der niedrigste Preis unter den schnellsten Lieferzeiten“, obwohl es selbst „Gesamtpreis (hoch)“ erkannt hatte. Richtig: PB-006-A1 für 23,90 € | `model+code` ließ das damals durch, weil alle harten Vorgaben erfüllt waren. Seit dem 17.12. prüft das Programm auch die Rangfolge und korrigiert die Wahl. Aufzeichnung: [preis_model+code.json](../demo/aufzeichnungen/preis_model+code.json) |
| Verstehen | Qwen las am 18.12. bei T11 „eine schwarze Powerbank“ in zwei Läufen auf zwei Rechnern als Wunsch. Das Modell wählte trotzdem das richtige schwarze Angebot, `model+code` korrigierte auf ein günstigeres blaues | Eine Farbe direkt vor „Powerbank“ gilt jetzt als Pflicht |
| Abruf | Qwen schrieb am 18.12. beim Abrufen endlos weiter, bis der Kontext fast voll war (T02 in Lauf 2, wahrscheinlich auch T09 in Lauf 1). Der Lauf brach erst am Zeitlimit von 1.800 bzw. 1.200 s ab | `LLM_MAX_TOKENS` begrenzt jede Antwort, standardmäßig auf 2.048 Token |

Im Modus `model+code` kam Llama beim unerfüllbaren Auftrag nur zufällig zum richtigen Ergebnis: Die erste Wahl war ein erfundenes Angebot, die zweite „kein passendes Angebot“.

### Laufzeiten

Mit Qwen am Netzteil, jeweils erster Lauf und Wiederholungen. Wiederholungen sind schneller, weil Ollama den Anfang der Eingabe zwischenspeichert.

| Auftrag | Variante B | Variante A |
|---|---|---|
| Modell genannt (Demo 1 bis 3) | 17 bis 54 s | 27 bis 74 s |
| freie Suche über alle Produkte | 61 bis 117 s | 72 bis 166 s |

Mit `gpt-4o-mini` dauerten alle fünf Aufträge 7,5 bis 10,7 s (Variante B, je ein Lauf). Diese Zeiten hängen von der Internetverbindung und vom Anbieter ab.

**Wo die Zeit bleibt.** Mittelwerte aus den Protokollen im Modus `code`, Qwen, Variante B: 58 s je Auftrag, davon etwa 40 s Abruf durch das Modell, 10 s Begründung und 7,5 s Verstehen. Alle MCP-Aufrufe zusammen brauchten 0,03 s, bei `gpt-4o-mini` 0,05 s von 9,4 s. Variante A dauerte mit Qwen im Mittel 69 s.

Ein Zwischenspeicher im MCP-Server oder ein schnellerer Katalogzugriff brächte deshalb nichts Messbares. Der einzige große Hebel wäre, im Modus `code` den Abruf durch das Modell wegzulassen, weil das Programm ohnehin nachlädt. Dann unterschieden sich die Modi aber nicht mehr nur darin, wer entscheidet, und die bisherigen Messungen wären nicht mehr vergleichbar. Deshalb bleibt der Ablauf, wie er ist.

### Weitere Prüfungen

| Prüfung | Ergebnis |
|---|---|
| Automatische Tests am 15.12.2026: 90, davon 48 für den Agenten (simuliertes Modell, echter MCP-Server in A und B) | alle bestanden, mit und ohne `CATALOG_SOURCE=json` |
| Automatische Tests am 16.12.2026 nach Katalogwechsel und Erweiterungen: 101, davon 56 für den Agenten, 37 für den MCP-Server | alle bestanden, mit und ohne `CATALOG_SOURCE=json` |
| Live am 16.12.2026, neuer Katalog, Qwen, Ollama 0.40.22, `--runs-dir laeufe/demo-1612`: alle sechs Demo-Aufträge mit B, Fall „bewertung“ insgesamt viermal mit B und viermal mit A, Gegenlauf ohne Mindestbewertung, je ein Lauf `model+code` („preis“) und `model` („versandkosten“) | Modus `code`: alle 14 Läufe im Soll, B 15 bis 74 s, A 33 bis 34 s (ein weiterer A-Lauf war durch den Ruhezustand gestört). Qwen nutzte in B bei „bewertung“ jedes Mal den Filter `min_seller_rating`. `model`: im Soll, 90 s. `model+code`: Abweichung, siehe [Wo Fehler entstanden](#wo-fehler-entstanden) |
| Kurzcheck am 16.12.2026 lokal und gegen Render | lokal 12 Produkte und 42 Angebote, Shop und MCP gleich. Eine absichtlich veränderte Katalogkopie wurde erkannt. Render-Shop gegen Render-MCP vor dem Upload: 12 Produkte und 36 Angebote gleich (alter Atlas-Stand) |
| Render nach dem Atlas-Upload am 16.12.2026, nur lesend | Kurzcheck: Render-Shop und Render-MCP gleich, 12 Produkte und 42 Angebote. Render-MCP gegen die lokale Datei: alle Angebote und Produktdetails Feld für Feld gleich. `min_seller_rating` fehlt auf Render noch, der Code ist nicht gepusht |
| Sieben Aufzeichnungen vom 16.12. abgespielt, Shop-Links per HTTP gegen die Shop-Seite geprüft | Zeile vorhanden, Händler, Preis, Versand und Gesamtpreis gleich |
| HTTP-Verbindung (`--mcp-url`), je ein Auftrag mit A und B | richtiges Ergebnis |
| Live-Vorführung am 15.12.2026 mit dem Stand nach der Gesamtprüfung: Kurzcheck, Demo 1 bis 3 mit A und B über stdio, „lieferzeit“ über HTTP (Variante B), drei Aufzeichnungen, Shop-Seite PB-006. Qwen, Ollama 0.40.22 | alle Ergebnisse wie im Soll, nach der Korrektur des Aufpreises (siehe [Wo Fehler entstanden](#wo-fehler-entstanden)). Dauer B 44 bis 54 s, A 44 bis 73 s |
| Dialog mit zwei Aufträgen nacheinander | beide bearbeitet, sauber beendet |
| Vier empfohlene Angebote gegen die Shop-Seite | Preis, Versand, Gesamtpreis, Lieferzeit und Bewertung gleich |
| MCP-Server (Variante B) mit MongoDB Atlas: `search_products("Powerbank")` | Zugriff funktioniert, kein Fehler, 10 Treffer wie mit der lokalen Datei |
| Atlas gegen den lokalen Demokatalog (13.12.2026) | Atlas 12 Produkte und 36 Angebote, lokal damals 13 und 38. Alle Produkte wichen ab, siehe unten |
| MCP-Server nicht erreichbar, Modellserver aus, Modell fehlt, Zeitlimit, ungültige Einstellung | verständliche Meldung, Exit-Code 2 |

**Atlas enthielt bei der Prüfung einen älteren Katalog.** Umfang und Abweichungen passen zur ersten Fassung des Demokatalogs (Commit c78a77b). Dort fehlt bei allen 36 Angeboten die Verfügbarkeitsangabe. Mit dem damaligen Code hätte der Agent bei allen fünf Demo-Aufträgen kein passendes Angebot gefunden. Das wurde mit der alten Datei nachgerechnet. Die Produktsuche allein zeigte die Abweichung nicht, denn ihre 10 Treffer waren in beiden Fassungen gleich.

**Lesevergleich und Upload am 16.12.2026.** Vor dem Upload enthielt Atlas noch den alten Stand mit 36 Angeboten, ohne `availability` und mit drei echten Firmennamen. Das Team hat das Dokument danach durch die neue Demodatei ersetzt ([README](../README.md#demokatalog-nach-atlas-übernehmen)). Seitdem liefern Render-MCP und lokale Datei dieselben Daten.

**Vom 14. bis 15.12.2026 passte der Stand rechnerisch.** Seitdem gilt ein Angebot ohne Verfügbarkeitsangabe als lieferbar, wenn seine Lieferzeit bekannt ist. Mit dieser Regel ergibt die alte Fassung c78a77b über `catalog.py` genau denselben Katalog wie die aktuelle Demodatei. Die Nachrechnung vom 15.12.2026 verwendete die beiden lokalen Fassungen. Der direkte Lesevergleich gegen Atlas steht noch aus. [Aktueller Demokatalog](../tests/fixtures/demo_catalog.json)

Nicht geprüft: der Agent mit MongoDB Atlas, `gpt-4o-mini` mit Variante A und in den Modellmodi, Windows und Linux.

## Grenzen

- **Ausgelassene Wünsche bemerkt das Programm nicht.** Es warnt bei erfundenen Zahlen, aber nicht, wenn das Modell einen Teil des Auftrags überliest. Beispiel: Aus „am liebsten unter 200 Gramm“ wird nur „leicht“, aus „vom gut bewerteten Händler“ wird bei Qwen nichts. Deshalb zeigt die Ausgabe die erkannten Vorgaben vor dem Ergebnis.
- **Erfundene Vorgaben werden nicht entfernt.** Eine Zahl, die nicht im Auftrag steht, erzeugt einen Hinweis, gilt aber trotzdem. Bei erfundenen Farben oder Ausstattungen gibt es keinen Hinweis.
- **Die Textprüfung ist nicht vollständig.** Eine richtige Zahl beim falschen Angebot fällt nicht auf. Die Werte über der Begründung kommen deshalb immer direkt aus der Tool-Antwort.
- **Kontextgröße.** Eine freie Suche über die damals 13 Produkte brauchte bis zu 12.311 von 16.384 Token. Ein deutlich größerer Katalog braucht mehr Kontext oder eine engere Suche. Außerdem liefert `search_products` höchstens 50 Produkte, ohne die Angabe `max_results` sogar nur 10. Die Antwort sagt nicht, dass Treffer weggelassen wurden.

- **Texte von Händlern erreichen das Modell ungefiltert.** Gegen eingeschleuste Anweisungen helfen eine Zeile im Prompt und in `model+code` die Prüfung durch das Programm. Im Modus `model` gibt es keine Prüfung. Wie gut das wirkt, misst V4 ([versuchsplan.md](versuchsplan.md#v4-manipulation)).

## Offene Punkte im Team

| Thema | Mit wem |
|---|---|
| Code pushen, danach den Kurzcheck gegen Render wiederholen. Atlas ist seit dem 16.12. aktuell, der Bewertungsfilter fehlt auf Render bis zum Push. Künftige Änderungen an Atlas auch in die [Demodatei](../tests/fixtures/demo_catalog.json) übernehmen | Person 1, 2, 3 |
| Regel „fehlende Verfügbarkeit gilt als lieferbar“ bestätigen. Die Website zeigt dann „Lieferbar“, obwohl der Datensatz nichts dazu sagt | Person 1, 2 |
| `search_products` meldet nicht, wenn die Trefferliste gekürzt ist. Ein Feld mit der Gesamtzahl der Treffer würde helfen, ändert aber die Schnittstelle und muss vor der Messreihe entschieden sein | Person 3, 5 |
| Versuchsreihen V1 bis V4 nach [versuchsplan.md](versuchsplan.md), Läufe mit `gpt-6-luna` erst nach Freigabe | Person 4, 5 |
| Zusätzliche Forschungsfragen: Projektbeschreibung und Teamplan nennen mindestens eine, die Folien mindestens zwei | alle |

Den Stand aller Rollen gegen die Projektbeschreibung zeigt [projektstand.md](projektstand.md).
