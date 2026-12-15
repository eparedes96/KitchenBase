"""Filler sentences in recetasgratis steps (2026-12-15). Recipe texts are invented; the
filler sentences are the site's repeated boilerplate, not recipe content."""
import json
import unittest

from cosecha import etapas, relleno
from cosecha.adaptadores.recetas_com import RecetasCom
from cosecha.adaptadores.recetasgratis_web import RecetasGratisWeb
from cosecha.formato import build

PHOTO = "Cuéntanos en los comentarios tu opinión y comparte con nosotros una fotografía del resultado final."


def node(steps):
    return {"@type": "Recipe", "name": "Guiso de prueba", "recipeYield": 4,
            "recipeIngredient": ["2 patatas", "Sal"],
            "recipeInstructions": [{"@type": "HowToStep", "text": t} for t in steps]}


def parser(line, settings=None):
    return {"pred": {"quantity": None, "unit": None, "name": line, "note": None},
            "source": "reglas", "problems": []}


class SentencesTest(unittest.TestCase):
    def test_pieces_join_back_exactly(self):
        for text in ("Pela.Corta 1.5 kg. ¡Listo!Come.", "Una sola frase sin punto", "A. B? C!",
                     "Añade 2.5 dl de agua y cuece."):
            self.assertEqual("".join(relleno.sentences(text)), text)

    def test_decimals_do_not_split(self):
        self.assertEqual(len(relleno.sentences("Añade 2.5 dl de agua y cuece.")), 1)

    def test_glued_sentences_split(self):
        self.assertEqual(len(relleno.sentences("Sirve caliente.Tanto si te ha gustado, dame tu opinión.")), 2)


class JudgeTest(unittest.TestCase):
    def test_sure_filler(self):
        for text in (PHOTO,
                     "Si te ha gustado esta receta, tienes algún comentario o inquietud, danos tu opinión.",
                     "Cuéntanos si lo pruebas y comparte la fotografía del resultado final.",
                     "¡Déjame tu comentario y comparte la foto del resultado final!",
                     "Anímate a hacerla y mándame una foto, me encantará ver como te ha salido.",
                     "¡Y no olvidéis dejar vuestro comentario!",
                     "Más recetas en mi blog Mins Cocina, ¡no os las perdáis!",
                     "Pásate por mi blog Mi Mundo Salado y descubre más recetas sencillas.",
                     "Espero que te haya gustado la receta y te invito a que visites mi blog.",
                     "¡Sigue leyendo!", "¡Mira el vídeo aquí!",
                     "Puedes verlo en nuestro canal de YouTube.",
                     "No te pierdas nuestras recetas de cupcakes y prepara tu propio azúcar glass."):
            self.assertEqual(relleno.judge(text)[0], "filler", text)

    def test_real_instructions_are_never_touched(self):
        for text in ("Cuando veas que está dorado, dale la vuelta y cocina por el otro lado.",
                     "Deja reposar la masa como se observa en la foto.",
                     "Lo ideal es obtener una mezcla como la que se observa en la fotografía.",
                     "Deja la olla tapada y comparte la cocción entre dos fuegos.",
                     "Esta receta de lentejas conseguirá reconfortarte en los días de frío.",
                     "Para hacer esta receta de pan primero tenemos que reunir los ingredientes.",
                     "Sirve el plato con una ensalada verde.", "¡Buen provecho!", "Y listo."):
            self.assertEqual(relleno.judge(text), (None, None), text)

    def test_doubts_stay_in_the_text(self):
        for text in ("Si el bacalao no está desalado, aprende a desalarlo en casa con este vídeo:",
                     "Para ello, puedes revisar estas recetas:Pan de linazaPan de cristal",
                     "Son dos recetas rápidas, ¡ya me contarás si te han gustado o no!",
                     "Fácil y con todo el sabor del pan casero, ¿te animas?",
                     "Si te gusta la merluza, puedes probar esta receta de filete al horno."):
            self.assertEqual(relleno.judge(text)[0], "doubt", text)

    def test_long_promo_is_a_doubt_not_a_removal(self):
        text = ("Como entrante puedes preparar " + "unas deliciosas alcachofas en salsa " * 8
                + "y si te apetece, entra en mi blog Cocinando.")
        self.assertEqual(relleno.judge(text)[0], "doubt")


class CleanStepsTest(unittest.TestCase):
    def test_filler_tail_removed_and_real_text_kept_verbatim(self):
        steps = ["Pela las patatas y cuécelas.", f"Sirve caliente.¡Buen provecho!{PHOTO}"]
        kept, removed, doubts = relleno.clean_steps(steps)
        self.assertEqual(kept, ["Pela las patatas y cuécelas.", "Sirve caliente.¡Buen provecho!"])
        self.assertEqual([r["text"] for r in removed], [PHOTO])
        self.assertEqual((removed[0]["step"], removed[0]["rule"]), (2, "feedback_request"))
        self.assertEqual(doubts, [])

    def test_step_that_was_only_filler_is_dropped(self):
        kept, removed, _ = relleno.clean_steps(["Cuece.", PHOTO, "¡Sigue leyendo!"])
        self.assertEqual(kept, ["Cuece."])
        self.assertEqual(len(removed), 2)

    def test_doubt_keeps_the_text_and_reports_the_position(self):
        steps = ["Cuece.", "Sirve. Para ello, puedes revisar estas recetas:Pan de linazaPan de cristal"]
        kept, removed, doubts = relleno.clean_steps(steps)
        self.assertEqual(kept, steps)
        self.assertEqual(removed, [])
        self.assertEqual([(d["step"], d["rule"]) for d in doubts], [(2, "pointer_to_other_recipes")])

    def test_clean_recipe_is_unchanged(self):
        steps = ["Pela.", "Cuece 10 minutos.", "Sirve."]
        self.assertEqual(relleno.clean_steps(steps), (steps, [], []))


class AdapterTest(unittest.TestCase):
    STEPS = ["Pela las patatas.", f"Cuécelas y sirve.{PHOTO}",
             "Para ello, puedes revisar estas recetas:Pan de linazaPan de cristal"]

    def raw(self, adapter):
        return adapter.to_raw({"url": "u", "recipe_json_ld": node(self.STEPS)}, "x-1")

    def test_recetasgratis_removes_filler_and_records_it(self):
        raw = self.raw(RecetasGratisWeb({}))
        self.assertEqual(raw["steps"][:2], ["Pela las patatas.", "Cuécelas y sirve."])
        self.assertEqual(raw["removed_filler"][0]["text"], PHOTO)
        self.assertIn("filler_removed", raw["extra_flags"])
        self.assertEqual(len(raw["step_doubts"]), 1)

    def test_recetas_com_is_not_touched(self):
        raw = self.raw(RecetasCom({}))
        self.assertEqual(raw["steps"], self.STEPS)
        self.assertNotIn("removed_filler", raw)

    def test_same_result_in_both_modes_and_nothing_silent(self):
        results = {}
        for mode in ("actual", "jueces"):
            settings = {"extraction_mode": mode, "cut_evaluator": mode == "jueces"}

            def never(*a, **k):
                raise AssertionError("no model must be asked for a web page")
            staged = etapas.prepare(self.raw(RecetasGratisWeb({})), "recetasgratis-web", settings,
                                    asker=never)
            final, doubts = build(staged["raw"], {"id": "recetasgratis-web", "name": "R", "license": "L"},
                                  "b1", settings, line_parser=parser)
            results[mode] = json.dumps([final["steps"], final["harvest"]["removed_filler"],
                                        final["quality"]["flags"], doubts], sort_keys=True)
        self.assertEqual(results["actual"], results["jueces"])
        final = json.loads(results["actual"])
        self.assertEqual(final[0][0]["instruction"], "Pela las patatas.")
        self.assertEqual(len(final[0]), 3)  # the doubtful step is still there
        self.assertIn("filler_removed", final[2])
        self.assertIn("has_doubts", final[2])
        self.assertIn("revisar estas recetas", final[3][0]["problems"][0])


if __name__ == "__main__":
    unittest.main()
