"""Offline checks for the second opinion, sampling, run size cap and model pinning."""
import unittest
from unittest import mock

from cosecha import modelos, troceo
from cosecha.ejecutar import requested_size
from cosecha.medidas import parse_minutes, parse_servings, to_base
from cosecha.muestra import pick_sample
from cosecha.reglas import parse

SETTINGS = {"ollama_url": "http://127.0.0.1:11434", "model": "big", "second_model": "small",
            "allowed_domains": [], "model_digests": {"big": "d1", "small": "d2"}}


class AgreeTest(unittest.TestCase):
    def test_same_answer(self):
        a = {"quantity": 2, "unit": "diente", "name": "ajo"}
        self.assertTrue(troceo.agree(a, {"quantity": 2.0, "unit": "diente", "name": "Ajo"}))

    def test_different_quantity_unit_or_name(self):
        a = {"quantity": 2, "unit": "cucharada", "name": "harina"}
        self.assertFalse(troceo.agree(a, {"quantity": 0.5, "unit": "cucharada", "name": "harina"}))
        self.assertFalse(troceo.agree(a, {"quantity": 2, "unit": "unidad", "name": "harina"}))
        self.assertFalse(troceo.agree(a, {"quantity": 2, "unit": "cucharada", "name": "azúcar"}))
        self.assertFalse(troceo.agree(a, {"quantity": None, "unit": None, "name": "harina"}))


class ParseLineTest(unittest.TestCase):
    def test_rules_first(self):
        with mock.patch.object(troceo, "ask") as ask:
            out = troceo.parse_line("250 g de harina", settings=SETTINGS)
        self.assertEqual(out["source"], "reglas")
        ask.assert_not_called()

    def test_disagreement_goes_to_doubts(self):
        answers = {"big": {"quantity": 2, "unit": "unidad", "name": "huevo", "note": "", "optional": False},
                   "small": {"quantity": 2, "unit": "unidad", "name": "yema", "note": "", "optional": False}}
        with mock.patch.object(troceo, "ask", side_effect=lambda raw, model, settings: dict(answers[model])):
            out = troceo.parse_line("2 large eggs", settings=SETTINGS)
        self.assertEqual(out["source"], "dudas")

    def test_invalid_second_answer_settled_by_rules(self):
        # D-066: the second model invents a unit the line does not show; the rules read the
        # same amount and unit as the main model, so the main answer is kept.
        answers = {"big": {"quantity": 2, "unit": "unidad", "name": "mazorca", "note": "", "optional": False},
                   "small": {"quantity": 2, "unit": "mililitro", "name": "mazorca", "note": "", "optional": False}}
        with mock.patch.object(troceo, "ask", side_effect=lambda raw, model, settings: dict(answers[model])):
            out = troceo.parse_line("2 mazorcas", settings=SETTINGS)
        self.assertEqual(out["source"], "modelo")
        self.assertEqual(out["pred"]["name"], "mazorca")
        # a bare number above 12 may be grams the source forgot: still a doubt
        answers = {"big": {"quantity": 200, "unit": "unidad", "name": "espárrago", "note": "", "optional": False},
                   "small": {"quantity": 200, "unit": "gramo", "name": "espárrago", "note": "", "optional": False}}
        with mock.patch.object(troceo, "ask", side_effect=lambda raw, model, settings: dict(answers[model])):
            out = troceo.parse_line("200 Espárragos", settings=SETTINGS)
        self.assertEqual(out["source"], "dudas")

    def test_describing_word_moved_to_note_still_agrees(self):
        self.assertTrue(troceo.agree({"quantity": 1, "unit": "unidad", "name": "cebolla larga"},
                                     {"quantity": 1, "unit": "unidad", "name": "cebolla"}))
        self.assertFalse(troceo.agree({"quantity": 1, "unit": "unidad", "name": "cebolla"},
                                      {"quantity": 1, "unit": "unidad", "name": "cebolla larga"}))
        self.assertFalse(troceo.agree({"quantity": 1, "unit": "chorro", "name": "aceite de oliva"},
                                      {"quantity": 1, "unit": "chorro", "name": "aceite"}))

    def test_agreement_is_accepted(self):
        same = {"quantity": 2, "unit": "unidad", "name": "egg", "note": "large", "optional": False}
        with mock.patch.object(troceo, "ask", side_effect=lambda raw, model, settings: dict(same)):
            out = troceo.parse_line("2 large eggs", settings=SETTINGS)
        self.assertEqual(out["source"], "modelo")


class SampleAndSizeTest(unittest.TestCase):
    def test_sample_is_ten_percent_and_reproducible(self):
        items = list(range(30))
        self.assertEqual(len(pick_sample(items, "b1")), 3)
        self.assertEqual(pick_sample(items, "b1"), pick_sample(items, "b1"))
        self.assertEqual(len(pick_sample(items[:5], "b1")), 1)
        self.assertEqual(pick_sample([], "b1"), [])

    def test_run_size_is_capped(self):
        self.assertEqual(requested_size(None, {"max_recipes_per_run": 30}), 30)
        self.assertEqual(requested_size(500, {"max_recipes_per_run": 30}), 30)
        self.assertEqual(requested_size(10, {"max_recipes_per_run": 30}), 10)


class ModelPinTest(unittest.TestCase):
    def test_pinned_models_pass(self):
        with mock.patch.object(modelos, "installed_digests", return_value={"big": "d1", "small": "d2"}):
            self.assertTrue(modelos.check_models(SETTINGS))

    def test_changed_or_missing_model_stops(self):
        for installed in ({"big": "NEW", "small": "d2"}, {"big": "d1"}):
            with mock.patch.object(modelos, "installed_digests", return_value=installed):
                with self.assertRaises(modelos.ModelCheckError):
                    modelos.check_models(SETTINGS)


class MeasuresTest(unittest.TestCase):
    def test_servings(self):
        self.assertEqual(parse_servings("4 servings"), 4)
        self.assertEqual(parse_servings("2"), 2)
        self.assertIsNone(parse_servings(None))

    def test_minutes(self):
        for raw, expected in [("140", 140), ("30 minutos", 30), ("1 hora", 60), ("2 horas", 120),
                              ("1 h 30 min", 90), ("PT1H15M", 75), (None, None)]:
            self.assertEqual(parse_minutes(raw), expected, raw)

    def test_base(self):
        self.assertEqual(to_base(1.5, "litro"), {"unit": "ml", "amount": 1500})
        self.assertIsNone(to_base(2, "diente"))

    def test_palitos_is_rama(self):
        pred, confident = parse("2 palitos de canela")
        self.assertTrue(confident)
        self.assertEqual((pred["quantity"], pred["unit"]), (2, "rama"))

    def test_dropped_leading_amount_goes_to_doubts(self):
        answer = {"quantity": 0, "unit": "", "name": "lemon zest", "note": "", "optional": False}
        with mock.patch.object(troceo, "ask", return_value=answer):
            result = troceo.parse_line("1 Lemon Zest", settings={"model": "m", "second_model": ""})
        self.assertEqual(result["source"], "dudas")
        self.assertIn("amount dropped", result["problems"])

    def test_rules_do_not_trust_and_a_half(self):
        self.assertFalse(parse("1 litro y medio de leche")[1])


if __name__ == "__main__":
    unittest.main()
