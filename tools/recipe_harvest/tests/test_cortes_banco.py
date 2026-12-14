"""Tests for the cut exam and the example bank (D-072). No model, no network, no PC files."""
import random
import unittest

from cosecha import banco, cortes, examen_cortes
from tests.test_etapas import SETTINGS, marker

RECIPE = {
    "quality": {"flags": []},
    "source": {"license": "CC BY-NC 3.0 ES", "license_class": "non_commercial",
               "original_url": "https://www.directoalpaladar.com/x"},
    "harvest": {"source_id": "directo-al-paladar", "item_id": "7"},
    "ingredients": [{"raw_text": t} for t in
                    ["2 huevos", "100 g de harina", "sal", "1 cebolla", "aceite de oliva", "pimienta negra"]],
    "steps": [{"instruction": t} for t in
              ["Mezclar los huevos con la harina.", "Freír la cebolla 10 minutos.", "Servir caliente."]],
}


class CutsTest(unittest.TestCase):
    def test_pieces_become_word_numbers_and_back(self):
        text = "4 dientes de ajo1 l de caldoSal"
        tokens = cortes.words_of(text, "ingredients")
        items = ["4 dientes de ajo", "1 l de caldo", "Sal"]
        starts = cortes.starts_from_pieces(tokens, items, "ingredients")
        self.assertEqual(starts, [0, 4, 8])
        self.assertEqual(cortes.pieces_from_starts(tokens, starts), items)

    def test_changed_or_lost_words_are_refused(self):
        tokens = cortes.words_of("2 huevos 100 g de harina", "ingredients")
        self.assertIsNone(cortes.starts_from_pieces(tokens, ["2 huevos", "100 g harina"], "ingredients"))
        self.assertIsNone(cortes.starts_from_pieces(tokens, ["2 huevos"], "ingredients"))

    def test_list_dashes_and_spaces_do_not_matter(self):
        self.assertTrue(cortes.joins_back("300 g de harina.-sal.-aceite", ["300 g de harina.", "sal.", "aceite"],
                                          "ingredients"))

    def test_a_cut_inside_a_word_is_not_expressible(self):
        self.assertFalse(cortes.joins_back("2 huevoscebolla", ["2 huevos", "cebolla"], "ingredients"))

    def test_step_numbers_may_be_missing_from_the_pieces(self):
        text = "1 Mezclar todo. 2 Hornear."
        self.assertTrue(cortes.joins_back(text, ["Mezclar todo.", "Hornear."], "steps"))
        self.assertTrue(cortes.joins_back(text, ["1 Mezclar todo.", "2 Hornear."], "steps"))
        self.assertFalse(cortes.joins_back(text, ["Mezclar todo.", "Cocer."], "steps"))

    def test_score_counts_silent_errors_only_when_not_flagged(self):
        result = cortes.score({0, 3, 6}, {0, 3, 8}, doubts={6})
        self.assertEqual(result["wrong_cuts"], [6])
        self.assertEqual(result["missed_cuts"], [8])
        self.assertEqual(result["silent_wrong"], [])
        self.assertEqual(result["silent_missed"], [8])
        self.assertTrue(cortes.score({0, 3}, {0, 3})["exact"])
        total = cortes.summarise([result, cortes.score({0, 3}, {0, 3})])
        self.assertEqual((total["silent_errors"], total["texts_exact"]), (1, 1))


class BankTest(unittest.TestCase):
    def test_every_fabricated_example_joins_back_and_keeps_its_licence(self):
        examples, report = banco.build_bank([RECIPE], seed=3, per_site=4)
        self.assertGreater(len(examples), 10)
        for ex in examples:
            tokens = list(zip(ex["palabras"], ex["pegado"]))
            self.assertEqual(len(tokens), len(ex["palabras"]))
            if ex["estilo" if "estilo" in ex else "origen"] == "dificil":
                continue
            self.assertEqual(ex["origen"], "fabricada")
            self.assertEqual(ex["licencia"], "CC BY-NC 3.0 ES")
            self.assertEqual(ex["derivada_de"], "directo-al-paladar/7")
            self.assertFalse(ex["examen"])
            self.assertEqual(ex["cortes"][0], 0)
        self.assertIn("recetas.com/ingredients", report["by_site_part"])

    def test_same_seed_gives_the_same_bank(self):
        a, _ = banco.build_bank([RECIPE], seed=9, per_site=3)
        b, _ = banco.build_bank([RECIPE], seed=9, per_site=3)
        c, _ = banco.build_bank([RECIPE], seed=10, per_site=3)
        self.assertEqual(a, b)
        self.assertNotEqual(a, c)

    def test_recipes_with_doubts_or_few_lines_are_not_an_answer_key(self):
        doubtful = {**RECIPE, "quality": {"flags": ["has_doubts"]}}
        short = {**RECIPE, "ingredients": RECIPE["ingredients"][:2]}
        examples, report = banco.build_bank([doubtful, short], seed=1, hard=False)
        self.assertEqual((examples, report["recipes_used"]), ([], 0))

    def test_recetas_com_style_sticks_items_and_recetasgratis_uses_spaces(self):
        items = ["2 huevos", "sal", "1 cebolla"]
        text, pieces = banco.glue_ingredients("recetasgratis", items, random.Random(1))
        self.assertIn(" ", text)
        self.assertTrue(any(p[:1].isupper() for p in pieces if not p[:1].isdigit()) or "sal" in text)
        glued = {banco.glue_ingredients("recetas.com", items, random.Random(n))[0] for n in range(30)}
        self.assertTrue(any("huevossal" in t or "huevos.-" in t or "huevos-" in t for t in glued))

    def test_hard_cases_are_valid_and_are_not_derived_from_a_recipe(self):
        hard = banco.hard_examples()
        self.assertEqual(len(hard), len(banco.HARD_CASES))
        self.assertTrue(all(e["licencia"].startswith("texto propio") for e in hard))

    def test_words_stuck_in_lowercase_inside_one_word_are_counted_as_discarded(self):
        glued = {**RECIPE, "ingredients": [{"raw_text": t} for t in
                                           ["3 huevos", "azúcar", "limón rallado", "ajo", "harina"]]}
        examples, report = banco.build_bank([glued], seed=5, per_site=40, hard=False)
        self.assertGreater(report["discarded_inside_word"], 0)  # "huevoscebolla": the model cannot mark it by words
        self.assertTrue(0 < report["discarded_share"] < 1)

    def test_recetas_com_steps_are_split_by_sentence(self):
        steps = [s["instruction"] for s in RECIPE["steps"]]
        text, pieces = banco.glue_steps("recetas.com", steps, random.Random(1))
        self.assertEqual(pieces, steps)
        self.assertTrue(cortes.joins_back(text, pieces, "steps"))

    def test_style_comparison(self):
        real = banco.style_stats(["Ingredientes 2 huevos100 g de harinaSal"])
        same = banco.compare_styles(real, real)
        self.assertTrue(all(v["parecida"] for v in same.values()))
        other = banco.style_stats(["2 huevos 100 g de harina Sal"])
        self.assertFalse(banco.compare_styles(other, real)["glued_points_per_100_words"]["parecida"])


class SentenceTest(unittest.TestCase):
    def test_sentences_split_at_capitals_and_keep_the_text(self):
        text = "Pelar el ajo. Freír en aceite 5 minutos. ¿Listo? Servir caliente."
        pieces = cortes.sentence_pieces(text)
        self.assertEqual(pieces, ["Pelar el ajo.", "Freír en aceite 5 minutos.", "¿Listo?", "Servir caliente."])
        self.assertTrue(cortes.joins_back(text, pieces, "steps"))

    def test_abbreviations_do_not_cut_wrongly_when_followed_by_lowercase(self):
        self.assertEqual(cortes.sentence_pieces("Añadir 2 cdas. de aceite y freír."), ["Añadir 2 cdas. de aceite y freír."])


class ExamTest(unittest.TestCase):
    RAW = {"item_id": "abc", "url": "https://www.recetas.com/sopa-de-ajo.html", "title": "", "title_in_steps": True,
           "ingredients_text": "Ingredientes 4 dientes de ajo1 l de caldoSal",
           "steps_text": "Sopa de ajo 1 Freír el ajo. 2 Añadir el caldo.", "language": "es"}

    def proposal(self):
        return examen_cortes.proposal_file(self.RAW, "recetas.com", SETTINGS, marker({"1", "Sal"}))

    def test_recetas_com_proposal_is_one_step_per_sentence(self):
        raw = {**self.RAW, "steps_text": "Pelar el ajo. Freír en aceite. Servir."}
        p = examen_cortes.proposal_file(raw, "recetas.com", SETTINGS, marker(set()))
        self.assertEqual(p["pasos_propuestos"], ["Pelar el ajo.", "Freír en aceite.", "Servir."])
        self.assertTrue(p["une_bien"]["pasos"])

    def test_proposal_has_the_agreed_fields_and_joins_back(self):
        p = self.proposal()
        for key in ("id", "fuente", "titulo", "texto_original", "ingredientes_original", "ingredientes_trabajo",
                    "ingredientes_propuestos", "pasos_original", "pasos_trabajo", "pasos_propuestos", "licencia",
                    "origen", "propuesta_por", "dudas"):
            self.assertIn(key, p)
        self.assertEqual(p["titulo"], "Sopa de ajo")
        self.assertEqual(p["ingredientes_propuestos"], ["4 dientes de ajo", "1 l de caldo", "Sal"])
        self.assertEqual(p["pasos_propuestos"], ["1 Freír el ajo.", "2 Añadir el caldo."])
        self.assertTrue(p["une_bien"]["ingredientes"] and p["une_bien"]["pasos"])
        self.assertEqual(p["origen"], "real")

    def test_only_confirmed_recipes_become_examples(self):
        p = self.proposal()
        self.assertEqual(examen_cortes.confirmed_examples(p, {"estado": "pendiente"}), ([], []))
        done = {"estado": "confirmada", "ingredientes_finales": p["ingredientes_propuestos"],
                "pasos_finales": ["Freír el ajo.", "Añadir el caldo."]}
        examples, problems = examen_cortes.confirmed_examples(p, done)
        self.assertEqual((len(examples), problems), (2, []))
        self.assertTrue(all(e["examen"] and e["origen"] == "real" for e in examples))
        bad = {**done, "ingredientes_finales": ["4 dientes", "ajo"]}
        self.assertEqual(len(examen_cortes.confirmed_examples(p, bad)[1]), 1)

    def test_exam_never_reaches_training(self):
        p = self.proposal()
        done = {"estado": "confirmada", "ingredientes_finales": p["ingredientes_propuestos"],
                "pasos_finales": ["Freír el ajo.", "Añadir el caldo."]}
        exam, _ = examen_cortes.confirmed_examples(p, done)
        fabricated, _ = banco.build_bank([RECIPE], seed=1)
        self.assertEqual(examen_cortes.check_separation(fabricated, exam), [])
        copy_of_exam = [{**exam[0], "id": "otro", "examen": False}]
        self.assertTrue(examen_cortes.check_separation(copy_of_exam, exam))
        same_url = [{**fabricated[0], "fuente_url": exam[0]["fuente_url"]}]
        self.assertTrue(examen_cortes.check_separation(same_url, exam))

    def test_grade_demands_zero_silent_errors(self):
        p = self.proposal()
        done = {"estado": "confirmada", "ingredientes_finales": p["ingredientes_propuestos"],
                "pasos_finales": ["Freír el ajo.", "Añadir el caldo."]}
        exam, _ = examen_cortes.confirmed_examples(p, done)
        perfect = {e["id"]: {"cortes": e["cortes"]} for e in exam}
        self.assertTrue(examen_cortes.grade(exam, perfect)["passes"])
        wrong = {**perfect, exam[0]["id"]: {"cortes": [0]}}
        report = examen_cortes.grade(exam, wrong)
        self.assertFalse(report["passes"])
        flagged = {**perfect, exam[0]["id"]: {"cortes": [0], "dudas": exam[0]["cortes"][1:]}}
        self.assertTrue(examen_cortes.grade(exam, flagged)["passes"])
        self.assertFalse(examen_cortes.grade(exam, {})["passes"])
        self.assertTrue(examen_cortes.same_predictions(perfect, dict(perfect)))

    def test_exam_pick_is_fixed_and_skips_excluded(self):
        rows = {"recetas.com": [f"i{n}" for n in range(200)]}
        a = examen_cortes.choose_exam(rows, 50, 7, excluded={"i0", "i1"})
        self.assertEqual(a, examen_cortes.choose_exam(rows, 50, 7, excluded={"i0", "i1"}))
        self.assertEqual(len(a["recetas.com"]), 50)
        self.assertFalse({"i0", "i1"} & set(a["recetas.com"]))


if __name__ == "__main__":
    unittest.main()
