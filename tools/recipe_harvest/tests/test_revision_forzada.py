"""Enrique's own corrections of lines that parsed fine and of the steps (D-077)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from cosecha import revision  # noqa: E402


def make_final():
    def line(order, raw, parsed_by="reglas"):
        return {"sort_order": order, "raw_text": raw, "quantity": 1.0, "unit": "unidad", "name": "x",
                "optional": False, "resolution": {"status": "ok", "notes": None, "parsed_by": parsed_by}}
    return {
        "recipe": {"title": "Arroz mixto"},
        "ingredients": [line(1, "4 tazas de arroz extra largo"), line(2, "Sal al gusto", "modelo"), line(3, "Pimenton rojo y verde")],
        "steps": [{"step_number": 1, "instruction": "uno y dos", "rewritten": False}],
        "quality": {"review_status": "draft", "flags": ["has_doubts"]},
        "harvest": {"lines": {"reglas": 2, "modelo": 1, "patron": 0, "dudas": 1}},
    }


def entries(*items):
    index = {}
    for e in items:
        assert revision.check_entry(e) == [], revision.check_entry(e)
        index.setdefault(revision.key(e["source"], e["title"], e.get("raw_text")), []).append(e)
    return index


BASE = {"source": "recetas-com", "title": "Arroz mixto", "reason": "Enrique test", "by": "enrique"}


class ForcedTests(unittest.TestCase):
    def test_force_fixes_a_line_that_was_not_a_doubt_and_steps_are_replaced(self):
        corr = entries(
            {**BASE, "raw_text": "4 tazas de arroz extra largo", "action": "fix", "force": True,
             "items": [{"quantity": 4, "unit": "taza", "name": "arroz largo", "note": None}]},
            {**BASE, "raw_text": None, "action": "steps", "problem": "steps edited by review",
             "steps": ["Uno.", "Dos."]},
        )
        doubts = [{"sort_order": 3, "raw_text": "Pimenton rojo y verde", "problems": ["two foods on one line"]}]
        final, kept = revision.apply(make_final(), doubts, corr, "recetas-com")
        first = final["ingredients"][0]
        self.assertEqual((first["name"], first["unit"], first["quantity"]), ("arroz largo", "taza", 4.0))
        self.assertEqual(first["resolution"]["reviewed"]["by"], "enrique")
        self.assertEqual([s["instruction"] for s in final["steps"]], ["Uno.", "Dos."])
        self.assertEqual([s["step_number"] for s in final["steps"]], [1, 2])
        self.assertEqual(final["harvest"]["lines"]["reglas"], 1)
        self.assertEqual(kept, doubts)
        self.assertIn("reviewed_by_claude", final["quality"]["flags"])

    def test_without_force_a_correction_does_not_touch_a_good_line(self):
        corr = entries({**BASE, "raw_text": "Sal al gusto", "action": "fix",
                        "items": [{"quantity": None, "unit": None, "name": "sal", "note": None}]})
        final, _ = revision.apply(make_final(), [], corr, "recetas-com")
        self.assertEqual(final["ingredients"][1]["name"], "x")

    def test_force_drop_and_split_renumber_the_lines(self):
        corr = entries(
            {**BASE, "raw_text": "Sal al gusto", "action": "drop", "force": True},
            {**BASE, "raw_text": "Pimenton rojo y verde", "action": "fix", "force": True,
             "items": [{"quantity": None, "unit": None, "name": "pimiento rojo", "note": None},
                       {"quantity": None, "unit": None, "name": "pimiento verde", "note": None}]},
        )
        final, _ = revision.apply(make_final(), [], corr, "recetas-com")
        self.assertEqual([i["name"] for i in final["ingredients"]], ["x", "pimiento rojo", "pimiento verde"])
        self.assertEqual([i["sort_order"] for i in final["ingredients"]], [1, 2, 3])

    def test_bad_entries_are_refused(self):
        self.assertTrue(revision.check_entry({**BASE, "raw_text": None, "action": "steps", "problem": "x", "steps": []}))
        self.assertTrue(revision.check_entry({**BASE, "raw_text": None, "action": "ok", "problem": "x", "force": True}))


if __name__ == "__main__":
    unittest.main()
