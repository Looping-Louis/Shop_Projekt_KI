# Versuchsplan für den Bericht

Welche Versuchsreihen das Projekt braucht, wie sie gestartet werden und wie lange sie dauern. Grundlage sind die Projektbeschreibung (§ 2.3, § 2.4, § 1.7) und die Antwort von Prof. Nanopoulos auf die Fragen des Teams. Stand: 16.12.2026. Noch keine Reihe ist gelaufen, weil der Testsatz fehlt.

## Was die Antwort des Professors festlegt

| Punkt | Vorgabe | Folge für den Plan |
|---|---|---|
| Modellvergleich | voller Testsatz (mindestens 20 Aufträge) mit beiden Modellen, dieselben Aufträge | V1 läuft mit allen Aufträgen, keine Auswahl für das lokale Modell |
| Wiederholungen | 3 bei fester Temperatur. Wer Temperatur über 0 probiert, nimmt 5 | Temperatur 0, Seed 7, 3 Wiederholungen. Die Temperatur steht in jedem Protokoll |
| Ergebnis je Auftrag | ausweisen, wie oft das Ergebnis richtig war. „Keine Abweichung zwischen den Läufen“ ist eine belegbare Aussage | [scripts/auswertung.py](../scripts/auswertung.py) zeigt je Auftrag „richtig“ und „Ergebnisse“ (z. B. `PB-006-A1 ×3`) |
| Prüfvarianten | mindestens zwei, die dritte lohnt sich. Ein Modell genügt, aber mit vollem Testsatz und kurzer Begründung der Wahl | V2 mit allen drei Modi, die schon eingebaut sind |
| Teilmengen | nur für zusätzliche Varianten (z. B. weitere Fragen aus dem Katalog). Vorab festlegen, alle Auftragsarten abdecken, im Bericht dokumentieren | nur V4 läuft auf einer Teilmenge |
| Oberfläche | Terminal genügt. Die Demo muss zeigen, welche Tools der Agent aufruft und was er empfiehlt | siehe [demo.md](demo.md) |

Der Vergleich von MCP-Variante A und B ist laut § 2.4 eine Pflichtfrage („Vergleichen Sie dazu mindestens zwei Varianten der Schnittstelle“). Er ist also keine zusätzliche Variante und läuft deshalb auf dem vollen Testsatz (V3).

## Feste Größen

Diese Größen gelten für alle Reihen. Ändert sich eine davon, sind die Läufe danach nicht mehr mit den früheren vergleichbar.

| Größe | Wert | Wo festgehalten |
|---|---|---|
| Katalog | [tests/fixtures/demo_catalog.json](../tests/fixtures/demo_catalog.json), Stand 16.12.2026 (12 Produkte, 42 Angebote), über `CATALOG_SOURCE=json` | Protokoll `settings.data`, Git-Commit |
| MCP-Server | lokal über stdio, vom Agenten gestartet | Protokoll `settings.data.mcp` |
| Temperatur, Seed | 0 und 7 | Protokoll `settings.llm` |
| Denkmodus (Ollama) | aus (`LLM_REASONING_EFFORT=none`) | Protokoll `settings.llm` |
| Kontext (Ollama) | 16.384 Token | Kurzcheck vor jeder Reihe |
| Code und Prompts | ein Git-Commit für alle Reihen | Commit im Bericht nennen (`git rev-parse --short HEAD`) |

Atlas bleibt außen vor. Dort kann das Team die Daten ändern, die lokale Datei ist dagegen über den Commit eingefroren. Inhaltlich sind beide nach dem Upload gleich, das prüft der Kurzcheck ([README](../README.md#demokatalog-nach-atlas-übernehmen)).

## Testsatz (Person 5)

Mindestens 20 Aufträge, festgelegt vor dem ersten Lauf und danach nicht mehr geändert. Die vier Auftragsarten nach § 2.3 sollen alle vorkommen. Format, eine JSON-Liste:

```json
[
  {"id": "t01", "art": "Zielkonflikt", "order": "Ich möchte die Nuvora Slim 10 …", "expected_offer_id": "PB-006-A1"},
  {"id": "t02", "art": "unerfüllbar", "order": "…", "expected_offer_id": null}
]
```

- `art`: `eindeutig`, `Zielkonflikt`, `Fallstrick` oder `unerfüllbar`. Die Auswertung bildet daraus eine Tabelle je Auftragsart.
- `expected_offer_id`: Soll, unabhängig vom Agenten berechnet nach den [Bewertungsregeln](agent.md#bewertungsregeln). `null` heißt „kein passendes Angebot“. Der Agent sieht das Soll nie.
- `equivalent_offer_ids` (optional): weitere Angebote, die nach dem Auftrag genauso richtig sind, etwa bei gleichem Gesamtpreis. Beispiel T09: PB-003-A3 und PB-012-A3 kosten beide 28,90 €. Jedes davon zählt als richtig.
- Fallstricke im Katalog: [fallstricke.md](fallstricke.md). Die sechs Demo-Aufträge in [demo/auftraege.json](../demo/auftraege.json) haben dasselbe Format. Sie wurden beim Entwickeln benutzt und gehören deshalb nicht in den Testsatz.
- Aufträge mit festem Aufpreis pro Werktag oder Bewertungsschritt laufen in jedem Modus über das Programm. Für den Modusvergleich diese Fälle als Programmauswahl kennzeichnen. [Bewertungsablauf](agent.md#entscheidungen)

Die Datei wird im Repo abgelegt und committet, bevor die erste Reihe startet. Unten heißt sie `testsatz.json`.

## Versuchsreihen

Die Laufzahlen gelten für 20 Aufträge, Variante B und 3 Wiederholungen. Die Dauer ist geschätzt, und zwar aus den Protokollen vom 12. bis 16.12.2026 (Apple M4, am Netzteil): Qwen braucht im Modus `code` etwa 35 bis 70 s je Lauf, in `model+code` etwa 95 bis 115 s und in `model` 170 bis 240 s. Llama braucht 25 bis 50 s, `gpt-4o-mini` etwa 10 s. Die Kosten für `gpt-4o-mini` beruhen auf rund 0,16 US-Cent je Lauf im Modus `code` (13.12.2026). In `model+code` kommt ein Entscheidungsaufruf mit dem ganzen Verlauf dazu. Deshalb werden höchstens 0,4 Cent je Lauf angesetzt.

| Reihe | Frage | Modelle | Variante | Modi | Läufe | Dauer | Kosten |
|---|---|---|---|---|---|---|---|
| **V1** | Modellvergleich (§ 2.4) | Qwen, `gpt-4o-mini` | B | `model+code` | 120 | Qwen ca. 1,8 h, gpt ca. 10 min | unter 0,25 $ |
| **V2** | Wer prüft die Vorgaben? | Qwen | B | `code`, `model+code`, `model` | 180, davon 60 aus V1 | zusätzlich ca. 4,5 h | 0 |
| **V3** | Rolle der Schnittstelle: A gegen B | Qwen | A (B aus V1) | `model+code` | 60 neu | ca. 1,8 h | 0 |
| **V4** | weitere Frage aus dem Katalog | Qwen | B | `model+code` | je Variante 3 × Teilmenge | je nach Teilmenge | 0 |

Pflicht sind 300 neue Läufe, davon 60 kostenpflichtige. Mit Qwen sind das rund 8 Stunden Rechenzeit, die sich über Nacht mit `caffeinate` erledigen lassen.

In `model+code` wählt das Modell ein Angebot. Das Programm prüft dessen Pflichtvorgaben und vergleicht die passenden Angebote. Findet es nach den erkannten Vorlieben ein besseres Angebot, korrigiert es die Wahl. Für den Modellvergleich zeigt die Auswertung die erste Wahl des Modells in der Spalte „Modellwahl richtig“, gelesen aus `attempts`. `evaluation` enthält den Angebotsvergleich und `result` das geprüfte Ergebnis. Im Modus `code` bestimmt das Programm die Rangfolge für jeden Auftrag. [Ablauf der Testreihen](agent.md#testreihen-für-person-5)

**Warum Qwen für V2.** Ein Modell genügt laut Professor, die Wahl ist zu begründen:
- Qwen kostet nichts und läuft lokal, Auftrag und Daten bleiben auf dem Rechner. Das passt zur KMU-Frage nach Kosten und Datenschutz (§ 1.4).
- In der Vorstudie lag Qwen in den Modellmodi bei 4 bis 5 von 5 Aufträgen, also nah am Programm, aber nicht fehlerfrei. Genau dort lässt sich zeigen, was die Prüfung im Code bringt.
- Llama rief in der Vorstudie nie selbst `get_offers` auf. In den Modellmodi läge es nahe 0, der Vergleich würde dann vor allem den fehlenden Abruf messen.

**Alle drei Modelle in V2?** Dagegen spricht nichts außer der Laufzeit. Mit Qwen, Llama und `gpt-4o-mini` in allen drei Modi sind es 540 Läufe statt 180:
- Qwen braucht davon rund 6 h, Llama rund 2,5 h und `gpt-4o-mini` rund 30 min.
- Die Kosten für `gpt-4o-mini` liegen bei höchstens 0,75 $.
- Das Ergebnis wird breiter. Zeigt Llama in den Modellmodi nahe 0, ist auch das eine belegbare Aussage für KMU: Ein kleines lokales Modell braucht die Prüfung im Code.
- Die Begründung für Qwen als Hauptmodell bleibt trotzdem stehen.

**V4: Vorschlag.** Der Katalog in § 2.4 nennt fünf Fragen:
- Form der Vorgaben
- Umfang des Angebots
- Manipulation
- Formulierung der Aufträge
- Kanalvergleich

Der kleinste Aufwand ist **Formulierung der Aufträge**: dieselben Aufträge umgangssprachlich oder auf Englisch, mit unverändertem Soll. Code und Daten bleiben dabei gleich. **Manipulation** wäre die aussagekräftigere Wahl für Händler: Ein Angebotstext enthält eine versteckte Anweisung. Dafür braucht es eine eigene Katalogdatei über `CATALOG_PATH`, Atlas bleibt unberührt. Welche Frage es wird, entscheidet das Team.

Die Teilmenge wird vor dem ersten Lauf festgelegt und im Bericht genannt. Vorschlag: zwei Aufträge je Auftragsart, also 8 Aufträge und 24 Läufe je Variante.

## Befehle

Vorher in jedem Terminal:

```sh
export CATALOG_SOURCE=json LLM_TEMPERATURE=0 LLM_SEED=7
OLLAMA_CONTEXT_LENGTH=16384 OLLAMA_KEEP_ALIVE=60m ollama serve     # eigenes Terminal
.venv/bin/python scripts/demo_check.py                              # muss „Bereit“ melden
git rev-parse --short HEAD                                          # Commit notieren
```

`caffeinate -i` verhindert unter macOS den Ruhezustand während einer Reihe. Ohne den Befehl lag ein Lauf am 16.12. zehn Minuten still. Die Dauer im Protokoll zählt die Schlafzeit nicht mit.

```sh
# V1 und V2, Qwen (lokal, kostenlos)
caffeinate -i .venv/bin/python agent.py --orders testsatz.json --repeat 3 --variant B --mode model+code --model qwen3.5:9b --runs-dir laeufe/v1/qwen
caffeinate -i .venv/bin/python agent.py --orders testsatz.json --repeat 3 --variant B --mode code       --model qwen3.5:9b --runs-dir laeufe/v2/qwen-code
caffeinate -i .venv/bin/python agent.py --orders testsatz.json --repeat 3 --variant B --mode model      --model qwen3.5:9b --runs-dir laeufe/v2/qwen-model

# V3, Variante A
caffeinate -i .venv/bin/python agent.py --orders testsatz.json --repeat 3 --variant A --mode model+code --model qwen3.5:9b --runs-dir laeufe/v3/qwen-A

# optional: Llama, Modi wie oben
caffeinate -i .venv/bin/python agent.py --orders testsatz.json --repeat 3 --variant B --mode model+code --model llama3.1:8b --runs-dir laeufe/v1/llama
```

**Nur nach Freigabe**, kostenpflichtig. Der Schlüssel wird im Terminal eingegeben und landet weder im Verlauf noch im Repo:

```sh
read -s LLM_API_KEY; export LLM_API_KEY
LLM_BASE_URL=https://api.openai.com/v1 LLM_REASONING_EFFORT= \
  .venv/bin/python agent.py --orders testsatz.json --repeat 3 --variant B --mode model+code --model gpt-4o-mini --runs-dir laeufe/v1/gpt-4o-mini
```

Erst einen einzelnen Auftrag laufen lassen und dessen Token in `llm_calls` des Protokolls prüfen. Daraus ergeben sich die tatsächlichen Kosten.

## Auswertung

```sh
.venv/bin/python scripts/auswertung.py laeufe/v1/*/*.json --orders testsatz.json                # V1
.venv/bin/python scripts/auswertung.py laeufe/v1/qwen/*.json laeufe/v2/*/*.json --orders testsatz.json   # V2
.venv/bin/python scripts/auswertung.py laeufe/v1/qwen/*.json laeufe/v3/*/*.json --orders testsatz.json   # V3
```

Je Reihe entstehen drei Tabellen:
- nach Modell, Temperatur, Datenquelle, Variante und Modus
- je Auftragsart
- je Auftrag mit der Spalte „Ergebnisse“

Die Spalte „Daten“ muss in einer Tabelle überall gleich sein, sonst sind Läufe mit verschiedenem Katalog gemischt. Fehler werden im Protokoll nachgelesen (`attempts`, `tool_calls`, `answer.rejected`) und nach den Fehlerarten aus § 2.4 eingeordnet:
- falsches Tool
- erfundene Werte
- übersehene Versandkosten
- nicht erkannte Unerfüllbarkeit
- falsche Zahlen in der Begründung

## Stand der Läufe

| Reihe | Stand |
|---|---|
| Vorstudie 12. bis 15.12. (5 Demo-Aufträge, alter Katalog, alte Händlernamen) | 241 Protokolle, Ergebnisse in [agent.md](agent.md#ergebnisse). Nicht Teil von V1 bis V4 |
| Probeläufe 16.12. (neuer Katalog, Demo-Aufträge) | siehe [agent.md](agent.md#weitere-prüfungen) |
| V1 bis V4 | offen, wartet auf den Testsatz |
