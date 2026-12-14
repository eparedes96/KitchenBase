"""Extraction modes (D-071): choice per source, separate folders, mode stored per recipe."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from cosecha import etapas, modos, rehacer, secciones


class ModeChoiceTest(unittest.TestCase):
    def test_default_is_actual(self):
        self.assertEqual(modos.mode_for("themealdb", {}), "actual")

    def test_source_setting_beats_default_and_run_beats_both(self):
        settings = {"default_mode": "actual", "extraction_modes": {"recetas-cocina": "jueces"}}
        self.assertEqual(modos.mode_for("recetas-cocina", settings), "jueces")
        self.assertEqual(modos.mode_for("themealdb", settings), "actual")
        self.assertEqual(modos.mode_for("recetas-cocina", settings, "actual"), "actual")

    def test_unknown_mode_is_refused(self):
        with self.assertRaises(modos.ModeError):
            modos.mode_for("x", {"default_mode": "magia"})

    def test_actual_has_no_judge_and_no_evaluator(self):
        out = modos.mode_settings({"judge_model": "gemma4:12b"}, "actual")
        self.assertNotIn("judge_model", out)
        self.assertFalse(out["cut_evaluator"])
        self.assertEqual(out["extraction_mode"], "actual")

    def test_jueces_needs_a_judge_model_and_keeps_the_original_settings_untouched(self):
        with self.assertRaises(modos.ModeError):
            modos.mode_settings({}, "jueces")
        original = {"judge_model": "gemma4:12b"}
        out = modos.mode_settings(original, "jueces")
        self.assertTrue(out["cut_evaluator"])
        self.assertEqual(out["judge_model"], "gemma4:12b")
        self.assertEqual(original, {"judge_model": "gemma4:12b"})

    def test_folders_and_notebooks_are_separate(self):
        self.assertEqual(modos.prefix("actual"), "")
        self.assertEqual(modos.prefix("jueces"), "modos/jueces/")
        self.assertEqual(modos.state_id("actual", "recetas-cocina"), "recetas-cocina")
        self.assertEqual(modos.state_id("jueces", "recetas-cocina"), "jueces__recetas-cocina")


class ModeBehaviourTest(unittest.TestCase):
    """Same recipe text, the models disagree on one cut: 'actual' sends it to the box,
    'jueces' lets the judge decide."""
    TEXT = "200 gramos de arroz cocido tomates frescos"

    def asker(self, schema, prompt, settings, model=None):  # signature as pinche.ask
        raise AssertionError("not used")

    def _run(self, settings):
        calls = []

        def fake(tokens, part, s, asker, rule):
            asked = [i for i in range(1, len(tokens)) if tokens[i][0] == "tomates"]
            return asked, {"qwen3.5:9b": set(asked), "qwen3.5:4b": set()}

        def judge(tokens, part, model, s, asker, disputed, width=None):
            calls.append(model)
            return set(disputed), None
        with mock.patch.object(secciones, "ask_models", fake), mock.patch.object(secciones, "_mark", judge):
            result = secciones.split_glued_ingredients(self.TEXT, settings, None)
        return result, calls

    def test_actual_sends_disputes_to_the_box(self):
        result, calls = self._run(modos.mode_settings({"judge_model": "gemma4:12b"}, "actual"))
        self.assertIsNone(result["groups"])
        self.assertEqual(calls, [])

    def test_jueces_asks_the_judge(self):
        result, calls = self._run(modos.mode_settings({"judge_model": "gemma4:12b"}, "jueces"))
        self.assertEqual(calls, ["gemma4:12b"])
        self.assertIsNotNone(result["groups"])


class ModeStorageTest(unittest.TestCase):
    def test_rebuild_reads_and_writes_the_mode_folders_and_records_the_mode(self):
        meal = {"idMeal": "7", "strMeal": "Sopa", "strIngredient1": "Onion", "strMeasure1": "1/2", "strIngredient2": "Water", "strMeasure2": "1 cup",
                "strInstructions": "1. Boil the onion."}

        def parser(line, settings=None):
            return {"pred": {"quantity": 0.5, "unit": "unidad", "name": "cebolla", "note": None},
                    "source": "modelo", "problems": []}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            (root / "config").mkdir()
            (root / "config/fuentes.json").write_text('{"sources": []}', "utf-8")
            (root / "entrada/themealdb").mkdir(parents=True)
            (root / "entrada/themealdb/7.json").write_text(json.dumps({"meals": [meal]}), "utf-8")
            base = "modos/jueces/bandeja/20261214-100000/themealdb"
            (root / base).mkdir(parents=True)
            (root / base / "7.json").write_text("{}", "utf-8")
            (root / "bandeja/20261214-100000/themealdb").mkdir(parents=True)
            (root / "bandeja/20261214-100000/themealdb/7.json").write_text("untouched", "utf-8")
            settings = modos.mode_settings({"judge_model": "gemma4:12b"}, "jueces")
            with mock.patch("cosecha.guard.ROOT", root):
                archived, summary = rehacer.rebuild("20261214-100000", settings, line_parser=parser)
            self.assertEqual(summary["themealdb"]["recipes"], 1, summary)
            new = json.loads((root / base / "7.json").read_text("utf-8"))
            self.assertEqual(new["harvest"]["extraction_mode"], "jueces")
            self.assertTrue(archived.startswith("modos/jueces/archivo/"))
            self.assertEqual((root / "bandeja/20261214-100000/themealdb/7.json").read_text("utf-8"),
                             "untouched")

    def test_stage_record_names_the_mode(self):
        raw = {"item_id": "1", "title": "Sopa", "ingredients": ["2 huevos"], "steps": ["Cocer."]}
        out = etapas.prepare(raw, "themealdb", {"extraction_mode": "jueces"})
        self.assertEqual(out["record"]["mode"], "jueces")


if __name__ == "__main__":
    unittest.main()
