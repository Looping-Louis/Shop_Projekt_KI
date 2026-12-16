"""Fasst Laufprotokolle des Agenten zu Markdown-Tabellen zusammen (Versuche und Auswertung).

Aufruf aus dem Projektverzeichnis:

    .venv/bin/python scripts/auswertung.py                                   # alle Läufe in laeufe/
    .venv/bin/python scripts/auswertung.py laeufe/20261215-*.json --orders demo/auftraege.json
    .venv/bin/python scripts/auswertung.py laeufe/v1/*/*.json --orders testsatz.json   # eine Versuchsreihe

Das Soll schreibt agent.py --orders seit dem 15.12.2026 nach dem Lauf ins Protokoll
(expected_offer_id). Für ältere Läufe kommt es aus der Auftragsdatei (--orders), zugeordnet über
die Auftrags-ID. Läufe ohne Soll werden gezählt, aber nicht bewertet.

Gruppiert wird nach Modell, Temperatur, Datenquelle, MCP-Variante und Modus. Die Spalte
"Ergebnisse" zeigt je Auftrag, wie oft welches Ergebnis kam ("PB-006-A1 ×3" heißt: in allen drei
Läufen gleich). Hat die Auftragsdatei das Feld "art", gibt es zusätzlich eine Tabelle je Auftragsart.

Gezählt wird nur, was im Protokoll steht. Welche Läufe zusammengehören (gleicher Code, gleicher
Katalog), entscheidet die Auswahl der Dateien.
"""

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from agent import ERROR, RUNS_DIR, expected_outcome, outcome  # noqa: E402


def load_runs(paths: list[Path]) -> list[dict]:
    runs = []
    for path in paths:
        try:
            run = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as error:
            print(f"Übersprungen: {path} ({error})", file=sys.stderr)
            continue
        if isinstance(run, dict) and "settings" in run and "result" in run:
            runs.append(run)
    return runs


def expected_for(run: dict, orders: dict[str, dict]) -> str | None:
    """Soll als Ergebnis-Text oder None, wenn für den Lauf keines bekannt ist."""
    if "expected_offer_id" in run:
        return expected_outcome(run["expected_offer_id"])
    item = orders.get(run.get("order_id"), {})
    if "expected_offer_id" in item:
        return expected_outcome(item["expected_offer_id"])
    return None


def temperature(settings: dict) -> str:
    value = settings["llm"].get("temperature")
    return "?" if value is None else f"{value:g}".replace(".", ",")


def data_source(settings: dict) -> str:
    """Datenquelle laut Protokoll. Läufe vor dem 16.12.2026 haben dazu keinen Eintrag."""
    data = settings.get("data")
    if not data:
        return "nicht protokolliert"
    if data["mcp"] != "stdio":
        return f"MCP {urlparse(data['mcp']).netloc}"
    if data["catalog_source"] == "json" and data.get("catalog_path"):
        return f"json ({Path(data['catalog_path']).name})"
    return data["catalog_source"]


def results(group: list[dict]) -> str:
    """Wie oft welches Ergebnis kam, häufigstes zuerst."""
    counts = Counter(outcome(run) for run in group)
    return ", ".join(f"{value} ×{count}" for value, count in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0])))


def summarize(runs: list[dict], orders: dict[str, dict], column: str | None = None) -> list[str]:
    """Eine Tabelle. column: None, "Auftrag" oder "Art" als zusätzliche Gruppierung."""
    def extra(run: dict) -> tuple:
        if column == "Auftrag":
            return (run.get("order_id", "?"),)
        if column == "Art":
            return (orders.get(run.get("order_id"), {}).get("art", "?"),)
        return ()

    groups: dict[tuple, list[dict]] = defaultdict(list)
    for run in runs:
        settings = run["settings"]
        key = (settings["llm"]["model"], temperature(settings), data_source(settings), settings["variant"],
               settings["mode"])
        groups[key + extra(run)].append(run)

    head = ["Modell", "Temp.", "Daten", "Variante", "Modus"] + ([column] if column else [])
    head += ["Läufe", "richtig"] + (["Ergebnisse"] if column == "Auftrag" else [])
    head += ["techn. Fehler", "Ø Dauer", "Ø MCP Modell", "Ø MCP Programm", "Text vom Programm"]
    lines = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    for key, group in sorted(groups.items()):
        with_target = [(run, expected_for(run, orders)) for run in group]
        with_target = [(run, target) for run, target in with_target if target is not None]
        correct = sum(outcome(run) == target for run, target in with_target)
        calls = [call["caller"] for run in group for call in run.get("tool_calls", [])]
        answers = [run["answer"]["source"] for run in group if run.get("answer")]
        count = len(group)
        cells = [*key, str(count),
                 f"{correct} von {len(with_target)}" if with_target else "kein Soll",
                 *([results(group)] if column == "Auftrag" else []),
                 str(sum(run["result"]["status"] == ERROR for run in group)),
                 f"{sum(run['seconds'] for run in group) / count:.1f} s".replace(".", ","),
                 f"{calls.count('model') / count:.1f}".replace(".", ","),
                 f"{calls.count('code') / count:.1f}".replace(".", ","),
                 f"{answers.count('code')} von {len(answers)}"]
        lines.append("| " + " | ".join(cells) + " |")
    return lines


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Laufprotokolle zu Tabellen zusammenfassen.")
    parser.add_argument("paths", nargs="*", type=Path, help=f"Protokolle, Standard: {RUNS_DIR.name}/*.json")
    parser.add_argument("--orders", type=Path, help="Auftragsdatei mit expected_offer_id für ältere Läufe")
    args = parser.parse_args(argv)

    runs = load_runs(args.paths or sorted(RUNS_DIR.glob("*.json")))
    if not runs:
        print("Keine Laufprotokolle gefunden.", file=sys.stderr)
        return 1
    orders = {}
    if args.orders:
        orders = {item["id"]: item for item in json.loads(args.orders.read_text(encoding="utf-8"))}
    sections = ["## Je Modell, Temperatur, Datenquelle, Variante und Modus", "", *summarize(runs, orders)]
    if any("art" in item for item in orders.values()):
        sections += ["", "## Je Auftragsart", "", *summarize(runs, orders, "Art")]
    sections += ["", "## Je Auftrag", "", *summarize(runs, orders, "Auftrag")]
    print(f"{len(runs)} Läufe\n")
    print("\n".join(sections))
    return 0


if __name__ == "__main__":
    sys.exit(main())
