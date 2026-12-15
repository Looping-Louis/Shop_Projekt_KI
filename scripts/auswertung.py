"""Fasst Laufprotokolle des Agenten zu Markdown-Tabellen zusammen (Versuche und Auswertung).

Aufruf aus dem Projektverzeichnis:

    .venv/bin/python scripts/auswertung.py                                   # alle Läufe in laeufe/
    .venv/bin/python scripts/auswertung.py laeufe/20261215-*.json --orders demo/auftraege.json

Das Soll schreibt agent.py --orders seit dem 15.12.2026 nach dem Lauf ins Protokoll
(expected_offer_id). Für ältere Läufe kommt es aus der Auftragsdatei (--orders), zugeordnet über
die Auftrags-ID. Läufe ohne Soll werden gezählt, aber nicht bewertet.

Gezählt wird nur, was im Protokoll steht. Welche Läufe zusammengehören (gleicher Code, gleicher
Katalog), entscheidet die Auswahl der Dateien.
"""

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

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


def expected_for(run: dict, orders: dict[str, str | None]) -> str | None:
    """Soll als Ergebnis-Text oder None, wenn für den Lauf keines bekannt ist."""
    if "expected_offer_id" in run:
        return expected_outcome(run["expected_offer_id"])
    if run.get("order_id") in orders:
        return expected_outcome(orders[run["order_id"]])
    return None


def summarize(runs: list[dict], orders: dict[str, str | None], by_order: bool) -> list[str]:
    groups: dict[tuple, list[dict]] = defaultdict(list)
    for run in runs:
        settings = run["settings"]
        key = (settings["llm"]["model"], settings["variant"], settings["mode"])
        groups[key + ((run.get("order_id", "?"),) if by_order else ())].append(run)

    head = ["Modell", "Variante", "Modus"] + (["Auftrag"] if by_order else [])
    head += ["Läufe", "richtig", "techn. Fehler", "Ø Dauer", "Ø MCP Modell", "Ø MCP Programm", "Text vom Programm"]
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
        orders = {item["id"]: item.get("expected_offer_id")
                  for item in json.loads(args.orders.read_text(encoding="utf-8")) if "expected_offer_id" in item}
    print(f"{len(runs)} Läufe\n")
    print("\n".join(["## Je Modell, Variante und Modus", "", *summarize(runs, orders, by_order=False),
                     "", "## Je Auftrag", "", *summarize(runs, orders, by_order=True)]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
