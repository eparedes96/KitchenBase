"""Offline tests of the downloader pieces: no network, no files written."""
import io
import json
import unittest
import urllib.error

from cosecha import estado
from cosecha.adaptadores.directo_al_paladar import DirectoAlPaladar, find_recipe, split_steps
from cosecha.adaptadores.recetas_abuela import split_list
from cosecha.adaptadores.recetas_abuela import split_steps as abuela_steps
from cosecha.adaptadores.themealdb import TheMealDB, split_instructions
from cosecha.reglas import parse
from cosecha.troceo import prepare
from cosecha.articulos import article_reason
from cosecha.ejecutar import next_items
from cosecha.formato import build, map_difficulty, merge_notes
from cosecha.guard import GuardError
from cosecha.red import Client, FetchFailed, _GuardedRedirects

SETTINGS = {"allowed_domains": ["directoalpaladar.com", "themealdb.com"], "user_agent": "test",
            "request_pause_seconds": 0, "retry_waits_seconds": [30, 120]}

PAGE = """<html><script type="application/ld+json">{"@type":"Article","name":"x"}</script>
<script type="application/ld+json">{"@context":"https://schema.org/","@type":"Recipe",
"name":"Fideos con aceite de cebolleta ","author":[{"@type":"Person","name":"Bea"}],
"totalTime":"P0DT0H25M","recipeYield":"2","image":"https://i.blogs.es/x.jpeg",
"recipeIngredient":["180g Fideos","5 Cebolleta"],
"recipeInstructions":"Pon a calentar el agua.\\n\\nCalienta el aceite &amp; la cebolleta."}</script></html>"""


class FakeClient:
    def __init__(self, pages):
        self.pages = pages
        self.asked = []

    def get(self, url, headers=None, timeout=60):
        self.asked.append(url)
        return self.pages[url].encode("utf-8")


class FakeResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class FakeOpener:
    def __init__(self, outcomes):
        self.outcomes = list(outcomes)
        self.calls = 0

    def open(self, req, timeout=60):
        self.calls += 1
        if req.full_url.endswith("/robots.txt"):
            return FakeResponse(b"User-agent: *\nDisallow: /api/\n")
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return FakeResponse(outcome)


def http_error(code):
    return urllib.error.HTTPError("https://www.directoalpaladar.com/x", code, "err", {}, None)


class ClientTest(unittest.TestCase):
    def make(self, outcomes):
        waits = []
        client = Client(SETTINGS, sleep=waits.append, opener=FakeOpener(outcomes))
        return client, waits

    def test_retries_twice_slower_then_fails(self):
        client, waits = self.make([http_error(503), http_error(503), http_error(503)])
        with self.assertRaises(FetchFailed):
            client.get("https://www.directoalpaladar.com/postres/tarta")
        self.assertEqual(waits, [30, 120])

    def test_recovers_on_retry(self):
        client, waits = self.make([http_error(503), b"ok"])
        self.assertEqual(client.get("https://www.directoalpaladar.com/postres/tarta"), b"ok")
        self.assertEqual(waits, [30])

    def test_404_is_not_retried(self):
        client, waits = self.make([http_error(404)])
        with self.assertRaises(FetchFailed):
            client.get("https://www.directoalpaladar.com/postres/nada")
        self.assertEqual(waits, [])

    def test_robots_is_obeyed(self):
        client, _ = self.make([])
        with self.assertRaises(FetchFailed):
            client.get("https://www.directoalpaladar.com/api/secret")

    def test_host_outside_allowlist_is_blocked(self):
        client, _ = self.make([])
        with self.assertRaises(GuardError):
            client.get("https://evil.example.com/")

    def test_redirect_cannot_leave_allowlist(self):
        handler = _GuardedRedirects(SETTINGS)
        with self.assertRaises(GuardError):
            handler.redirect_request(None, None, 302, "Found", {}, "https://evil.example.com/x")


class DirectoAlPaladarTest(unittest.TestCase):
    def test_reads_recipe_block_and_drops_images(self):
        url = "https://www.directoalpaladar.com/recetas-de-pasta/fideos"
        original, raw = DirectoAlPaladar({}).fetch(FakeClient({url: PAGE}), "recetas-de-pasta/fideos")
        self.assertEqual(raw["title"], "Fideos con aceite de cebolleta")
        self.assertEqual(raw["author"], "Bea")
        self.assertEqual(raw["ingredients"], ["180g Fideos", "5 Cebolleta"])
        self.assertEqual(raw["steps"], ["Pon a calentar el agua.", "Calienta el aceite & la cebolleta."])
        self.assertNotIn("image", original["recipe_json_ld"])

    def test_page_without_recipe(self):
        self.assertIsNone(find_recipe("<html>no recipe</html>"))

    def test_discover_keeps_only_recipe_paths(self):
        xml = ("<urlset><url><loc>https://www.directoalpaladar.com/postres/tarta</loc></url>"
               "<url><loc>https://www.directoalpaladar.com/club/x/y</loc></url>"
               "<url><loc>https://otra.com/postres/z</loc></url></urlset>")
        client = FakeClient({"https://www.directoalpaladar.com/recipe/sitemap.xml": xml})
        self.assertEqual(DirectoAlPaladar({}).discover(client), ["postres/tarta"])

    def test_howto_steps(self):
        steps = [{"@type": "HowToStep", "text": "Uno"},
                 {"@type": "HowToSection", "itemListElement": [{"@type": "HowToStep", "text": "Dos"}]}]
        self.assertEqual(split_steps(steps), ["Uno", "Dos"])


class TheMealDBTest(unittest.TestCase):
    def test_lookup(self):
        meal = {"idMeal": "53158", "strMeal": "Ajo blanco", "strInstructions": "STEP 1\r\nSoak bread.\r\nBlend.",
                "strIngredient1": "Almonds", "strMeasure1": "200g", "strIngredient2": "", "strMeasure2": " ",
                "strArea": "Spanish", "strCategory": "Starter", "strTags": "Soup,Cold",
                "strMealThumb": "https://x/img.jpg"}
        url = "https://www.themealdb.com/api/json/v1/1/lookup.php?i=53158"
        original, raw = TheMealDB({}).fetch(FakeClient({url: json.dumps({"meals": [meal]})}), "53158")
        self.assertEqual(raw["ingredients"], ["200g Almonds"])
        self.assertEqual(raw["steps"], ["Soak bread.", "Blend."])
        self.assertNotIn("strMealThumb", original["meals"][0])

    def test_bad_id_refused(self):
        with self.assertRaises(ValueError):
            TheMealDB({}).fetch(FakeClient({}), "../etc")


class AbuelaTest(unittest.TestCase):
    def test_split_ingredients(self):
        self.assertEqual(split_list("2 berenjenas, 1,5 kg de patatas, 400 g de carne (ternera, cerdo), Sal"),
                         ["2 berenjenas", "1,5 kg de patatas", "400 g de carne (ternera, cerdo)", "Sal"])

    def test_split_steps(self):
        self.assertEqual(abuela_steps("Paso 1. Lava, corta., Paso 2. Hornea.,"), ["Lava, corta.", "Hornea."])


class BuildTest(unittest.TestCase):
    def test_final_format_and_flags(self):
        def parser(line, settings=None):
            source = "dudas" if "Sal" in line else "reglas"
            return {"pred": {"quantity": None, "unit": None, "name": line, "note": None},
                    "source": source, "problems": ["x"] if source == "dudas" else []}
        raw = {"item_id": "1", "url": "https://x", "title": "T", "author": None, "language": "es",
               "servings_raw": "4", "time_raw": "45 min", "difficulty_raw": "Dificultad baja",
               "ingredients": ["2 huevos", "Sal"], "steps": ["Uno"], "cuisine": None, "tags": []}
        final, doubts = build(raw, {"id": "s", "name": "S", "license": "L"}, "b1", {}, line_parser=parser)
        self.assertEqual(final["recipe"]["servings"], 4)
        self.assertEqual(final["recipe"]["prep_time_minutes"], 45)
        self.assertEqual(final["recipe"]["difficulty"], "easy")
        self.assertEqual(final["source"]["via_license"], "L")
        self.assertEqual(final["source"]["license"], "Not checked: rights belong to the original site")
        self.assertIn("license_unchecked", final["quality"]["flags"])
        self.assertEqual(final["source"]["origin"], "system")
        self.assertEqual(len(doubts), 1)
        self.assertIn("has_doubts", final["quality"]["flags"])

    def test_missing_data_is_flagged_not_invented(self):
        raw = {"item_id": "1", "ingredients": [], "steps": []}
        final, _ = build(raw, {"id": "s", "name": "S"}, "b1", {}, line_parser=None)
        for flag in ("servings_missing", "time_missing", "difficulty_assumed", "no_ingredients", "no_steps"):
            self.assertIn(flag, final["quality"]["flags"])
        self.assertIsNone(final["recipe"]["servings"])
        self.assertIsNone(map_difficulty("rara"))


class FirstBatchFixesTest(unittest.TestCase):
    def test_dual_metric_imperial(self):
        pred, confident = parse("175g/6oz digestive biscuits")
        self.assertTrue(confident)
        self.assertEqual((pred["quantity"], pred["unit"], pred["name"]), (175, "gramo", "digestive biscuits"))
        self.assertEqual(pred["note"], "6oz")

    def test_half_words_become_numbers(self):
        self.assertEqual(prepare("Media taza de paté"), ("0,5 taza de paté", None))
        self.assertEqual(prepare("Medio puerro")[0], "0,5 puerro")
        self.assertEqual(prepare("half a cup flour")[0], "0,5 cup flour")
        self.assertEqual(prepare("Mediana cebolla")[0], "Mediana cebolla")

    def test_single_line_breaks_split_steps(self):
        self.assertEqual(split_steps("Uno.\nDos.\n\nTres."), ["Uno.", "Dos.", "Tres."])

    def test_mealdb_headings_dropped(self):
        text = "Prepare the Figs\r\nWash them.\r\nPro Tips:\r\nServe cold.\r\nEnjoy!"
        # "Prepare the Figs" is kept since 2026-12-06: short real steps were being lost.
        self.assertEqual(split_instructions(text), ["Prepare the Figs", "Wash them.", "Serve cold.", "Enjoy!"])


class ArticleTest(unittest.TestCase):
    def test_article_is_spotted(self):
        raw = {"title": "De la milanesa al cachopo: en qué se diferencian y 9 trucos",
               "ingredients": ["2 Filetes", "Harina", "1 Huevo", "Pan rallado"], "steps": ["largo"]}
        self.assertIsNotNone(article_reason(raw))

    def test_recipe_with_tips_in_title_stays(self):
        raw = {"title": "Tortilla de patatas con trucos de la abuela",
               "ingredients": ["5 huevos", "1 kg patatas", "1 cebolla", "aceite", "sal", "agua"],
               "steps": ["Pela.", "Fríe.", "Cuaja."]}
        self.assertIsNone(article_reason(raw))

    def test_simple_recipe_stays(self):
        self.assertIsNone(article_reason({"title": "Huevo frito", "ingredients": ["1 huevo", "aceite"],
                                          "steps": ["Fríe."]}))


class SecondBatchFixesTest(unittest.TestCase):
    def test_spanish_spoon_abbreviations(self):
        self.assertEqual(parse("1 cda. de aceite de oliva")[0]["unit"], "cucharada")
        self.assertEqual(parse("½ cdta. de canela en polvo")[0]["unit"], "cucharadita")

    def test_bracket_only_line_joins_previous(self):
        self.assertEqual(merge_notes(["80 g de tomates secos", "(remojados ½ hora en agua)", "sal"]),
                         ["80 g de tomates secos (remojados ½ hora en agua)", "sal"])


class ThirdBatchFixesTest(unittest.TestCase):
    def test_rules_never_trust_an_empty_name(self):
        from cosecha.reglas import parse
        for raw in ("3 Cloves", "2 cucharadas"):
            pred, confident = parse(raw)
            self.assertFalse(confident, raw)

    def test_piece_word_leaves_the_name(self):
        from cosecha.reglas import parse
        pred, _ = parse("750g piece Beef Fillet")
        self.assertEqual((pred["quantity"], pred["unit"], pred["name"]), (750, "gramo", "beef fillet"))

    def test_invented_unit_is_caught(self):
        from cosecha.reglas import unit_written
        self.assertFalse(unit_written("20 Mantequilla", "gramo"))
        self.assertTrue(unit_written("300g Harina", "gramo"))
        self.assertTrue(unit_written("2 Harina de trigo cucharadas", "cucharada"))
        self.assertTrue(unit_written("70 cl de vino", "mililitro"))
        self.assertTrue(unit_written("3 Lbs Beef", "libra"))
        self.assertTrue(unit_written("1 Cinnamon Stick", "rama"))
        self.assertTrue(unit_written("2 huevos", "unidad"))

    def test_model_invented_unit_goes_to_doubts(self):
        from unittest import mock
        from cosecha import troceo
        answer = {"quantity": 20, "unit": "gramo", "name": "mantequilla", "note": None}
        with mock.patch.object(troceo, "ask", return_value=dict(answer)), \
                mock.patch.object(troceo, "normalize", side_effect=lambda p: p), \
                mock.patch.object(troceo, "safety_net", side_effect=lambda r, p: p):
            result = troceo.parse_line("20 Mantequilla", settings={"model": "m", "second_model": None})
        self.assertEqual(result["source"], "dudas")
        self.assertEqual(result["problems"], ["unit not in line"])

    def test_abuela_continuation_joins_previous(self):
        self.assertEqual(split_list("Cayena opcional, dependiendo del gusto por el picante, Sal"),
                         ["Cayena opcional, dependiendo del gusto por el picante", "Sal"])
        self.assertEqual(split_list("Harina, sal, Cebolla, picada"), ["Harina", "sal", "Cebolla, picada"])


class AuditFixesTest(unittest.TestCase):
    """Audit 2026-12-04, fixes 2 to 5."""

    def test_step_numbers_are_stripped(self):
        from cosecha.formato import strip_step_number
        self.assertEqual(strip_step_number("0. Mix the flour"), "Mix the flour")
        self.assertEqual(strip_step_number("Step 2) Bake"), "Bake")
        self.assertEqual(strip_step_number("2 eggs go in first"), "2 eggs go in first")

    def test_implausible_amount_goes_to_doubts(self):
        def parser(line, settings=None):
            q, unit, name = line.split(" ", 2)
            return {"pred": {"quantity": float(q), "unit": unit, "name": name, "note": None},
                    "source": "reglas", "problems": []}
        raw = {"item_id": "1", "url": "https://www.themealdb.com/meal/1", "title": "T",
               "ingredients": ["1600 gramo harina", "1 unidad huevo"], "steps": ["Mezcla harina y huevo."]}
        final, doubts = build(raw, {"id": "s", "name": "S"}, "b", {}, line_parser=parser)
        self.assertEqual([d["problems"] for d in doubts], [["implausible amount"]])
        self.assertEqual(final["ingredients"][0]["resolution"]["status"], "doubt")
        self.assertEqual(final["ingredients"][1]["resolution"]["status"], "ok")

    def test_steps_of_another_dish_are_flagged(self):
        from cosecha.formato import step_match
        names = ["beef", "potatoes", "carrots", "tomato sauce", "bay leaves", "soy sauce"]
        self.assertLess(step_match(names, ["Thread the chicken onto skewers and grill."]), 0.25)
        self.assertEqual(step_match(names, ["Brown the beef, add potatoes, carrots, tomato sauce, "
                                            "bay leaves and soy sauce."]), 1)
        self.assertIsNone(step_match(["sal", "agua"], ["Hierve el agua."]))  # too little to judge

    def test_licence_follows_the_original_site(self):
        from cosecha.licencias import resolve
        dap = {"url": "https://www.directoalpaladar.com/recetas/x", "original_url":
               "https://www.directoalpaladar.com/recetas-de-carnes/x", "url_shared": False}
        fields, flags = resolve(dap, {"name": "RecetasDeLaAbuela", "license": "openrail"})
        self.assertEqual(fields["license"], "CC BY-NC 3.0 ES")
        self.assertEqual(fields["via_license"], "openrail")
        self.assertEqual(fields["credit"], "Sistema (directoalpaladar.com)")
        self.assertTrue(fields["url_verified"])
        self.assertEqual(flags, [])

    def test_shared_or_listing_url_is_not_verified(self):
        from cosecha.licencias import resolve
        fields, flags = resolve({"url": "https://www.elmueble.com/cocina/recetas/", "url_shared": True},
                                {"name": "S"})
        self.assertFalse(fields["url_verified"])
        self.assertIn("url_unverified", flags)
        fields, _ = resolve({"url": "https://www.recetasgratis.net/"}, {"name": "S"})
        self.assertFalse(fields["url_verified"])

    def test_mealdb_source_url_is_origin_not_author(self):
        meal = {"idMeal": "53049", "strMeal": "X", "strSource": "https://www.bbcgoodfood.com/recipes/x",
                "strIngredient1": "Flour", "strMeasure1": "160g", "strInstructions": "Mix well."}
        raw = TheMealDB({}).to_raw({"meals": [meal]}, "53049")
        self.assertIsNone(raw["author"])
        self.assertEqual(raw["original_url"], "https://www.bbcgoodfood.com/recipes/x")
        from cosecha.licencias import resolve
        fields, _ = resolve(raw, {"name": "TheMealDB"})
        self.assertEqual(fields["original_site"], "BBC Good Food")

    def test_crawl_delay_is_honoured(self):
        class Opener(FakeOpener):
            def open(self, req, timeout=60):
                if req.full_url.endswith("/robots.txt"):
                    return FakeResponse(b"User-agent: *\nCrawl-delay: 20\n")
                return FakeResponse(b"ok")
        waits = []
        client = Client(SETTINGS, sleep=waits.append, opener=Opener([]))
        client.get("https://www.themealdb.com/a")
        client.get("https://www.themealdb.com/b")
        self.assertTrue(waits and max(waits) > 15)

    def test_redirect_target_robots_is_checked(self):
        class Robots:
            def allowed_by_robots(self, url):
                return False
        handler = _GuardedRedirects(SETTINGS, Robots())
        with self.assertRaises(FetchFailed):
            handler.redirect_request(None, None, 302, "Found", {}, "https://cdn.themealdb.com/x")

    def test_notebook_write_is_atomic(self):
        import tempfile
        from pathlib import Path
        from unittest import mock
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            with mock.patch("cosecha.guard.ROOT", root):
                estado.save({"source": "x", "done": [1], "pending": []})
                self.assertEqual(json.loads((root / "estado/x.json").read_text("utf-8"))["done"], [1])
                self.assertFalse((root / "estado/x.json.tmp").exists())


class RebuildTest(unittest.TestCase):
    def test_batch_is_rebuilt_offline_and_old_files_archived(self):
        import tempfile
        from pathlib import Path
        from unittest import mock
        from cosecha import rehacer

        def parser(line, settings=None):
            return {"pred": {"quantity": 0.5, "unit": "unidad", "name": "cebolla", "note": None},
                    "source": "modelo", "problems": []}
        meal = {"idMeal": "7", "strMeal": "Sopa", "strIngredient1": "Onion", "strMeasure1": "1/2",
                "strIngredient2": "Water", "strMeasure2": "1 cup", "strInstructions": "1. Boil the onion."}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            (root / "config").mkdir()
            (root / "config/fuentes.json").write_text('{"sources": []}', "utf-8")
            (root / "entrada/themealdb").mkdir(parents=True)
            (root / "entrada/themealdb/7.json").write_text(json.dumps({"meals": [meal]}), "utf-8")
            (root / "bandeja/20261204-125117/themealdb").mkdir(parents=True)
            (root / "bandeja/20261204-125117/themealdb/7.json").write_text("{}", "utf-8")
            with mock.patch("cosecha.guard.ROOT", root):
                archived, summary = rehacer.rebuild("20261204-125117", {}, line_parser=parser)
            new = json.loads((root / "bandeja/20261204-125117/themealdb/7.json").read_text("utf-8"))
            self.assertEqual(new["steps"][0]["instruction"], "Boil the onion.")
            self.assertEqual(new["ingredients"][0]["quantity"], 0.5)
            self.assertTrue((root / archived / "bandeja/themealdb/7.json").exists())
            self.assertEqual(summary["themealdb"]["recipes"], 1)


class QueueAndSampleTest(unittest.TestCase):
    class Source:
        def __init__(self, offered):
            self.offered = offered

        def discover(self, client):
            return self.offered

    def test_queue_skips_done_and_caps(self):
        state = {"done": ["a"], "pending": [], "archive_complete": False}
        self.assertEqual(next_items(state, self.Source(["a", "b", "c", "b"]), None, 1), ["b"])
        self.assertEqual(state["pending"], ["b", "c"])

    def test_sample_fraction(self):
        self.assertEqual(estado.sample_fraction({"batches": 0}), 0.10)
        self.assertEqual(estado.sample_fraction({"batches": 10}), 0.05)



class ThirdReviewFixesTest(unittest.TestCase):
    """Third review of the rebuilt batches, 2026-12-06."""

    def test_tblsp_is_a_tablespoon(self):
        for line in ("2 tblsp Plain Flour", "1 tbls Olive Oil", "3 tblsps Sugar"):
            pred, confident = parse(line)
            self.assertEqual(pred["unit"], "cucharada", line)
            self.assertTrue(confident, line)
        self.assertEqual(parse("2 tblsp Plain Flour")[0]["name"], "plain flour")

    def test_leaf_used_as_wrapper_keeps_its_name(self):
        from cosecha.formato import leaf_name
        self.assertEqual(leaf_name({"unit": "hoja", "name": "plátano"}, "es"), "hoja de plátano")
        self.assertEqual(leaf_name({"unit": "hoja", "name": "banana"}, "en"), "banana leaf")
        self.assertEqual(leaf_name({"unit": "hoja", "name": "laurel"}, "es"), "laurel")
        self.assertEqual(leaf_name({"unit": "hoja", "name": "lechuga"}, "es"), "lechuga")
        self.assertEqual(leaf_name({"unit": "unidad", "name": "plátano"}, "es"), "plátano")
        self.assertEqual(leaf_name({"unit": "hoja", "name": "maíz"}, "es"), "hoja de maíz")  # tamales

    def test_glued_subtitles_become_their_own_steps(self):
        text = ("Es laboriosa.Manteca de achiote: para la masa y el rellenoPonemos la manteca a "
                "derretir. Reservamos.Masa de las hallacasEn un bol ponemos la harina.RellenoSellamos "
                "las carnes.")
        self.assertEqual(split_steps(text), [
            "Es laboriosa.",
            "Manteca de achiote: para la masa y el relleno. Ponemos la manteca a derretir. Reservamos.",
            "Masa de las hallacas: En un bol ponemos la harina.",
            "Relleno: Sellamos las carnes.",
        ])

    def test_brand_names_and_abbreviations_are_not_split(self):
        for text in ("Batir con la KitchenAid a velocidad media.", "Guardar el iPhone lejos.",
                     "Receta de EE.UU. Muy rica.", "Pesar 1.5 kg de harina."):
            self.assertEqual(split_steps(text), [text])




class ReviewFixesTest(unittest.TestCase):
    """Review of the first 270 recipes, 2026-12-06."""

    def test_trailing_amount_wins(self):
        self.assertEqual(prepare("1.5 l Cúrcuma molida 1 cucharadita"), ("1 cucharadita Cúrcuma molida", None))
        self.assertEqual(prepare("Salsa de soja cuatro cucharadas"), ("4 cucharadas Salsa de soja", None))
        self.assertEqual(prepare("400 ml Puerro un trozo de 4 cm"), ("1 trozo Puerro, de 4 cm", None))
        self.assertEqual(prepare("2 Romero fresco rama"), ("2 rama Romero fresco", None))

    def test_sizes_ranges_and_english_are_not_moved(self):
        self.assertEqual(prepare("100 g Dorada de ración de 600 g aproximadamente")[1], "two amounts in line")
        self.assertEqual(prepare("Chile en copos 1/2 o 1 cucharadita"), ("Chile en copos 1/2 o 1 cucharadita", None))
        self.assertEqual(prepare("2 cucharadas de mantequilla (unos 30 g)")[1], None)
        self.assertEqual(prepare("6 Limón en rodajas"), ("6 Limón en rodajas", None))
        self.assertEqual(prepare("2 Bay Leaves"), ("2 Bay Leaves", None))

    def test_two_amounts_go_to_doubts(self):
        from cosecha.troceo import parse_line
        out = parse_line("100 g Dorada de ración de 600 g aproximadamente", settings={"model": "m"})
        self.assertEqual(out["source"], "dudas")

    def test_changed_leading_number_is_caught(self):
        from cosecha.troceo import number_changed
        self.assertTrue(number_changed("2 Lima", 1))
        self.assertFalse(number_changed("2 Lima", 2))
        self.assertFalse(number_changed("1 ½ tbsp Soy Sauce", 1.5))
        self.assertFalse(number_changed("1 taza (200 g) de arroz", 200))
        self.assertFalse(number_changed("5 cl de ron", 50))
        self.assertFalse(number_changed("Sal", None))

    def test_mealdb_keeps_short_steps_and_joins_cut_lines(self):
        text = ("Soak for twenty-four hours:\r\n1 salted cod. Discard the water.\r\n"
                "Place in a blender:\r\n1 tomato, chopped\r\nDash of nutmeg\r\n"
                "Blend for a few seconds and pour the sauce over the fish, keep it\r\nwarm until serving.\r\nSet the cooked beef aside\r\n"
                "STEP 3 - STIR FRY\r\nCooking\r\n▢")
        self.assertEqual(split_instructions(text), [
            "Soak for twenty-four hours: 1 salted cod. Discard the water.",
            "Place in a blender: 1 tomato, chopped; Dash of nutmeg",
            "Blend for a few seconds and pour the sauce over the fish, keep it warm until serving.",
            "Set the cooked beef aside"])

    def test_junk_steps_and_foreign_foods(self):
        def parser(line, settings=None):
            return {"pred": {"quantity": 1.0, "unit": "unidad", "name": line, "note": None},
                    "source": "reglas", "problems": []}
        raw = {"item_id": "1", "url": "https://www.themealdb.com/meal/1", "title": "Beef Mechado",
               "language": "en", "ingredients": ["beef", "garlic", "onion", "potatoes"],
               "steps": ["Marinate the beef with soy, vinegar, ginger, sesame oil and sugar.",
                         "Serve with saffron rice.", "Share and enjoy!"]}
        final, doubts = build(raw, {"id": "s", "name": "S"}, "b", {}, line_parser=parser)
        self.assertEqual(len(final["steps"]), 2)
        self.assertIn("steps_mismatch", final["quality"]["flags"])
        self.assertIn("vinegar", doubts[-1]["problems"][0])
        raw["steps"] = ["Fry the beef with garlic, onion and potatoes, then add ginger.",
                        "En Directo al Paladar | Otra receta"]
        final, doubts = build(raw, {"id": "s", "name": "S"}, "b", {}, line_parser=parser)
        self.assertEqual(len(final["steps"]), 1)
        self.assertIn("ingredients_maybe_missing", final["quality"]["flags"])
        self.assertNotIn("steps_mismatch", final["quality"]["flags"])

    def test_abuela_tags_split_and_no_cuisine(self):
        from cosecha.adaptadores.recetas_abuela import RecetasDeLaAbuela
        row = {"Id": "45", "Nombre": "Ensalada tailandesa", "URL": "https://www.directoalpaladar.com/x",
               "Ingredientes": "2 Huevo", "Pasos": "Paso 1. Mezclar.", "Pais": "España",
               "Categoria": "", "Categoria 2": "Bajo en calorías, Sin grasa, Bajo en calorías"}
        raw = RecetasDeLaAbuela({}).to_raw(row, "45")
        self.assertIsNone(raw["cuisine"])
        self.assertEqual(raw["tags"], ["Bajo en calorías", "Sin grasa"])


class VitonicaListTest(unittest.TestCase):
    """The dataset slid the amounts of Vitonica rows up one line (D-058)."""

    def test_vitonica_rows_use_the_checked_list(self):
        from cosecha.adaptadores.recetas_abuela import RecetasDeLaAbuela
        row = {"Id": "42", "Nombre": "Ensalada de alubias blancas con tofu al curry",
               "URL": "https://www.vitonica.com/recetas-saludables/x",
               "Ingredientes": "275 g Tofu firme escurrido, 5 ml Mezcla de especias de curry 1 cucharadita, "
                               "400 g Salsa picante opcional, 1 Alubias blancas cocidas",
               "Pasos": "Paso 1. Escurrir."}
        raw = RecetasDeLaAbuela({}).to_raw(row, "42")
        self.assertIn("400 g Alubias blancas cocidas", raw["ingredients"])
        self.assertIn("2 ml Salsa picante opcional", raw["ingredients"])
        self.assertNotIn("400 g Salsa picante opcional", raw["ingredients"])

    def test_other_sources_keep_their_own_lines(self):
        from cosecha.adaptadores.recetas_abuela import RecetasDeLaAbuela
        row = {"Id": "42", "Nombre": "X", "URL": "https://www.elmueble.com/x",
               "Ingredientes": "2 Huevo", "Pasos": "Paso 1. Mezclar."}
        self.assertEqual(RecetasDeLaAbuela({}).to_raw(row, "42")["ingredients"], ["2 Huevo"])


class SecondReviewFixesTest(unittest.TestCase):
    """Second review of the rebuilt batches, 2026-12-06."""

    def test_directo_al_paladar_copies_are_set_aside(self):
        from cosecha.adaptadores.recetas_abuela import RecetasDeLaAbuela
        row = {"Id": "81", "Nombre": "Albóndigas", "URL": "https://www.directoalpaladar.com/recetas/x",
               "Ingredientes": "600 g Carne picada , 1 Huevo ", "Pasos": "Paso 1. Mezclar."}
        raw = RecetasDeLaAbuela({}).to_raw(row, "81")
        self.assertIn("directo-al-paladar", article_reason(raw))
        row["URL"] = "https://www.elmueble.com/x"
        self.assertIsNone(article_reason(RecetasDeLaAbuela({}).to_raw(row, "81")))

    def test_shifted_amounts_go_to_doubts(self):
        from cosecha.formato import shifted_suspect
        self.assertTrue(shifted_suspect("400 g Salsa picante opcional", {"quantity": 400, "unit": "gramo", "name": "salsa picante"}))
        self.assertTrue(shifted_suspect("15 Cebolla morada", {"quantity": 15, "unit": "unidad", "name": "cebolla morada"}))
        self.assertTrue(shifted_suspect("250 ml Tomate maduro", {"quantity": 250, "unit": "mililitro", "name": "tomate maduro"}))
        self.assertTrue(shifted_suspect("50 g Hierbas provenzales", {"quantity": 50, "unit": "gramo", "name": "hierbas provenzales"}))
        self.assertFalse(shifted_suspect("1 guindilla (opcional)", {"quantity": 1, "unit": "unidad", "name": "guindilla"}))
        self.assertFalse(shifted_suspect("100 ml de salsa de tomate", {"quantity": 100, "unit": "mililitro", "name": "salsa de tomate"}))
        self.assertFalse(shifted_suspect("4 tomates", {"quantity": 4, "unit": "unidad", "name": "tomate"}))

    def test_link_steps_from_any_site_are_dropped(self):
        from cosecha.formato import JUNK_STEP
        self.assertTrue(JUNK_STEP.match("En Vitónica | Medallones de alubias"))
        self.assertFalse(JUNK_STEP.match("En una sartén, calentar el aceite."))

    def test_comma_fragments_join_their_ingredient(self):
        self.assertEqual(split_list("100 ml de aceite de oliva, virgen extra, sal"),
                         ["100 ml de aceite de oliva, virgen extra", "sal"])

    def test_mealdb_subheading_joins_its_step(self):
        text = "Marinate the beef:\r\nStir together the soy sauce and pepper.\r\nAdd the beef."
        self.assertEqual(split_instructions(text),
                         ["Marinate the beef: Stir together the soy sauce and pepper.", "Add the beef."])


class RoundReviewFixesTest(unittest.TestCase):
    """Round review of 60 random recipes, 2026-12-07."""

    def test_two_seasonings_on_one_line_are_split(self):
        from cosecha.formato import split_seasonings
        self.assertEqual(split_seasonings(["Sal y aceite de oliva"]), ["Sal", "aceite de oliva"])
        self.assertEqual(split_seasonings(["Aceite de oliva y sal"]), ["Aceite de oliva", "sal"])
        self.assertEqual(split_seasonings(["sal y pimienta negra"]), ["sal", "pimienta negra"])
        self.assertEqual(split_seasonings(["Sal y pimienta al gusto"]),
                         ["Sal al gusto", "pimienta al gusto"])
        self.assertEqual(split_seasonings(["Salt and pepper"]), ["Salt", "pepper"])
        for line in ("Berros y tomates cherry", "2 cucharadas de sal y pimienta", "Lima, zumo y ralladura"):
            self.assertEqual(split_seasonings([line]), [line])

    def test_other_joined_foods_go_to_doubts(self):
        from cosecha.formato import joined_foods
        self.assertTrue(joined_foods("Berros y tomates cherry"))
        self.assertFalse(joined_foods("Aceite de oliva"))
        self.assertFalse(joined_foods("500 g Langostinos pelados y troceados"))
        self.assertFalse(joined_foods("Atún rojo (fresco y congelado)"))

    def test_bare_number_on_bulk_food_is_a_doubt(self):
        from cosecha.formato import unitless_bulk
        self.assertTrue(unitless_bulk("25 Salsa de ostras", {"quantity": 25, "unit": "unidad",
                                                              "name": "salsa de ostras"}))
        self.assertTrue(unitless_bulk("5 Chilli Powder", {"quantity": 5, "unit": "unidad",
                                                          "name": "chilli powder"}))
        self.assertTrue(unitless_bulk("6 parts Thyme", {"quantity": 6, "unit": "unidad", "name": "thyme"}))
        for raw, name in (("2 Huevo", "huevo"), ("1 Chicken Stock Cube", "chicken stock cube"),
                          ("2 Sausages", "sausage"), ("1 Salmón", "salmón"), ("3 Aguacates", "aguacate")):
            self.assertFalse(unitless_bulk(raw, {"quantity": 1, "unit": "unidad", "name": name}), raw)
        self.assertFalse(unitless_bulk("25 ml Salsa de ostras", {"quantity": 25, "unit": "mililitro",
                                                                 "name": "salsa de ostras"}))

    def test_build_splits_seasonings_and_flags_doubts(self):
        raw = {"item_id": "x", "title": "T", "url": "https://example.com/r", "language": "es",
               "ingredients": ["Sal y aceite de oliva", "25 Salsa de ostras", "2 Huevo"],
               "steps": ["Mezclar la sal, el aceite, la salsa y el huevo."]}

        def fake_parser(line, settings=None):
            pred, _ = parse(line)
            if not any(ch.isdigit() for ch in line):
                pred = {"quantity": None, "unit": None, "name": pred["name"], "note": None}
            return {"pred": pred, "source": "reglas", "problems": []}

        # not Directo al Paladar: there a bare 25 is grams (site fault, D-067)
        source = {"id": "themealdb", "name": "TheMealDB", "language": "es"}
        final, doubts = build(raw, source, "b", {}, line_parser=fake_parser)
        names = [i["name"] for i in final["ingredients"]]
        self.assertEqual(names[:2], ["sal", "aceite de oliva"])
        status = {i["raw_text"]: i["resolution"]["status"] for i in final["ingredients"]}
        self.assertEqual(status["25 Salsa de ostras"], "doubt")
        self.assertEqual(status["2 Huevo"], "ok")


class SlicesRuleTest(unittest.TestCase):
    """Second round review, 2026-12-07: cold cuts and cheese with a bare number."""

    def test_bare_number_on_sliced_food_is_a_doubt(self):
        from cosecha.formato import unitless_slices
        for raw, name in (("5 Jamón cocido", "jamón cocido"), ("8 Queso Gouda", "queso gouda"),
                          ("12 Bacon", "bacon"), ("4 Bacon", "bacon")):
            self.assertTrue(unitless_slices(raw, {"quantity": 5, "unit": "unidad", "name": name}), raw)

    def test_whole_pieces_and_written_units_are_left_alone(self):
        from cosecha.formato import unitless_slices
        for raw, name, unit in (("1 Ham Hock", "ham hock", "unidad"),
                                ("1 Paleta de jamón", "paleta de jamón", "unidad"),
                                ("4 lonchas de jamón", "jamón", "loncha"),
                                ("100g Bacon", "bacon", "gramo"),
                                ("2 Huevo", "huevo", "unidad"),
                                ("1 Queso crema", "queso crema", "unidad"),
                                ("Queso rallado", "queso rallado", None)):
            self.assertFalse(unitless_slices(raw, {"quantity": 1 if unit else None, "unit": unit,
                                                   "name": name}), raw)


class RoundReview3Test(unittest.TestCase):
    """Third round review, 2026-12-08: sliced/cloves/stalks, tiny volumes, list vs steps."""

    def test_sliced_word_does_not_exempt_cold_cuts(self):
        from cosecha.formato import unitless_slices
        for raw, name in (("2 sliced Bacon", "bacon"), ("2 sliced Cheese", "cheese")):
            self.assertTrue(unitless_slices(raw, {"quantity": 2, "unit": "unidad", "name": name}), raw)
        self.assertFalse(unitless_slices("6-8 slices Parma ham", {"quantity": 6, "unit": "rodaja",
                                                                  "name": "parma ham"}))

    def test_garlic_and_celery_without_clove_or_stalk_are_doubts(self):
        from cosecha.formato import unitless_cloves
        for raw, name in (("3 chopped Garlic", "garlic"), ("4 Apio", "apio"),
                          ("1 chopped Celery", "celery"), ("1 Ajo", "ajo")):
            self.assertTrue(unitless_cloves(raw, {"quantity": 1, "unit": "unidad", "name": name}), raw)
        for raw, name, unit in (("2 ajos tiernos", "ajo tierno", "unidad"),
                                ("2 sliced Garlic Clove", "garlic clove", "unidad"),
                                ("1 Celeriac", "celeriac", "unidad"),
                                ("2 Diente de ajo", "ajo", "diente"),
                                ("2 ramas de apio", "apio", "rama"),
                                ("1 tsp Garlic Powder", "garlic powder", "cucharadita")):
            self.assertFalse(unitless_cloves(raw, {"quantity": 1, "unit": unit, "name": name}), raw)

    def test_tiny_volume_of_a_main_food_is_a_doubt(self):
        from cosecha.formato import tiny_volume_suspect
        self.assertTrue(tiny_volume_suspect({"quantity": 3, "unit": "mililitro", "name": "claras de huevo"}))
        self.assertTrue(tiny_volume_suspect({"quantity": 5, "unit": "mililitro", "name": "leche"}))
        for name in ("cúrcuma molida", "vinagre de manzana", "esencia de vainilla", "mostaza"):
            self.assertFalse(tiny_volume_suspect({"quantity": 5, "unit": "mililitro", "name": name}), name)
        self.assertFalse(tiny_volume_suspect({"quantity": 300, "unit": "mililitro", "name": "claras de huevo"}))

    def test_steps_with_a_larger_count_send_the_line_to_doubts(self):
        def parser(line, settings=None):
            q, unit, name = line.split(" ", 2)
            return {"pred": {"quantity": float(q), "unit": unit, "name": name, "note": None},
                    "source": "reglas", "problems": []}
        raw = {"item_id": "1", "url": "https://www.themealdb.com/meal/1", "title": "T", "language": "en",
               "ingredients": ["1 unidad egg", "5 cucharada cornstarch"],
               "steps": ["Grate the cheese.", "Stir in: 6 eggs, beaten; 5 Tbs. Cornstarch"]}
        final, doubts = build(raw, {"id": "s", "name": "S"}, "b", {}, line_parser=parser)
        self.assertEqual(final["ingredients"][0]["resolution"]["status"], "doubt")
        self.assertEqual(final["ingredients"][1]["resolution"]["status"], "ok")
        self.assertEqual(doubts[0]["problems"], ["the steps say 6, the list says 1"])
        self.assertEqual(final["harvest"]["lines"], {"reglas": 1, "modelo": 0, "patron": 0, "dudas": 1})

    def test_same_or_smaller_count_in_steps_is_fine(self):
        from cosecha.formato import steps_count_mismatch
        egg = {"quantity": 2, "unit": "unidad", "name": "huevo", "language": "es"}
        self.assertIsNone(steps_count_mismatch(egg, ["Batimos los 2 huevos y reservamos 1 huevo."]))


class Decision052Test(unittest.TestCase):
    """D-052, 2026-12-09: fractions are not counts; every recipe carries a licence class."""

    def test_fractions_and_decimals_are_not_counts(self):
        from cosecha.formato import steps_count_mismatch
        egg = {"quantity": 0.5, "unit": "unidad", "name": "egg", "language": "en"}
        self.assertIsNone(steps_count_mismatch(egg, ["Brush with 1/2 egg, beaten."]))
        self.assertIsNone(steps_count_mismatch(egg, ["Add 1.5 eggs and 2,5 eggs."]))
        one = {"quantity": 1, "unit": "unidad", "name": "egg", "language": "en"}
        self.assertIsNotNone(steps_count_mismatch(one, ["Beat 6 eggs."]))

    def test_licence_class_for_filtering(self):
        from cosecha.licencias import license_class
        self.assertEqual(license_class("https://www.directoalpaladar.com/recetas/x"), "non_commercial")
        self.assertEqual(license_class("https://www.recetasgratis.net/receta-x"), "all_rights_reserved")
        self.assertEqual(license_class("https://www.bbcgoodfood.com/recipes/x"), "all_rights_reserved")
        self.assertEqual(license_class("https://www.themealdb.com/meal/1"), "api_terms")
        self.assertEqual(license_class("https://example.org/x"), "unknown")


class SecondLookTest(unittest.TestCase):
    """D-053: the model's second look at doubts, accepted only with certainty and evidence."""

    SETTINGS = {"model": "big", "second_model": "small"}

    def asker(self, answers):
        def ask(raw, model=None, settings=None, prompt=None, schema=None):
            self.assertIn("certain", schema["properties"])
            self.assertIn(raw, prompt)
            return dict(answers[model])
        return ask

    def ctx(self, steps, source="themealdb"):
        return {"lines": [], "steps": steps, "source_id": source, "language": "es"}

    def test_unit_found_in_the_steps_is_accepted(self):
        from cosecha.repaso import retry_doubt
        ans = {"quantity": 5, "unit": "loncha", "name": "jamón cocido", "note": "", "optional": False,
               "certain": True}
        got = retry_doubt("5 Jamón cocido", ["number without unit on a food usually sliced"],
                          self.ctx(["Ponemos las 5 lonchas de jamón cocido sobre el pan."]),
                          self.SETTINGS, asker=self.asker({"big": ans, "small": ans}))
        self.assertEqual(got[0]["unit"], "loncha")
        self.assertEqual(got[1], "steps")

    def test_invented_unit_or_uncertain_or_disagreeing_stays_in_doubts(self):
        from cosecha.repaso import retry_doubt
        base = {"quantity": 5, "unit": "loncha", "name": "jamón cocido", "note": "", "optional": False,
                "certain": True}
        problem = ["number without unit on a food usually sliced"]
        steps = self.ctx(["Montamos el sándwich."])
        self.assertIsNone(retry_doubt("5 Jamón cocido", problem, steps, self.SETTINGS,
                                      asker=self.asker({"big": base, "small": base})))
        unsure = {**base, "certain": False}
        good = self.ctx(["Ponemos las 5 lonchas."])
        self.assertIsNone(retry_doubt("5 Jamón cocido", problem, good, self.SETTINGS,
                                      asker=self.asker({"big": base, "small": unsure})))
        other = {**base, "quantity": 4}
        self.assertIsNone(retry_doubt("5 Jamón cocido", problem, good, self.SETTINGS,
                                      asker=self.asker({"big": base, "small": other})))
        unit = {**base, "unit": "unidad"}  # same reading again: the rule still rejects it
        self.assertIsNone(retry_doubt("5 Jamón cocido", problem, good, self.SETTINGS,
                                      asker=self.asker({"big": unit, "small": unit})))

    def test_some_doubts_are_never_retried(self):
        from cosecha.repaso import retry_doubt

        def boom(*a, **k):
            raise AssertionError("must not ask")
        for problem in ("two foods on one line", "the steps say 6, the list says 1"):
            self.assertIsNone(retry_doubt("1 egg", [problem], self.ctx([]), self.SETTINGS, asker=boom))
        self.assertIsNone(retry_doubt("1 egg", ["models disagree"], self.ctx([]), {"model": "big"},
                                      asker=boom))

    def test_suspect_line_number_needs_the_steps(self):
        from cosecha.repaso import retry_doubt
        ans = {"quantity": 3, "unit": "mililitro", "name": "claras de huevo", "note": "", "optional": False,
               "certain": True}
        self.assertIsNone(retry_doubt("3 ml Claras de huevo", ["very small volume for this food"],
                                      self.ctx(["Montamos las claras."], "recetas-de-la-abuela"),
                                      self.SETTINGS, asker=self.asker({"big": ans, "small": ans})))

    def test_build_uses_the_second_look_and_counts_it(self):
        def parser(line, settings=None):
            return {"pred": {"quantity": 2, "unit": "cucharada", "name": "miel", "note": None},
                    "source": "dudas", "problems": ["models disagree"]}

        def retry(raw, problems, context, settings):
            self.assertEqual(context["steps"], ["Añadimos la miel."])
            return {"quantity": 2, "unit": "cucharada", "name": "miel", "note": None}, "line"
        raw = {"item_id": "1", "url": "https://www.themealdb.com/meal/1", "title": "T", "language": "es",
               "ingredients": ["2 cucharadas de miel o sirope"], "steps": ["Añadimos la miel."]}
        final, doubts = build(raw, {"id": "s", "name": "S"}, "b", {}, line_parser=parser, retry=retry)
        self.assertEqual(doubts, [])
        res = final["ingredients"][0]["resolution"]
        self.assertEqual((res["status"], res["parsed_by"]), ("ok", "repaso"))
        self.assertEqual(res["retried"], {"problems": ["models disagree"], "evidence": "line"})
        self.assertEqual(final["harvest"]["lines"], {"reglas": 0, "modelo": 0, "patron": 0, "dudas": 0, "repaso": 1})
        self.assertIn("doubts_resolved_by_model", final["quality"]["flags"])


class SecondLookReviewTest(unittest.TestCase):
    """D-054: cases the first run of the second look accepted by mistake (2026-12-09)."""

    def look(self, raw, problem, answer, steps=()):
        from cosecha.repaso import retry_doubt
        ans = {"note": "", "optional": False, "certain": True, **answer}

        def ask(raw, model=None, settings=None, prompt=None, schema=None):
            return dict(ans)
        return retry_doubt(raw, [problem], {"lines": [], "steps": list(steps), "source_id": "x",
                                            "language": "es"},
                           {"model": "a", "second_model": "b"}, asker=ask)

    def test_measure_words_ranges_and_bulk_foods_stay_in_doubts(self):
        for raw, problem, q, name in (("5 cm de alga kombu", "unit not in line", 5, "alga kombu"),
                                      ("1 manojo de cebolletas", "unit not in line", 1, "cebolleta"),
                                      ("1 bunch Kale", "unit not in line", 1, "kale"),
                                      ("1 poco de pimienta", "unit not in line", 1, "pimienta"),
                                      ("6-8 slices Parma ham", "models disagree", 6, "parma ham"),
                                      ("1 Gochujang", "amount dropped", 1, "gochujang"),
                                      ("1 Esencia de vainilla", "amount dropped", 1, "esencia de vainilla"),
                                      ("4 Parsley", "amount dropped", 4, "parsley"),
                                      ("1 Laurel", "unit not in line", 1, "laurel")):
            self.assertIsNone(self.look(raw, problem, {"quantity": q, "unit": "unidad", "name": name}), raw)

    def test_half_words_keep_their_amount(self):
        self.assertIsNone(self.look("Media cebolla", "amount dropped",
                                    {"quantity": 0, "unit": "", "name": "cebolla"}))

    def test_plain_whole_pieces_still_pass(self):
        got = self.look("2 Zanahoria", "amount dropped", {"quantity": 2, "unit": "unidad", "name": "zanahoria"})
        self.assertEqual(got[1], "line")
        got = self.look("Perejil fresco", "models disagree", {"quantity": 0, "unit": "", "name": "perejil"})
        self.assertEqual(got[0]["quantity"], None)

    def test_herbs_and_condiments_with_a_bare_number_are_doubts(self):
        from cosecha.formato import unitless_bulk
        for raw, name in (("1 Perejil fresco", "perejil fresco"), ("1 Pan rallado", "pan rallado"),
                          ("1 Alubias blancas cocidas", "alubias blancas cocidas"), ("1 Ginger", "ginger")):
            self.assertTrue(unitless_bulk(raw, {"quantity": 1, "unit": "unidad", "name": name}), raw)
        self.assertFalse(unitless_bulk("1 lata de alubias", {"quantity": 1, "unit": "unidad",
                                                             "name": "alubias"}))


class ReservedFilterTest(unittest.TestCase):
    """D-055: unknown licences count as all rights reserved when filtering."""

    def test_reserved_classes(self):
        from cosecha.licencias import is_reserved
        for cls in ("all_rights_reserved", "unknown", None):
            self.assertTrue(is_reserved(cls), cls)
        for cls in ("open", "non_commercial", "api_terms"):
            self.assertFalse(is_reserved(cls), cls)


class SlicedBreadTest(unittest.TestCase):
    """D-056: a bare number on sliced bread is slices, not loaves: doubt."""

    def test_sliced_bread(self):
        from cosecha.formato import unitless_slices
        for raw, name in (("3 Pan de molde", "pan de molde"), ("2 Bread", "bread"),
                          ("3 sliced thinly Bread", "bread")):
            self.assertTrue(unitless_slices(raw, {"quantity": 2, "unit": "unidad", "name": name}), raw)
        for raw, name in (("2 small Naan Bread", "naan bread"), ("1 Breadfruit", "breadfruit"),
                          ("1 Pan baguette", "pan baguette"), ("2 Burger Buns", "burger buns")):
            self.assertFalse(unitless_slices(raw, {"quantity": 1, "unit": "unidad", "name": name}), raw)


class ClaudeReviewTest(unittest.TestCase):
    """D-057: Claude's reviewed answers for doubtful lines, applied on every build."""

    RAW = {"item_id": "1", "url": "https://www.themealdb.com/meal/1", "title": "Stew",
           "language": "en",
           "ingredients": ["2 Bay Leaf", "1 Celery", "1 a 2", "4 Parsley", "1 unidad beef"],
           "steps": ["Cook the beef with the bay leaf, celery and parsley."]}

    @staticmethod
    def parser(line, settings=None):
        if line.startswith("1 unidad"):
            return {"pred": {"quantity": 1.0, "unit": "unidad", "name": "beef", "note": None},
                    "source": "reglas", "problems": []}
        return {"pred": {}, "source": "dudas", "problems": ["models disagree"]}

    def corrections(self):
        from cosecha.revision import check_entry
        entries = [
            {"source": "s", "title": "Stew", "raw_text": "2 Bay Leaf", "action": "fix",
             "items": [{"quantity": 2, "unit": "hoja", "name": "bay leaf"}], "reason": "hojas"},
            {"source": "s", "title": "Stew", "raw_text": "1 Celery", "action": "fix",
             "items": [{"quantity": 1, "unit": "rama", "name": "celery"},
                       {"quantity": None, "unit": None, "name": "salt", "note": "test split"}],
             "reason": "rama"},
            {"source": "s", "title": "Stew", "raw_text": "1 a 2", "action": "drop", "reason": "trozo"},
            {"source": "s", "title": "Stew", "raw_text": "4 Parsley", "action": "manual", "reason": "?"},
        ]
        for entry in entries:
            self.assertEqual(check_entry(entry), [])
        index = {}
        for entry in entries:
            index.setdefault((entry["source"], entry["title"], entry["raw_text"]), []).append(entry)
        return index

    def test_fix_split_drop_and_manual(self):
        calls = []

        def retry(raw, problems, context, settings):
            calls.append(raw)
            return None

        final, doubts = build(self.RAW, {"id": "s", "name": "S"}, "b", {}, line_parser=self.parser,
                              retry=retry, corrections=self.corrections())
        self.assertEqual(calls, [])  # reviewed lines never go to the local model again
        names = [(i["sort_order"], i["name"], i["unit"]) for i in final["ingredients"]]
        self.assertEqual(names, [(1, "bay leaf", "hoja"), (2, "celery", "rama"), (3, "salt", None),
                                 (4, None, None), (5, "beef", "unidad")])
        self.assertEqual(final["ingredients"][0]["resolution"]["parsed_by"], "claude")
        self.assertEqual(final["ingredients"][0]["resolution"]["status"], "ok")
        self.assertEqual(len(doubts), 1)
        self.assertEqual(doubts[0]["raw_text"], "4 Parsley")
        self.assertEqual(doubts[0]["sort_order"], 4)  # renumbered after the split and the drop
        self.assertTrue(doubts[0]["manual_review"])
        self.assertTrue(final["ingredients"][3]["resolution"]["manual_review"])
        flags = final["quality"]["flags"]
        self.assertIn("reviewed_by_claude", flags)
        self.assertIn("manual_review", flags)
        self.assertIn("has_doubts", flags)
        self.assertEqual(final["harvest"]["lines"]["claude"], 3)
        self.assertEqual(final["harvest"]["lines"]["dudas"], 1)

    def test_no_doubts_left_clears_the_flag(self):
        corrections = self.corrections()
        corrections[("s", "Stew", "4 Parsley")][0].update(
            action="fix", items=[{"quantity": 4, "unit": "rama", "name": "parsley"}])
        final, doubts = build(self.RAW, {"id": "s", "name": "S"}, "b", {}, line_parser=self.parser,
                              corrections=corrections)
        self.assertEqual(doubts, [])
        self.assertNotIn("has_doubts", final["quality"]["flags"])

    def test_bad_entries_are_refused(self):
        from cosecha.revision import check_entry
        self.assertTrue(check_entry({"source": "s", "title": "T", "raw_text": "x", "action": "fix",
                                     "items": [{"quantity": 2, "unit": "manojo", "name": "x"}],
                                     "reason": "r"}))
        self.assertTrue(check_entry({"source": "s", "title": "T", "raw_text": None, "action": "drop",
                                     "reason": "r", "problem": "steps"}))
        self.assertTrue(check_entry({"source": "s", "title": "T", "raw_text": "x", "action": "fix",
                                     "items": [{"quantity": 2, "unit": None, "name": "x"}],
                                     "reason": "r"}))

    def test_discard_whole_recipe_and_who_decided(self):
        from cosecha.revision import check_entry, discard_reason
        entry = {"source": "s", "title": "Stew", "raw_text": None, "action": "discard",
                 "problem": "steps use foods", "reason": "pasos de otro plato", "by": "enrique"}
        self.assertEqual(check_entry(entry), [])
        index = {("s", "Stew", None): [entry]}
        self.assertIn("pasos de otro plato", discard_reason(index, "s", "Stew"))
        self.assertIn("enrique", discard_reason(index, "s", "Stew"))
        self.assertIsNone(discard_reason(index, "s", "Other"))
        self.assertIsNone(discard_reason(None, "s", "Stew"))
        corrections = self.corrections()
        corrections[("s", "Stew", "2 Bay Leaf")][0]["by"] = "enrique"
        final, _ = build(self.RAW, {"id": "s", "name": "S"}, "b", {}, line_parser=self.parser,
                         corrections=corrections)
        self.assertEqual(final["ingredients"][0]["resolution"]["reviewed"]["by"], "enrique")
        self.assertEqual(final["ingredients"][1]["resolution"]["reviewed"]["by"], "claude")

    def test_batch6_yanuq_fragments_and_cut_amounts(self):
        from cosecha.formato import cut_off
        self.assertTrue(cut_off("Ralladura de ½"))
        self.assertFalse(cut_off("Ralladura de ½ limón"))
        self.assertFalse(cut_off("Jugo de 1 limón"))
        self.assertEqual(split_list("Higos, pelados y partidos por mitad,longitudinalmente,Aceite,"
                                    "la cantidad necesaria,180 g de queso crema,suave a temperatura de ambiente,"
                                    "Galletas Oreo,trituradas"),
                         ["Higos, pelados y partidos por mitad, longitudinalmente",
                          "Aceite, la cantidad necesaria",
                          "180 g de queso crema, suave a temperatura de ambiente",
                          "Galletas Oreo, trituradas"])

    def test_cut_off_lines_and_yanuq_fragments(self):
        from cosecha.formato import cut_off
        self.assertTrue(cut_off("4 cucharaditas de jugo de"))
        self.assertTrue(cut_off("½ cucharadita de ralladura de"))
        self.assertFalse(cut_off("1 cucharadita de jugo de limón"))
        self.assertEqual(split_list("2 pimientos verdes, grandes, sin venas,Orégano seco, al gusto,"
                                    "1 diente de ajo, finamente picado,Leche de soja, cantidad necesaria,Sal,"
                                    "1 taza de yogurt, light"),
                         ["2 pimientos verdes, grandes, sin venas", "Orégano seco, al gusto",
                          "1 diente de ajo, finamente picado", "Leche de soja, cantidad necesaria", "Sal",
                          "1 taza de yogurt, light"])

    def test_yanuq_bare_comma_lists_line_steps_and_mojibake(self):
        from cosecha.adaptadores.recetas_abuela import fix_mojibake
        self.assertEqual(split_list("4 filetes de pechuga de pollo, sin piel,1 cebolla, finamente picada,"
                                    "Opcional: nueces o pecanas picadas, pasas,2,5 kg de papa,Sal"),
                         ["4 filetes de pechuga de pollo, sin piel", "1 cebolla, finamente picada",
                          "Opcional: nueces o pecanas picadas, pasas", "2,5 kg de papa", "Sal"])
        self.assertEqual(abuela_steps(" En un bol, mezclar la piña, peras y uvas.\nServir.\n\nTiempo: 30 minutos\n"),
                         ["En un bol, mezclar la piña, peras y uvas.", "Servir.", "Tiempo: 30 minutos"])
        self.assertEqual(abuela_steps("Mezclar la harina, el azúcar y la canela."),
                         ["Mezclar la harina, el azúcar y la canela."])
        self.assertEqual(abuela_steps("['Uno, con coma.', 'Dos.']"), ["Uno, con coma.", "Dos."])
        self.assertEqual(fix_mojibake("ajÃ\xad panca, limÃ³n"), "ají panca, limón")
        self.assertEqual(fix_mojibake("Ação normal: café"), "Ação normal: café")

    def test_yanuq_non_step_lines(self):
        from cosecha.adaptadores.recetas_abuela import clean_yanuq_steps
        steps = ["Precalentar el horno.", "Armado:", "Hornear 20 minutos.", "Servir.", "6 personas",
                 "Tiempo de Preparación: 40 minutos", "Carbohidratos 12.5 gr.", "Receta de la Sra. Teresa Ocampo",
                 "Prepara otros postres con manzanas:", "Budín de manzanas", "Cheesecake de manzanas"]
        self.assertEqual(clean_yanuq_steps(steps),
                         (["Precalentar el horno.", "Armado:", "Hornear 20 minutos.", "Servir."],
                          "40 minutos", "6 personas"))
        self.assertEqual(clean_yanuq_steps(["Mezclar.", "Maridaje", "Tempranillo"])[0], ["Mezclar."])
        self.assertEqual(clean_yanuq_steps(["Decorar.", "4 personas", "270 calorías"]), (["Decorar."], None, "4 personas"))


class WikilibrosTest(unittest.TestCase):
    SOPA = """{{Artes culinarias/Datos de receta
|comensales = 5
|tiempo = 5 (min)
|dificultad = 1
|ingredientes =
* 2 {{ing|zanahoria}}s
* 1 vaso grande de {{ing|vino|vino blanco}}
* {{vaso|1}} de arroz redondo
* Opcionales: {{ing|apio}}, {{ing|perejil}}
|procedimiento=
# Limpia los ingredientes y pélalos.<ref name=size>Nota al pie.</ref>
# Corta los vegetales [[w:Chiffonade|en tiras]].
sigue el mismo paso.
}}
{{Artes culinarias/Trucos|Un truco.}}
[[Categoría:Recetas]]
[[Categoría:Sopas|Sopa]]"""
    ALFARNATE = """{{Navegar|libro=Artes culinarias/Recetas/Platos típicos de Alfarnate
|actual=Aceitunas aliñadas
}}
== Ingredientes ==
* 2 kg. de aceitunas partidas.
* Una cucharadita de pimienta.

== Preparación ==
A las aceitunas se les cambia el agua.
Cuando están bien escurridas se echa la sal.

Se guardan en tarros.

[[Categoría:Recetas|{{subp}}]]"""

    def test_template_recipe(self):
        from cosecha.adaptadores.wikilibros import Wikilibros
        raw = Wikilibros({}).to_raw({"url": "https://es.wikibooks.org/wiki/x", "path":
                                     "Artes_culinarias/Recetas/Sopa_juliana", "wikitext": self.SOPA}, "x")
        self.assertEqual(raw["title"], "Sopa juliana")
        self.assertEqual(raw["ingredients"], ["2 zanahorias", "1 vaso grande de vino blanco",
                                              "1 vaso de arroz redondo", "Opcionales: apio, perejil"])
        self.assertEqual(raw["steps"], ["Limpia los ingredientes y pélalos.",
                                        "Corta los vegetales en tiras. sigue el mismo paso."])
        self.assertEqual((raw["servings_raw"], raw["time_raw"], raw["difficulty_raw"]), ("5", "5 min", "baja"))
        self.assertEqual(raw["tags"], ["Sopas"])

    def test_sections_recipe_and_placeholders(self):
        from cosecha.adaptadores.wikilibros import Wikilibros, _value, is_recipe_path
        raw = Wikilibros({}).to_raw({"url": "u", "path": "Artes_culinarias/Recetas/Platos_típicos_de_Alfarnate/"
                                     "Aceitunas_aliñadas", "wikitext": self.ALFARNATE}, "x")
        self.assertEqual(raw["ingredients"], ["2 kg. de aceitunas partidas", "Una cucharadita de pimienta"])
        self.assertEqual(raw["steps"], ["A las aceitunas se les cambia el agua. Cuando están bien escurridas "
                                        "se echa la sal.", "Se guardan en tarros."])
        self.assertIsNone(_value("Tiempo de preparación (min)"))
        self.assertEqual(_value("= 1 hora aproximadamente."), "1 hora aproximadamente.")
        self.assertFalse(is_recipe_path("Artes_culinarias/Recetas/A"))
        self.assertFalse(is_recipe_path("Usuario:X/Recetario/Y"))
        self.assertTrue(is_recipe_path("Artes_culinarias/Recetas/Ajiaco"))
        self.assertIsNone(Wikilibros({}).to_raw({"url": "u", "path": "p", "wikitext": "Solo texto."}, "x"))

    def test_discover_pages_with_pagefrom(self):
        from cosecha.adaptadores.wikilibros import Wikilibros

        class Fake:
            def __init__(self):
                self.urls = []

            def get(self, url):
                self.urls.append(url)
                if "pagefrom" not in url:
                    return ('<a href="/wiki/Artes_culinarias/Recetas/Alaj%C3%BA">x</a>'
                            '<a href="/wiki/Artes_culinarias/Recetas/A">A</a>'
                            '<a href="/wiki/Usuario:X/Recetario/Y">u</a>'
                            '<a href="/w/index.php?title=Categor%C3%ADa:Recetas&amp;pagefrom=Alaj%C3%BA&amp;useparsoid=0">p</a>'
                            '<a href="/w/index.php?title=Categor%C3%ADa:Recetas&amp;pagefrom=Bacalao%0A'
                            'Artes+culinarias%2FRecetas%2FBacalao#mw-pages">página siguiente</a>'
                            '<a href="//es.wikibooks.org/w/index.php?title=Categor%C3%ADa:Recetas&amp;pagefrom=Alaj%C3%BA'
                            '&amp;mobileaction=toggle_view_mobile">m</a>').encode()
                return '<a href="/wiki/Artes_culinarias/Recetas/Bacalao_meneao">b</a>'.encode()

        fake = Fake()
        self.assertEqual(Wikilibros({}).discover(fake), ["Artes_culinarias/Recetas/Alajú",
                                                         "Artes_culinarias/Recetas/Bacalao_meneao"])
        self.assertTrue(fake.urls[1].startswith("https://es.wikibooks.org/wiki/Categor%C3%ADa:Recetas?pagefrom="))

    def test_hand_numbered_procedure(self):
        from cosecha.adaptadores.wikilibros import Wikilibros
        text = ("{{Artes culinarias/Datos de receta\n|comensales=4\n|ingredientes=\n* 500 g de judías\n"
                "|procedimiento=\n1. Poner a remojo las judías.\n\n 2. Lavar y\nescurrir.\n}}")
        raw = Wikilibros({}).to_raw({"url": "u", "path": "Artes_culinarias/Recetas/Potaje", "wikitext": text}, "x")
        self.assertEqual(raw["steps"], ["Poner a remojo las judías.", "Lavar y escurrir."])


class RecetasCocinaTest(unittest.TestCase):
    def test_colombian_lines_and_see_recipe(self):
        from cosecha.adaptadores.recetas_cocina import RecetasCocina
        row = {"title": "Arepa con Camarones y Hogao",
               "url": "https://www.mycolombianrecipes.com/es/arepa-con-camarones-y-hogao/",
               "ingredients": "2 arepas asadas\n12 camarones medianos\nSal y pimienta\n"
                              "2 tazas de hogao Mira la receta\n1 taza de salsa de aliños ver la receta aquí\n"
                              "8 patacones receta aquí\n1 receta de carne desmechada\n",
               "steps": "Sazone los camarones.\nPonga la mezcla sobre las arepas.", "uuid": "x"}
        raw = RecetasCocina({}).to_raw(row, "id1")
        self.assertEqual(raw["title"], "Arepa con Camarones y Hogao")
        self.assertEqual(raw["ingredients"], ["2 arepas asadas", "12 camarones medianos",
                                              "Sal y pimienta", "2 tazas de hogao",
                                              "1 taza de salsa de aliños", "8 patacones",
                                              "1 receta de carne desmechada"])
        self.assertEqual(raw["steps"], ["Sazone los camarones.", "Ponga la mezcla sobre las arepas."])

    def test_nestle_space_runs_and_numbered_steps(self):
        from cosecha.adaptadores.recetas_cocina import RecetasCocina
        row = {"title": "Receta de arroz con leche ¡Disfrútalo!", "url": "https://www.recetasnestle.com.co/recetas/arroz-con-leche",
               "ingredients": "   2  tazas de agua (500 ml)      1  taza de arroz  (250 g)      "
                              "1 astilla de canela (5 g)      1 sobre de CALDO MAGGI® (9 g)  ",
               "steps": "    1.  En una olla, pon a cocinar 15 minutos el agua.                  "
                        "2.  Agrega la leche.                  3.  Sirve.", "uuid": ""}
        raw = RecetasCocina({}).to_raw(row, "id2")
        self.assertEqual(raw["ingredients"], ["2 tazas de agua (500 ml)", "1 taza de arroz (250 g)",
                                              "1 astilla de canela (5 g)", "1 sobre de CALDO MAGGI (9 g)"])
        self.assertEqual(raw["title"], "Arroz con leche")
        self.assertEqual(raw["steps"], ["En una olla, pon a cocinar 15 minutos el agua.",
                                        "Agrega la leche.", "Sirve."])

    def test_glued_sites_and_url_ids(self):
        from cosecha.adaptadores.recetas_cocina import RecetasCocina, item_id_of, norm_url
        row = {"title": "", "url": "https://www.recetas.com/receta-de-Cintas-a-la-crema-2067.html",
               "ingredients": "800 gr. de cintas 150 gr. de bacon Sal", "steps": "Cintas Cocinar."}
        # D-070: glued sites come in as text blocks for the sections stage, not as lists
        raw = RecetasCocina({}).to_raw(row, "id3")
        self.assertEqual((raw["ingredients"], raw["steps"]), ([], []))
        self.assertEqual(raw["ingredients_text"], "800 gr. de cintas 150 gr. de bacon Sal")
        self.assertTrue(raw["title_in_steps"])
        self.assertEqual(norm_url("https://www.recetasnestle.com.co/recetas/a/?x=1"),
                         "recetasnestle.com.co/recetas/a")
        self.assertEqual(item_id_of("http://recetasnestle.com.co/recetas/a"),
                         item_id_of("https://www.recetasnestle.com.co/recetas/a/"))


class WikilibrosUnmarkedTest(unittest.TestCase):
    def test_unmarked_ingredient_lines_and_hints(self):
        from cosecha.adaptadores.wikilibros import Wikilibros
        text = """{{Artes culinarias/Datos de receta
|comensales = Nº de comensales
|tiempo = Tiempo de preparación 10 (min)
|dificultad = Dificultad (1 a 5)
|ingredientes =
3 {{ing|Huevo}}s
50 gramos de {{ing|manteca}}
125g de {{w|flor de jamaica}}
|procedimiento =
El {{ing|agua}} se {{coc|entibia}} con un {{ute|paño}}.
}}"""
        raw = Wikilibros({}).to_raw({"url": "u", "path": "Artes_culinarias/Recetas/Acemita",
                                     "wikitext": text}, "x")
        self.assertEqual(raw["ingredients"], ["3 Huevos", "50 gramos de manteca",
                                              "125g de flor de jamaica"])
        self.assertEqual(raw["steps"], ["El agua se entibia con un paño."])
        self.assertEqual(raw["time_raw"], "10 min")
        self.assertIsNone(raw["servings_raw"])
        self.assertIsNone(raw["difficulty_raw"])


class BatchSevenUnitsTest(unittest.TestCase):
    def test_libras_k_and_cc(self):
        from cosecha.reglas import unit_written
        self.assertEqual(parse("2 libras de carne de res")[0]["unit"], "libra")
        self.assertEqual(parse("½ k (1 lb) de carne molida de res")[0]["unit"], "kilogramo")
        pred = parse("250 c.c.de aceite")[0]
        self.assertEqual((pred["unit"], pred["name"]), ("mililitro", "aceite"))
        self.assertEqual(parse("1 kiwi")[0]["unit"], "unidad")
        self.assertTrue(unit_written("5 tajadas de tocino", "loncha"))
        self.assertTrue(unit_written("50 c.c. de agua", "mililitro"))


class BatchesSevenToNineCausesTest(unittest.TestCase):
    """D-066: causes that repeated across the 374 doubts of batches 7-9."""

    def test_mixed_amounts(self):
        from cosecha.troceo import number_changed
        self.assertEqual(parse("1 ½ cucharadita de sal")[0]["quantity"], 1.5)
        self.assertEqual(parse("1 y ½ tazas de harina")[0]["quantity"], 1.5)
        self.assertEqual(parse("1-1 / 4 libras de carne")[0]["quantity"], 1.25)
        self.assertEqual(parse("2-1/2 cups flour")[0]["quantity"], 2.5)
        self.assertEqual(parse("12/4 x")[0]["quantity"], 3.0)
        self.assertFalse(number_changed("1 litro y medio de agua", 1.5))
        self.assertFalse(number_changed("1-1 / 4 libras de carne", 1.25))

    def test_new_unit_words(self):
        from cosecha.reglas import unit_written
        self.assertEqual(parse("3 cans tomatoes")[0]["unit"], "lata")
        self.assertEqual(parse("2 tallos de apio")[0]["unit"], "rama")
        self.assertEqual(parse("1 sobre de levadura")[0]["unit"], "paquete")
        self.assertEqual(parse("2 Litres water")[0]["unit"], "litro")
        self.assertTrue(unit_written("3 tajadas de plátano", "rodaja"))
        self.assertTrue(unit_written("4 tiras de tocino", "loncha"))

    def test_joined_foods_ignores_preparation_words(self):
        from cosecha.formato import joined_foods, split_seasonings
        self.assertFalse(joined_foods("Cebolla pelada y picada"))
        self.assertFalse(joined_foods("Queso parmesano y más para servir"))
        self.assertFalse(joined_foods("Red Pepper, Sliced and Seeded"))
        self.assertFalse(joined_foods("½ cebolla y ajo"))
        self.assertTrue(joined_foods("Berros y tomates cherry"))
        self.assertEqual(split_seasonings(["Sal y pimienta a su gusto"]),
                         ["Sal a su gusto", "pimienta a su gusto"])

    def test_colombian_pimenton_is_a_piece(self):
        from cosecha.formato import unitless_bulk
        pred = {"quantity": 1, "unit": "unidad", "name": "pimentón rojo"}
        self.assertFalse(unitless_bulk("1 pimentón rojo", pred, "recetas-cocina"))
        self.assertTrue(unitless_bulk("1 pimentón rojo", pred, "directo-al-paladar"))
        self.assertTrue(unitless_bulk("1 pimentón dulce", {**pred, "name": "pimentón dulce"}, "recetas-cocina"))

    def test_recetas_cocina_typos(self):
        from cosecha.adaptadores.recetas_cocina import tidy
        self.assertEqual(tidy("2 to mates maduros"), "2 tomates maduros")
        self.assertEqual(tidy("1 Pimientuón rojo"), "1 Pimentón rojo")

    def test_recipe_title_with_article_words_is_kept(self):
        from cosecha.articulos import article_reason
        raw = {"title": "Passata di pomodoro: receta casera del puré de tomate italiano, en qué se "
                        "diferencia del triturado y cómo usarla",
               "ingredients": ["2kg Tomate", "Sal", "Albahaca"], "steps": ["Lavar", "Cocer", "Pasar"]}
        self.assertIsNone(article_reason(raw))
        self.assertIsNotNone(article_reason({**raw, "title": "9 trucos para el arroz"}))


class PatternsTest(unittest.TestCase):
    """Batches 7-9: doubts that match a pattern Enrique approved are settled by it (D-067)."""

    CASES = [
        # (line, problems, source, main-model pred or None, quantity, unit, name, note)
        ("1 Laurel", ["unit not in line"], "directo-al-paladar", None, 1, "hoja", "laurel", None),
        ("5 Bay Leaves", ["models disagree"], "themealdb", None, 5, "hoja", "bay leaves", None),
        ("5 Apio", ["number without unit"], "directo-al-paladar", None, 5, "rama", "apio", None),
        ("3 finely chopped Garlic", ["x"], "themealdb", None, 3, "diente", "garlic", "finely chopped"),
        ("3 Thyme", ["amount dropped"], "themealdb", None, 3, "rama", "thyme", None),
        ("Zest of 1 Orange", ["x"], "themealdb", None, 1, "unidad", "orange", "zest"),
        ("1/2 Zumo de lima", ["x"], "directo-al-paladar", None, 0.5, "unidad", "lima", "zumo"),
        ("Ralladura de ½ limón", ["models disagree"], "recetas-cocina", None, 0.5, "unidad", "limón", "ralladura"),
        ("Splash Olive Oil", ["models disagree"], "themealdb", None, 1, "chorro", "olive oil", None),
        ("Dash Salt", ["models disagree"], "themealdb", None, 1, "pizca", "salt", None),
        ("1 bunch Kale", ["unit not in line"], "themealdb", None, None, None, "kale", "1 bunch"),
        ("5 tazones de agua", ["unit not in line"], "wikilibros", None, None, None, "agua", "5 tazones"),
        ("150 Tomate triturado", ["unit not in line"], "directo-al-paladar", None, 150, "gramo",
         "tomate triturado", "«150» sin unidad en la web"),
        ("2 o 3 dientes de ajo", ["two amounts in line"], "wikilibros", None, 2, "diente", "ajo", "2 a 3"),
        ("Dientes de ajo, de 1 a 3", ["models disagree"], "wikilibros", None, 1, "diente", "ajo", "1 a 3"),
        ("1 ½ - 2 libra de rabo o cola de res", ["models disagree"], "recetas-cocina", None, 1.5, "libra",
         "rabo", "1 ½ a 2; o cola de res"),
        ("2 (460g) Chicken Legs", ["models disagree"], "themealdb", None, 2, "unidad", "chicken legs",
         "460 g en total"),
        ("3 rashers (100g) chopped dry-cured Bacon", ["x"], "themealdb", None, 100, "gramo",
         "dry-cured bacon", "3 rashers; chopped"),
        ("1 lengua de res de 3 a 4 libras", ["models disagree"], "recetas-cocina", None, 1, "unidad",
         "lengua de res", "3 a 4 libras"),
        ("1 copa de vodka (2,5 cl)", ["models disagree"], "wikilibros", None, 25, "mililitro", "vodka", "1 copa"),
        ("8 Bacon", ["x"], "themealdb", None, 8, "loncha", "bacon", None),
        ("12 rebanadas de queso mozzarella", ["models disagree"], "recetas-cocina", None, 12, "loncha",
         "queso mozzarella", None),
        ("4 Clavo de olor", ["number changed"], "directo-al-paladar", None, 4, "unidad", "clavo de olor", None),
        ("½ pimentón rojo picado", ["amount dropped"], "recetas-cocina", None, 0.5, "unidad",
         "pimentón rojo", "picado"),
        ("7 Egg Yolks", ["models disagree"], "themealdb", None, 7, "unidad", "egg yolks", None),
        ("500 k (1 lb) de fresas, limpias", ["unit not in line"], "recetas-de-la-abuela", None, 500,
         "gramo", "fresas", "1 lb; limpias"),
        ("1-1 / 4 libras de pechugas de pollo sin piel", ["number changed"], "recetas-cocina", None, 1.25,
         "libra", "pechugas de pollo", "sin piel"),
        ("1/2 cuchjaradita de sazonador", ["unit not in line"], "wikilibros", None, 0.5, "cucharadita",
         "sazonador", None),
        ("Sal en escamas", ["models disagree"], "directo-al-paladar",
         {"quantity": None, "unit": None, "name": "sal en escamas", "note": None}, None, None,
         "sal en escamas", None),
    ]
    LEFT = [
        ("5 Menta", ["unit not in line"], "directo-al-paladar"),  # dried mint in the steps
        ("1 ajo (rojo)", ["x"], "wikilibros"),
        ("10 Masa filo", ["amount dropped"], "directo-al-paladar"),
        ("2 cubitos de caldo de pollo o vegetales", ["x"], "recetas-cocina"),
        ("150 Cebollitas encurtidas", ["x"], "themealdb"),  # grams only on Directo al Paladar
        ("½", ["bad name"], "recetas-de-la-abuela"),
        ("3 a 4 cucharadas de", ["line cut off"], "recetas-de-la-abuela"),
        ("¾ + 1 cucharadita de taza de azúcar", ["number changed"], "recetas-de-la-abuela"),
        ("2 Pimentón", ["x"], "directo-al-paladar"),  # paprika in Spain
        ("Una cabeza de ajos (unos enteros)", ["models disagree"], "wikilibros"),
    ]

    def test_patterns_settle_the_approved_cases(self):
        from cosecha.patrones import settle
        for line, problems, source, pred, q, unit, name, note in self.CASES:
            answer = settle(line, pred, problems, source)
            self.assertIsNotNone(answer, line)
            got = answer[0]
            self.assertEqual((got["quantity"], got["unit"], got["name"], got["note"]),
                             (None if q is None else float(q), unit, name, note), line)

    def test_anything_else_stays_a_doubt(self):
        from cosecha.patrones import settle
        for line, problems, source in self.LEFT:
            self.assertIsNone(settle(line, None, problems, source), line)

    def test_spice_lists_and_water_are_split(self):
        from cosecha.formato import split_seasonings
        self.assertEqual(split_seasonings(["Sal, pimienta y comino al gusto"]),
                         ["Sal al gusto", "pimienta al gusto", "comino al gusto"])
        self.assertEqual(split_seasonings(["Sal y pimienta negro al gusto"]),
                         ["Sal al gusto", "pimienta negra al gusto"])
        self.assertEqual(split_seasonings(["Agua y sal para cocinar los tamales"]),
                         ["Agua para cocinar los tamales", "sal para cocinar los tamales"])
        self.assertEqual(split_seasonings(["Pimentón dulce y cúrcuma"]), ["Pimentón dulce", "cúrcuma"])
        self.assertEqual(split_seasonings(["Carne de cerdo y vacuno picada"]), ["Carne de cerdo y vacuno picada"])

    def test_build_marks_the_pattern_and_keeps_reviewed_answers(self):
        def parser(line, settings=None):
            pred, _ = parse(line)
            return {"pred": pred, "source": "dudas", "problems": ["unit not in line"]}
        raw = {"item_id": "1", "url": "https://www.directoalpaladar.com/x", "title": "T", "language": "es",
               "ingredients": ["1 Laurel", "2 Bay Leaves"], "steps": ["Añadimos el laurel y las bay leaves."]}
        source = {"id": "directo-al-paladar", "name": "DAP"}
        corrections = {("directo-al-paladar", "T", "2 Bay Leaves"): [
            {"action": "fix", "reason": "r", "items": [{"quantity": 2, "unit": "hoja", "name": "laurel"}]}]}
        final, doubts = build(raw, source, "b", {}, line_parser=parser, corrections=corrections)
        first, second = final["ingredients"]
        self.assertEqual((first["unit"], first["resolution"]["parsed_by"], first["resolution"]["pattern"]),
                         ("hoja", "patron", "counted in leaves, stalks or cloves"))
        self.assertEqual((second["name"], second["resolution"]["parsed_by"]), ("laurel", "claude"))
        self.assertEqual(doubts, [])
        self.assertEqual(final["harvest"]["lines"]["patron"], 1)


class CodeFixesTest(unittest.TestCase):
    """fix_with_code and plural-tolerant names (batches 7-9 doubts)."""

    def test_written_number_wins_only_when_it_is_the_only_one(self):
        from cosecha.troceo import fix_with_code
        self.assertEqual(fix_with_code("4 Clavo de olor", {"quantity": 1, "unit": "unidad"})["quantity"], 4)
        self.assertEqual(fix_with_code("1 taza (200 g) de arroz", {"quantity": 5, "unit": "gramo"})["quantity"], 5)
        self.assertEqual(fix_with_code("5 cl de ron", {"quantity": 50, "unit": "mililitro"})["quantity"], 50)
        self.assertEqual(fix_with_code("Sal", {"quantity": None, "unit": None})["quantity"], None)

    def test_bare_k_is_kilos_but_a_big_number_stays_a_doubt(self):
        from cosecha.troceo import fix_with_code
        self.assertEqual(fix_with_code("1 k (2 lb 4 oz) de fettuccine", {"quantity": 1, "unit": "libra"})["unit"], "kilogramo")
        self.assertEqual(fix_with_code("500 k (1 lb) de fresas", {"quantity": 500, "unit": "libra"})["unit"], "libra")

    def test_plural_forms_agree(self):
        from cosecha.troceo import agree
        a = {"quantity": 2, "unit": "hoja", "name": "bay leaf"}
        self.assertTrue(agree(a, {"quantity": 2, "unit": "hoja", "name": "bay leaves"}))
        self.assertFalse(agree({"quantity": 1, "unit": "libra", "name": "posta"},
                               {"quantity": 1, "unit": "libra", "name": "muchacho"}))


if __name__ == "__main__":
    unittest.main()
