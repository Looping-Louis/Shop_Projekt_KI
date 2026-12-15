"""Tests für scripts/auswertung.py mit künstlichen Laufprotokollen."""

import contextlib
import importlib.util
import io
import json
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("auswertung", ROOT / "scripts" / "auswertung.py")
auswertung = importlib.util.module_from_spec(spec)
spec.loader.exec_module(auswertung)


def run(order_id, status, offer_id=None, mode="code", seconds=10.0, callers=("model", "code"), **extra):
    return {
        "order_id": order_id, "seconds": seconds,
        "settings": {"llm": {"model": "testmodell"}, "variant": "B", "mode": mode},
        "result": {"status": status, "offer": {"offer_id": offer_id} if offer_id else None},
        "tool_calls": [{"caller": caller} for caller in callers],
        "answer": None if status == "technischer_fehler" else {"source": "model"},
        **extra,
    }


class AuswertungTest(unittest.TestCase):
    def table(self, runs, *arguments):
        with tempfile.TemporaryDirectory() as directory:
            paths = []
            for number, item in enumerate(runs):
                path = Path(directory) / f"{number}.json"
                path.write_text(json.dumps(item), encoding="utf-8")
                paths.append(str(path))
            (Path(directory) / "kaputt.json").write_text("{", encoding="utf-8")
            output = io.StringIO()
            with contextlib.redirect_stdout(output), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(auswertung.main([*paths, str(Path(directory) / "kaputt.json"), *arguments]), 0)
        return output.getvalue()

    def test_counts_correct_runs_errors_and_callers(self):
        output = self.table([
            run("preis", "empfehlung", "PB-006-A1", expected_offer_id="PB-006-A1"),
            run("preis", "empfehlung", "PB-006-A2", expected_offer_id="PB-006-A1", seconds=20.0),
            run("unerfuellbar", "kein_passendes_angebot", expected_offer_id=None, callers=("model",)),
            run("unerfuellbar", "technischer_fehler", expected_offer_id=None, callers=()),
        ])
        self.assertIn("4 Läufe", output)
        self.assertIn("| testmodell | B | code | 4 | 2 von 4 | 1 | 12,5 s | 0,8 | 0,5 | 0 von 3 |", output)
        self.assertIn("| testmodell | B | code | preis | 2 | 1 von 2 |", output)

    def test_target_for_older_runs_comes_from_order_file(self):
        with tempfile.TemporaryDirectory() as directory:
            orders = Path(directory) / "auftraege.json"
            orders.write_text(json.dumps([{"id": "preis", "order": "…", "expected_offer_id": "PB-006-A1"}]))
            older = [run("preis", "empfehlung", "PB-006-A1"), run("frei", "empfehlung", "PB-001-A1")]
            self.assertIn("| 2 | kein Soll |", self.table(older))
            self.assertIn("| 2 | 1 von 1 |", self.table(older, "--orders", str(orders)))


if __name__ == "__main__":
    unittest.main()
