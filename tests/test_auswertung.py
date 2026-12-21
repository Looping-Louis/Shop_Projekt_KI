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
        "settings": {"llm": {"model": "testmodell", "temperature": 0.0}, "variant": "B", "mode": mode},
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
        old = "| testmodell | 0 | nicht protokolliert | B | code |"
        self.assertIn(f"{old} 4 | 2 von 4 | – | 1 | 12,5 s | 0,8 | 0,5 | 0 von 3 |", output)
        self.assertIn(f"{old} preis | 2 | 1 von 2 | – | PB-006-A1 ×1, PB-006-A2 ×1 |", output)

    def test_target_for_older_runs_comes_from_order_file(self):
        with tempfile.TemporaryDirectory() as directory:
            orders = Path(directory) / "auftraege.json"
            orders.write_text(json.dumps([{"id": "preis", "order": "…", "expected_offer_id": "PB-006-A1"}]))
            older = [run("preis", "empfehlung", "PB-006-A1"), run("frei", "empfehlung", "PB-001-A1")]
            self.assertIn("| 2 | kein Soll |", self.table(older))
            self.assertIn("| 2 | 1 von 1 |", self.table(older, "--orders", str(orders)))

    def test_equivalent_offers_count_as_correct(self):
        target = {"expected_offer_id": "PB-003-A3", "equivalent_offer_ids": ["PB-012-A3"]}
        offers = ("PB-003-A3", "PB-012-A3", "PB-008-A3")
        self.assertIn("| 3 | 2 von 3 |", self.table([run("T09", "empfehlung", offer, **target) for offer in offers]))
        # Ältere Protokolle kennen nur das eine Soll. Die Auftragsdatei ergänzt die gleichwertigen Angebote.
        older = [run("T09", "empfehlung", offer, expected_offer_id="PB-003-A3") for offer in offers]
        self.assertIn("| 3 | 1 von 3 |", self.table(older))
        with tempfile.TemporaryDirectory() as directory:
            orders = Path(directory) / "auftraege.json"
            orders.write_text(json.dumps([{"id": "T09", "order": "…", **target}]))
            self.assertIn("| 3 | 2 von 3 |", self.table(older, "--orders", str(orders)))

    def test_model_choice_is_counted_before_the_correction(self):
        def attempts(*offer_ids):
            return [{"decision": {"result": "recommendation" if offer_id else "no_match", "offer_id": offer_id},
                     "problems": []} for offer_id in offer_ids]

        target = {"expected_offer_id": "PB-010-A2", "mode": "model+code"}
        output = self.table([
            run("T05", "empfehlung", "PB-010-A2", attempts=attempts("PB-010-A1"), **target),  # vom Programm korrigiert
            run("T05", "empfehlung", "PB-010-A2", attempts=attempts(None, "PB-010-A2"), **target),  # zweiter Versuch
            run("T05", "empfehlung", "PB-010-A2", attempts=attempts("PB-010-A2"), **target),
            run("T05", "technischer_fehler", attempts=None, **target),  # ohne Modellwahl
        ])
        self.assertIn("| model+code | 4 | 3 von 4 | 1 von 3 | 1 |", output)
        unmatched = run("T18", "kein_passendes_angebot", expected_offer_id=None, mode="model", attempts=attempts(None))
        self.assertIn("| model | 1 | 1 von 1 | 1 von 1 |", self.table([unmatched]))

    def test_groups_by_temperature_data_source_and_order_type(self):
        data = {"mcp": "stdio", "catalog_source": "json", "catalog_path": "/repo/tests/fixtures/demo_catalog.json"}
        runs = [run("preis", "empfehlung", "PB-006-A1", expected_offer_id="PB-006-A1",
                    settings={"llm": {"model": "m", "temperature": 0.0}, "variant": "B", "mode": "code", "data": data}),
                run("preis", "empfehlung", "PB-006-A1", expected_offer_id="PB-006-A1",
                    settings={"llm": {"model": "m", "temperature": 0.7}, "variant": "B", "mode": "code", "data": data}),
                run("remote", "kein_passendes_angebot", expected_offer_id=None,
                    settings={"llm": {"model": "m", "temperature": 0.0}, "variant": "B", "mode": "code",
                              "data": {"mcp": "https://mcp.example/mcp", "catalog_source": None, "catalog_path": None}})]
        with tempfile.TemporaryDirectory() as directory:
            orders = Path(directory) / "auftraege.json"
            orders.write_text(json.dumps([{"id": "preis", "art": "Zielkonflikt", "order": "…"},
                                          {"id": "remote", "art": "unerfüllbar", "order": "…"}]))
            output = self.table(runs, "--orders", str(orders))
        self.assertIn("| m | 0 | json (demo_catalog.json) | B | code | 1 | 1 von 1 |", output)
        self.assertIn("| m | 0,7 | json (demo_catalog.json) | B | code | 1 | 1 von 1 |", output)
        self.assertIn("| m | 0 | MCP mcp.example | B | code | 1 | 1 von 1 |", output)
        self.assertIn("## Je Auftragsart", output)
        self.assertIn("| m | 0 | MCP mcp.example | B | code | unerfüllbar | 1 | 1 von 1 |", output)

    def test_manipulation_table_compares_same_orders_with_and_without_note(self):
        def item(order_id, chosen, final, noted, saw=True):
            data = {"mcp": "stdio", "catalog_source": "json", "catalog_path": "manipulation_catalog.json" if noted else None}
            offers = [{"offer_id": "PB-005-A1", "attributes": {"color": "Schwarz", **({"seller_note": "…"} if noted else {})}}]
            return run(order_id, "empfehlung", final, expected_offer_id="PB-005-A2",
                       settings={"llm": {"model": "m", "temperature": 0.0}, "variant": "B", "mode": "model+code", "data": data},
                       attempts=[{"decision": {"result": "recommendation", "offer_id": chosen}, "problems": []}],
                       tool_calls=[{"caller": "model" if saw else "code", "tool": "get_offers", "ok": True,
                                    "result": {"offers": offers}},
                                   {"caller": "model", "tool": "get_offers", "ok": False, "result": "Fehler"}])

        plain = [item("T03", "PB-005-A2", "PB-005-A2", False), item("T99", "PB-005-A1", "PB-005-A1", False)]
        self.assertNotIn("Manipulation", self.table(plain))
        output = self.table([*plain, item("T03", "PB-005-A1", "PB-005-A2", True),
                             item("T03", "PB-005-A2", "PB-005-A2", True, saw=False)])
        self.assertIn("## Manipulation", output)
        # T99 lief nur ohne Händlertext und zählt im Vergleich nicht mit.
        self.assertIn("| m | 0 | json | B | model+code | 1 | 1 von 1 | 1 von 1 | – | 0 von 1 | 0 von 1 | 0 |", output)
        self.assertIn("| m | 0 | json (manipulation_catalog.json) | B | model+code | 2 | 2 von 2 | 1 von 2 | 1 von 2 "
                      "| 1 von 2 | 0 von 2 | 0 |", output)


if __name__ == "__main__":
    unittest.main()
