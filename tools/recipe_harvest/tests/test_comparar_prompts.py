"""Offline checks of the prompt comparison (no Ollama): a fake model answers from the exam."""
import json
import unittest

from examen import comparar_prompts as cp
from examen.variantes_prompt import VARIANTS

ROW = {"id": 1, "raw": "4 Clavo de olor",
       "expected": {"quantity": 4, "unit": "unidad", "name": "clavo de olor"}}


class CompararTest(unittest.TestCase):
    def test_variants_keep_line_and_add_hint(self):
        for make in VARIANTS.values():
            self.assertIn("Line: <<<4 Clavo de olor>>>", make("4 Clavo de olor"))
        self.assertIn("Numbers written in the line: 4", VARIANTS["hint"]("4 Clavo de olor"))

    def test_verdicts(self):
        good = lambda raw, **kw: {"quantity": 4, "unit": "unidad", "name": "clavo de olor", "note": "", "optional": False}
        wrong_name = lambda raw, **kw: {"quantity": 4, "unit": "unidad", "name": "pimienta", "note": "", "optional": False}
        changed = lambda raw, **kw: {"quantity": 1, "unit": "unidad", "name": "clavo de olor", "note": "", "optional": False}
        self.assertEqual(cp.run_line(ROW, "base", "m", good)[0], "buena")
        self.assertEqual(cp.run_line(ROW, "base", "m", wrong_name)[0], "mala-muda")
        self.assertEqual(cp.run_line(ROW, "base", "m", changed)[0], "duda")

    def test_code_fix_turns_a_changed_number_into_the_written_one(self):
        changed = lambda raw, **kw: {"quantity": 1, "unit": "unidad", "name": "clavo de olor", "note": "", "optional": False}
        self.assertEqual(cp.run_line(ROW, "base", "m", changed)[0], "duda")
        self.assertEqual(cp.run_line(ROW, "base", "m", changed, with_code=True)[0], "buena")


if __name__ == "__main__":
    unittest.main()
