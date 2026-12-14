"""Tests for the staged harvest (D-070): clean-up, saved model answers, sections stage."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from cosecha import etapas, memoria, normalizar, revision, secciones
from cosecha.formato import build

SETTINGS = {"model": "big", "second_model": "small", "model_digests": {"big": "d1", "small": "d2"}}
SOURCE = {"id": "recetas-cocina", "name": "x", "license": "l", "language": "es"}


def parser(line, settings=None):
    return {"pred": {"quantity": 1, "unit": "unidad", "name": line.lower(), "note": None},
            "source": "reglas", "problems": []}


def words_of(prompt):
    return [w.split(":", 1)[1] for w in prompt.rsplit("Words: <<<", 1)[1].rsplit(">>>", 1)[0].split(" ")]


def marker(cut_before=None, per_model=None):
    """A fake model that marks a cut before every word in cut_before (by text)."""
    def ask(raw, model=None, settings=None, prompt=None, schema=None):
        cuts = (per_model or {}).get(model, cut_before) or set()
        words = words_of(prompt)
        return {"starts": [0] + [i for i, w in enumerate(words) if i and w in cuts], "headings": []}
    return ask


def no_model(*args, **kwargs):
    raise AssertionError("the model must not be called")


class NormalizeTest(unittest.TestCase):
    def test_keeps_accents_and_fixes_invisible_characters(self):
        self.assertEqual(normalizar.normalize("2 cebollas  de​ Málaga &amp; sal"),
                         "2 cebollas de Málaga & sal")
        self.assertEqual(normalizar.normalize("1⁄2 taza, 2‑3 dientes"), "1/2 taza, 2-3 dientes")
        self.assertEqual(normalizar.normalize("limÃ³n"), "limón")

    def test_is_idempotent_and_flat_is_only_for_comparing(self):
        text = "  Ñoquis   con salsa &amp;amp; maíz "
        once = normalizar.normalize(text)
        self.assertEqual(normalizar.normalize(once), once)
        self.assertEqual(once, "Ñoquis con salsa & maíz")
        self.assertEqual(normalizar.flat("Maíz  Ñora"), "maiz nora")

    def test_list_marks_are_dropped_from_items_only(self):
        self.assertEqual(normalizar.normalize_item("• 2 huevos"), "2 huevos")
        self.assertEqual(normalizar.normalize_item("- 1 cebolla"), "1 cebolla")
        self.assertEqual(normalizar.normalize_item("-1/2 taza"), "-1/2 taza")  # no space: not a mark

    def test_raw_recipe_fields(self):
        raw = {"title": "Tarta de queso", "ingredients": ["• 200 g queso", "  "], "steps": ["Hornear"]}
        out, changed = normalizar.normalize_raw(raw)
        self.assertEqual(out["title"], "Tarta de queso")
        self.assertEqual(out["ingredients"], ["200 g queso"])
        self.assertEqual(changed, 3)


class SavedAnswersTest(unittest.TestCase):
    def body(self, prompt="q", model="big"):
        return {"model": model, "messages": [{"role": "user", "content": prompt}], "format": {},
                "options": {"temperature": 0}, "think": False}

    def test_fingerprint_changes_with_question_and_model_version(self):
        a = memoria.fingerprint(self.body(), SETTINGS)
        self.assertEqual(a, memoria.fingerprint(self.body(), SETTINGS))
        self.assertNotEqual(a, memoria.fingerprint(self.body("other"), SETTINGS))
        self.assertNotEqual(a, memoria.fingerprint(self.body(), {"model_digests": {"big": "new"}}))

    def test_ask_reuses_a_saved_answer(self):
        from cosecha import pinche
        calls = []

        class Resp:
            def __init__(self, data):
                self.data = data

            def read(self):
                return self.data

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

        def fake_urlopen(req, timeout=None):
            calls.append(1)
            content = json.dumps({"quantity": 2, "unit": "unidad", "name": "huevo", "note": "",
                                  "optional": False})
            return Resp(json.dumps({"message": {"content": content}}).encode())

        settings = {**SETTINGS, "ollama_url": "http://127.0.0.1:11434"}
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch("cosecha.guard.ROOT", Path(tmp).resolve()), \
                mock.patch("urllib.request.urlopen", fake_urlopen):
            first = pinche.ask("2 huevos", model="big", settings=settings)
            second = pinche.ask("2 huevos", model="big", settings=settings)
            self.assertEqual(first, second)
            self.assertEqual(len(calls), 1)
            pinche.ask("3 huevos", model="big", settings=settings)
            self.assertEqual(len(calls), 2)
            memoria.set_enabled(False)
            try:
                pinche.ask("2 huevos", model="big", settings=settings)
            finally:
                memoria.set_enabled(True)
            self.assertEqual(len(calls), 3)
            self.assertTrue(list(Path(tmp).glob("memoria/modelo/*/*.json")))


class GluedIngredientsTest(unittest.TestCase):
    def test_glue_points_are_certain_cuts(self):
        tokens = secciones.tokenize("800 gr. cordero (sin hueso)3 zanahorias2 o 3 tomates250 ml. caldoSal")
        self.assertEqual(secciones.pieces(tokens, secciones.rule_starts(tokens)),
                         ["800 gr. cordero (sin hueso)", "3 zanahorias", "2 o 3 tomates", "250 ml. caldo", "Sal"])
        self.assertTrue(secciones.same_text(tokens, ["800 gr. cordero (sin hueso)3", "zanahorias2 o 3 tomates250 ml. caldoSal"]))

    def test_list_marks_and_full_stops(self):
        tokens = secciones.tokenize("-300 gramos de harina.-sal.-aceite de oliva.- 2 huevos")
        self.assertEqual(secciones.pieces(tokens, secciones.rule_starts(tokens)),
                         ["300 gramos de harina.", "sal.", "aceite de oliva.", "2 huevos"])

    def test_suspect_glued_word_is_only_a_possible_cut(self):
        tokens = secciones.tokenize("2 cdas. de pan rallado secosal1 cdta. de albahaca")
        self.assertIn(("sal", "soft"), tokens)
        self.assertEqual(secciones.pieces(tokens, secciones.rule_starts(tokens))[0], "2 cdas. de pan rallado secosal")

    def test_duplicate_copy_keeps_the_glued_one(self):
        text = ("2 claras 75 g de harina 100 g de 40 g de manteca 2 claras75 g de harina100 g de azúcar"
                "40 g de manteca")
        kept, dropped = secciones.drop_duplicate_copy(text)
        self.assertTrue(dropped)
        self.assertTrue(kept.startswith("2 claras75 g"))

    def test_rules_and_both_models_agree(self):
        text = "2 huevos 100 g de harina 1 pizca de Sal"
        out = secciones.split_glued_ingredients(text, SETTINGS, marker({"100", "1"}))
        self.assertEqual(out["how"], "rules+models")
        self.assertEqual(out["groups"], [[None, ["2 huevos", "100 g de harina", "1 pizca de Sal"]]])

    def test_models_may_add_a_cut_the_rules_missed(self):
        text = "3 huevos 200 grs. de azúcar Limón rallado"
        out = secciones.split_glued_ingredients(text, SETTINGS, marker({"200", "Limón"}))
        self.assertEqual(out["how"], "models")
        self.assertEqual(out["groups"][0][1], ["3 huevos", "200 grs. de azúcar", "Limón rallado"])

    def test_models_that_disagree_send_the_recipe_to_the_box(self):
        text = "1 taza de leche Canela al gusto Sal"
        ask = marker(per_model={"big": {"Canela", "Sal"}, "small": {"Canela"}})
        out = secciones.split_glued_ingredients(text, SETTINGS, ask)
        self.assertEqual(out["how"], "cajon")
        self.assertIsNone(out["groups"])
        self.assertEqual(set(out["proposals"]), {"big", "small"})

    def test_models_cannot_remove_a_sure_rule_cut_or_ignore_glue(self):
        out = secciones.split_glued_ingredients("2 huevos 100 g de harina", SETTINGS, marker(set()))
        self.assertEqual(out["how"], "cajon")
        out = secciones.split_glued_ingredients("2 huevos3 tomates", SETTINGS, marker(set()))
        self.assertEqual(out["how"], "cajon")
        self.assertIn("ignores glue points", str(out["proposals"]))

    def test_headings_marked_by_the_models_become_sections(self):
        def ask(raw, model=None, settings=None, prompt=None, schema=None):
            words = words_of(prompt)
            return {"starts": [0, words.index("Para"), words.index("1")], "headings": [words.index("Para")]}
        out = secciones.split_glued_ingredients("2 huevos Para la salsa 1 tomate", SETTINGS, ask)
        self.assertEqual(out["groups"], [[None, ["2 huevos"]], ["Para la salsa", ["1 tomate"]]])

    def test_reviewed_answer_must_be_pure_cuts(self):
        text = "1 taza de leche Canela al gusto"
        good = {"items": ["1 taza de leche", "Canela al gusto"]}
        out = secciones.split_glued_ingredients(text, SETTINGS, no_model, answer=good)
        self.assertEqual(out["how"], "answer")
        bad = {"items": ["1 taza de leche entera", "Canela al gusto"]}
        out = secciones.split_glued_ingredients(text, SETTINGS, marker({"1", "Canela"}), answer=bad)
        self.assertIn("reviewed answer does not match the text", out["problems"])


class GluedStepsTest(unittest.TestCase):
    def test_numbered_steps_are_cut_by_rules(self):
        text = "1 Pelar las patatas. 2 Freír 2 minutos. 3 ¡Y listo! Servir."
        out = secciones.split_glued_steps(text, SETTINGS, no_model)
        self.assertEqual(out["steps"], ["Pelar las patatas.", "Freír 2 minutos.", "¡Y listo! Servir."])

    def test_half_evidence_asks_the_models_to_mark(self):
        text = "1 Hornear una hora 2 Luego dorar. 3 Servir."
        out = secciones.split_glued_steps(text, SETTINGS, marker({"2", "3"}))
        self.assertEqual(out["how"], "models")
        self.assertEqual(out["steps"], ["Hornear una hora", "Luego dorar.", "Servir."])

    def test_prose_stays_one_step(self):
        out = secciones.split_glued_steps("Mezclar todo. Hornear 20 minutos.", SETTINGS, no_model)
        self.assertEqual(out["steps"], ["Mezclar todo. Hornear 20 minutos."])
        self.assertTrue(out["single_block"])

    def test_title_from_steps_and_address(self):
        title, rest, how = secciones.title_from_steps(
            "Guiso de ternera con patatas Pelar el apio.", "https://www.recetas.com/guiso-de-ternera-con-patatas-wth.html")
        self.assertEqual((title, rest, how), ("Guiso de ternera con patatas", "Pelar el apio.", "steps"))
        title, rest, how = secciones.title_from_steps(
            "Chuletas con costra de cuscús Poner el cuscús.", "https://www.recetas.com/chuletas-con-costra-de-cuscus.html")
        self.assertEqual(title, "Chuletas con costra de cuscús")
        title, _, how = secciones.title_from_steps("Otra cosa.", "https://www.recetas.com/receta-de-Sopa-fria-12.html")
        self.assertEqual((title, how), ("Sopa fria", "url"))


class ListHeadingsTest(unittest.TestCase):
    def test_headings_and_noise(self):
        groups, heads, noise = secciones.group_list(
            ["Ingredientes", "2 huevos", "Para la salsa:", "1 tomate", "Para freír, aceite", "ESPECIAS:", "Comino"])
        self.assertEqual(groups, [[None, ["2 huevos"]], ["Para la salsa", ["1 tomate", "Para freír, aceite"]],
                                  ["ESPECIAS", ["Comino"]]])
        self.assertEqual(noise, ["Ingredientes"])


class PrepareTest(unittest.TestCase):
    def test_structured_recipe_keeps_its_lines(self):
        raw = {"item_id": 1, "title": "Sopa", "ingredients": ["2 huevos", "1 cebolla"], "steps": ["Cocer."]}
        out = etapas.prepare(raw, "themealdb", SETTINGS, asker=no_model)
        self.assertEqual(out["status"], "ok")
        self.assertEqual(out["raw"]["ingredients"], ["2 huevos", "1 cebolla"])
        self.assertEqual(out["record"]["ingredients"]["how"], "source")

    def test_glued_row_end_to_end(self):
        from cosecha.adaptadores.recetas_cocina import RecetasCocina
        row = {"url": "https://www.recetas.com/sopa-de-ajo.html", "title": "",
               "ingredients": "Ingredientes 4 dientes de ajo1 l de caldoSal ",
               "steps": " Sopa de ajo Freír el ajo. Añadir el caldo."}
        raw = RecetasCocina({}).to_raw(row, "abc")
        out = etapas.prepare(raw, "recetas-cocina", SETTINGS, asker=marker({"1", "Sal"}))
        self.assertEqual(out["status"], "ok")
        self.assertEqual(out["raw"]["title"], "Sopa de ajo")
        self.assertEqual(out["raw"]["ingredients"], ["4 dientes de ajo", "1 l de caldo", "Sal"])
        self.assertEqual(out["raw"]["steps"], ["Freír el ajo. Añadir el caldo."])
        final, _ = build(out["raw"], SOURCE, "b", {}, line_parser=parser)
        self.assertIn("steps_single_block", final["quality"]["flags"])
        self.assertEqual(len(final["ingredients"]), 3)

    def test_box_when_models_disagree(self):
        raw = {"item_id": "z", "title": "T", "ingredients": [], "steps": [], "url": "u",
               "ingredients_text": "1 taza de leche Canela al gusto Sal", "steps_text": "Mezclar."}
        ask = marker(per_model={"big": {"Canela", "Sal"}, "small": {"Canela"}})
        out = etapas.prepare(raw, "recetas-cocina", SETTINGS, asker=ask)
        self.assertEqual(out["status"], "cajon")
        entry = etapas.cajon_entry(out, "recetas-cocina", "z")
        self.assertIn("ingredientes", entry["reason"])

    def test_sections_reach_the_final_format(self):
        raw = {"item_id": 1, "title": "Tarta", "ingredients": ["2 huevos", "Para la salsa:", "1 tomate"],
               "steps": ["Mezclar los huevos y el tomate."]}
        out = etapas.prepare(raw, "themealdb", SETTINGS, asker=no_model)
        final, _ = build(out["raw"], {**SOURCE, "id": "themealdb"}, "b", {}, line_parser=parser)
        self.assertEqual([(i["raw_text"], i["section"]) for i in final["ingredients"]],
                         [("2 huevos", None), ("1 tomate", "Para la salsa")])


class ReviewKeysTest(unittest.TestCase):
    def test_answer_written_before_the_clean_up_still_matches(self):
        corrections = {revision.key("themealdb", "Sopa fría", "2 Lima"): [{"action": "drop"}]}
        self.assertEqual(revision.answered_lines(corrections, "themealdb", "Sopa fría"), {"2 Lima"})


class RebuildBoxTest(unittest.TestCase):
    def test_batch_items_include_the_section_box(self):
        from cosecha import rehacer
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            (root / "cajon/20261214-100000").mkdir(parents=True)
            (root / "cajon/20261214-100000/recetas-cocina-abc.json").write_text("{}", "utf-8")
            with mock.patch("cosecha.guard.ROOT", root):
                self.assertEqual(rehacer.batch_items("20261214-100000"), [("recetas-cocina", "abc")])


if __name__ == "__main__":
    unittest.main()
