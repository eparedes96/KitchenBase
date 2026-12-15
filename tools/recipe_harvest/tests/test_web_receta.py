"""Offline tests of the two web readers (recetas.com, recetasgratis), D-074. The pages are
invented: same shape as the real ones (schema.org Recipe block), no real recipe text."""
import json
import unittest

from cosecha import etapas
from cosecha.adaptadores import ADAPTERS
from cosecha.adaptadores.recetas_com import RecetasCom
from cosecha.adaptadores.recetasgratis_web import RecetasGratisWeb, item_of
from cosecha.adaptadores.web_receta import canonical_url, step_texts
from cosecha.ejecutar import next_items
from cosecha.formato import build
from cosecha.guard import GuardError, check_url
from cosecha.red import FetchFailed

SETTINGS = {"allowed_domains": ["recetas.com", "recetasgratis.net", "recetas.elperiodico.com"],
            "extraction_mode": "actual"}


def page(node, canonical="https://www.recetas.com/receta-de-Sopa-1.html"):
    return (f'<html><head><link rel="canonical" href="{canonical}">'
            f'<script type="application/ld+json">{json.dumps(node)}</script></head></html>')


COM = {"@context": "https://schema.org", "@type": "Recipe", "name": "Sopa de prueba",
       "author": {"@type": "Person", "name": "Ana"}, "image": ["https://x/i.jpg"],
       "totalTime": "PT1H", "recipeYield": "4 raciones", "recipeCuisine": "India",
       "recipeCategory": "Sopas",
       "recipeIngredient": ["1 cebolla grande", "Aceite", "0.5 taza de caldo"],
       "recipeInstructions": [{"@type": "HowToStep", "text": "Pica la cebolla."},
                              {"@type": "HowToStep", "text": "Cuece todo."}]}
GRATIS = {"@type": "Recipe", "name": "Guiso de prueba", "author": {"@type": "Person", "name": "Luis"},
          "totalTime": "PT45M", "recipeYield": 5, "recipeIngredient": ["2 patatas", "Sal"],
          "recipeInstructions": [{"@type": "HowToStep", "text": "Pela."}]}


class FakeClient:
    def __init__(self, pages):
        self.pages, self.asked = pages, []

    def get(self, url, headers=None, timeout=60):
        self.asked.append(url)
        return self.pages[url].encode("utf-8")


class RecetasComTest(unittest.TestCase):
    def test_reads_page_as_listed(self):
        url = "https://www.recetas.com/receta-de-Sopa-1.html"
        original, raw = RecetasCom({}).fetch(FakeClient({url: page(COM)}), "receta-de-Sopa-1")
        self.assertEqual(raw["ingredients"], ["1 cebolla grande", "Aceite", "0.5 taza de caldo"])
        self.assertEqual(raw["steps"], ["Pica la cebolla.", "Cuece todo."])
        self.assertEqual((raw["title"], raw["author"], raw["servings_raw"], raw["time_raw"]),
                         ("Sopa de prueba", "Ana", "4 raciones", "PT1H"))
        self.assertEqual((raw["cuisine"], raw["tags"]), ("India", ["Sopas"]))
        self.assertEqual(raw["url"], url)
        self.assertNotIn("image", original["recipe_json_ld"])
        self.assertNotIn("ingredients_text", raw)  # nothing glued: no cutting, no model

    def test_rebuild_offline_from_stored_original(self):
        original = {"url": "https://www.recetas.com/receta-de-Sopa-1.html", "canonical_url": None,
                    "recipe_json_ld": COM}
        raw = RecetasCom({}).to_raw(original, "receta-de-Sopa-1")
        self.assertEqual(raw["url"], original["url"])

    def test_page_without_recipe_or_ingredients(self):
        client = FakeClient({"https://www.recetas.com/x.html": "<html>nada</html>"})
        self.assertEqual(RecetasCom({}).fetch(client, "x")[1], None)
        self.assertIsNone(RecetasCom({}).to_raw({"url": "u", "recipe_json_ld": {"name": "a"}}, "x"))

    def test_discover_reads_recipe_sitemaps_only(self):
        index = ("<sitemapindex><sitemap><loc>https://www.recetas.com/sitemap-recetas-1.xml</loc></sitemap>"
                 "<sitemap><loc>https://www.recetas.com/sitemap-categorias-1.xml</loc></sitemap></sitemapindex>")
        one = ("<urlset><url><loc>https://www.recetas.com/receta-de-Sopa-1.html</loc></url>"
               "<url><loc>https://www.recetas.com/brochetas-griegas.html</loc></url>"
               "<url><loc>https://www.recetas.com/a/b.html</loc></url>"
               "<url><loc>https://otra.com/c.html</loc></url></urlset>")
        client = FakeClient({"https://www.recetas.com/sitemap.xml": index,
                             "https://www.recetas.com/sitemap-recetas-1.xml": one})
        self.assertEqual(RecetasCom({}).discover(client), ["receta-de-Sopa-1", "brochetas-griegas"])
        self.assertEqual(len(client.asked), 2)

    def test_page_url_quotes_odd_characters(self):
        self.assertEqual(RecetasCom({}).page_url("receta-de-Sandwich-de-palta,-pavita-9351"),
                         "https://www.recetas.com/receta-de-Sandwich-de-palta,-pavita-9351.html")
        self.assertIn("%C3%B1", RecetasCom({}).page_url("receta-de-Año-1"))


class RecetasGratisTest(unittest.TestCase):
    def test_item_of(self):
        self.assertEqual(item_of("https://www.recetasgratis.net/receta-de-lentejas-viudas-73997.html"),
                         "receta-de-lentejas-viudas-73997")
        self.assertEqual(item_of("https://recetas.elperiodico.com/receta-de-x-1.html"), "receta-de-x-1")
        self.assertIsNone(item_of("https://www.recetasgratis.net/recetas-de-pollo"))
        self.assertIsNone(item_of("https://otra.com/receta-de-x-1.html"))
        self.assertIsNone(item_of(None))

    def test_reads_page_numeric_yield(self):
        url = "https://www.recetasgratis.net/receta-de-guiso-5.html"
        canon = "https://recetas.elperiodico.com/receta-de-guiso-5.html"
        original, raw = RecetasGratisWeb({}).fetch(FakeClient({url: page(GRATIS, canon)}), "receta-de-guiso-5")
        self.assertEqual(raw["url"], canon)
        self.assertEqual(raw["original_url"], url)
        self.assertEqual((raw["servings_raw"], raw["author"]), ("5", "Luis"))
        self.assertEqual(raw["ingredients"], ["2 patatas", "Sal"])

    def test_discover_from_csv_rows(self):
        from cosecha.adaptadores import recetas_abuela, recetas_cocina

        rows = {"a": {"url": "https://www.recetasgratis.net/receta-de-guiso-5.html"},
                "b": {"url": "https://www.recetas.com/receta-de-Sopa-1.html"},
                "c": {"url": "https://www.recetasgratis.net/receta-de-guiso-5.html?x=1"},
                "d": {"url": "https://www.recetasgratis.net/receta-de-albondigas-9.html"}}
        original = recetas_cocina.RecetasCocina._load
        original_abuela = recetas_abuela.RecetasDeLaAbuela._load
        recetas_cocina.RecetasCocina._load = lambda self, client: rows
        # D-075: RecetasDeLaAbuela holds recipe 9 under another page name, so it is not offered
        recetas_abuela.RecetasDeLaAbuela._load = lambda self, client: {
            "1": {"URL": "https://www.recetasgratis.net/receta-de-albondigas-de-la-abuela-9.html"}}
        try:
            self.assertEqual(RecetasGratisWeb({}).discover(None), ["receta-de-guiso-5"])
        finally:
            recetas_cocina.RecetasCocina._load = original
            recetas_abuela.RecetasDeLaAbuela._load = original_abuela


class GonePageTest(unittest.TestCase):
    class Failing:
        def __init__(self, status):
            self.status = status

        def get(self, url, headers=None, timeout=60):
            raise FetchFailed(f"{url}: HTTP {self.status}", self.status)

    def test_removed_page_is_skipped(self):
        for status in (404, 410):
            original, raw = RecetasGratisWeb({}).fetch(self.Failing(status), "receta-de-x-1")
            self.assertIsNone(raw)
            self.assertEqual(original["gone"], status)

    def test_other_errors_still_stop_the_source(self):
        for status in (403, 500, None):
            with self.assertRaises(FetchFailed):
                RecetasCom({}).fetch(self.Failing(status), "x")

    def test_many_removed_pages_in_a_row_stop_the_source(self):
        adapter, client = RecetasCom({}), self.Failing(404)
        for _ in range(25):
            adapter.fetch(client, "x")
        with self.assertRaises(FetchFailed):
            adapter.fetch(client, "x")


class IntegrationTest(unittest.TestCase):
    def test_sources_registered_and_allowed(self):
        self.assertIn("recetas-com", ADAPTERS)
        self.assertIn("recetasgratis-web", ADAPTERS)
        for url in ("https://www.recetas.com/x.html", "https://www.recetasgratis.net/x.html",
                    "https://recetas.elperiodico.com/x.html"):
            check_url(url, SETTINGS)
        with self.assertRaises(GuardError):
            check_url("https://elperiodico.com/x.html", SETTINGS)

    def test_stages_and_build_need_no_model(self):
        raw = RecetasCom({}).to_raw({"url": "u", "recipe_json_ld": COM}, "receta-de-Sopa-1")

        def never(*a, **k):
            raise AssertionError("no model must be asked for a page with separate ingredients")
        staged = etapas.prepare(raw, "recetas-com", SETTINGS, asker=never)
        self.assertEqual(staged["status"], "ok")
        self.assertEqual(staged["record"]["ingredients"]["how"], "source")
        self.assertEqual(len(staged["raw"]["ingredients"]), 3)

        def parser(line, settings=None):
            return {"pred": {"quantity": None, "unit": None, "name": line, "note": None},
                    "source": "reglas", "problems": []}
        final, doubts = build(staged["raw"], {"id": "recetas-com", "name": "Recetas.com", "license": "L"},
                              "b1", {}, line_parser=parser)
        self.assertEqual(final["recipe"]["servings"], 4)
        self.assertEqual(final["recipe"]["prep_time_minutes"], 60)
        self.assertEqual(final["source"]["original_author"], "Ana")

    def test_glued_rows_of_the_dataset_are_no_longer_offered(self):
        from cosecha.adaptadores.recetas_cocina import RecetasCocina

        adapter = RecetasCocina({})
        adapter._rows = {"g": {"url": "https://www.recetas.com/receta-de-Sopa-1.html"},
                         "n": {"url": "https://www.mycolombianrecipes.com/arepas"}}
        self.assertFalse(adapter.still_offered("g"))
        self.assertTrue(adapter.still_offered("n"))
        self.assertTrue(adapter.still_offered("unknown"))

        class Stub:
            def discover(self, client):
                return ["g", "n"]
            still_offered = adapter.still_offered
        state = {"pending": ["g", "n"], "done": []}
        self.assertEqual(next_items(state, Stub(), None, 30), ["n"])

    def test_step_texts_shapes(self):
        self.assertEqual(step_texts("Uno.\n\nDos."), ["Uno.", "Dos."])
        self.assertEqual(step_texts(["Uno", {"text": "Dos"}]), ["Uno", "Dos"])
        self.assertEqual(step_texts(None), [])
        self.assertIsNone(canonical_url("<html></html>"))


if __name__ == "__main__":
    unittest.main()
