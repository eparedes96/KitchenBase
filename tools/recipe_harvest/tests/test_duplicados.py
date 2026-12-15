"""Offline checks for absolute duplicates (D-076): what counts as the same recipe, which copy
stays, and that nothing similar-but-different is removed."""
import unittest

from cosecha import duplicados as d
from cosecha.ejecutar import next_items


def raw(title="Pollo al sillao", url="https://www.recetasgratis.net/receta-de-pollo-al-sillao-111.html",
        ingredients=("1 pollo", "2 cucharadas de sillao"), steps=("1 Sazonar", "2 Hornear"), **extra):
    return {"title": title, "url": url, "original_url": url, "ingredients": list(ingredients),
            "steps": list(steps), **extra}


class KeysTest(unittest.TestCase):
    def test_recetasgratis_recipe_number_is_the_identity(self):
        a = d.url_keys("https://www.recetasgratis.net/receta-de-tacos-de-canasta-de-la-abuela-76179.html")
        b = d.url_keys("https://recetas.elperiodico.com/receta-de-tacos-de-canasta-receta-de-la-abuela-76179.html")
        self.assertEqual(a, b)
        self.assertNotEqual(a, d.url_keys("https://www.recetasgratis.net/receta-de-tacos-76180.html"))

    def test_home_pages_and_listings_are_not_identities(self):
        self.assertEqual(d.url_keys("https://www.yanuq.com/"), [])
        self.assertEqual([k for k in d.keys_of(raw(url="https://www.elmueble.com/x", url_shared=True))
                          if k.startswith("url:")], [])

    def test_themealdb_page_is_not_an_identity(self):
        shared = raw(url="https://blog.com/ten-dishes", title="X")
        self.assertEqual([k for k in d.keys_of(shared, "themealdb") if k.startswith("url:")], [])
        self.assertTrue([k for k in d.keys_of(shared, "otra") if k.startswith("url:")])

    def test_other_sites_compare_normalized_address(self):
        self.assertEqual(d.url_keys("http://www.Recetas.com/pan.html?x=1"), d.url_keys("https://recetas.com/pan"))

    def test_content_ignores_filler_accents_case_numbers_and_ingredient_order(self):
        a = raw(title="Ponche andino casero")
        b = raw(title="PONCHE ANDINO", ingredients=("2 cucharadas de sillao", "1 pollo"),
                steps=("Paso 1. SAZONAR", "2) Hornear"))
        self.assertEqual(d.content_key(a), d.content_key(b))

    def test_content_differs_when_a_step_or_ingredient_differs(self):
        base = d.content_key(raw())
        self.assertNotEqual(base, d.content_key(raw(steps=("1 Sazonar", "2 Hornear", "3 Servir"))))
        self.assertNotEqual(base, d.content_key(raw(ingredients=("1 pollo",))))
        self.assertIsNone(d.content_key(raw(steps=())))


class IndexTest(unittest.TestCase):
    def test_a_recipe_never_matches_itself(self):
        index = d.Index.__new__(d.Index)
        index.keys = {}
        index.add(["url:a/b"], "s/1")
        self.assertIsNone(index.match(["url:a/b"], "s/1"))
        self.assertEqual(index.match(["url:a/b"], "s/2"), ("url:a/b", "s/1"))


class FindTest(unittest.TestCase):
    def items(self):
        def info(status, **kw):
            r = raw(**kw)
            return {"status": status, "keys": d.keys_of(r), "title": r["title"], "url": r["url"], "raw": r}
        return {
            ("abuela", "1"): info("done"),
            ("abuela", "2"): info("pending", url="https://www.yanuq.com/", url_shared=True),  # same text
            ("web", "x-111"): info("pending", title="Otro", ingredients=("3 huevos",), steps=("1 Batir",),
                                        url="https://x.com/otro"),
            ("abuela", "3"): info("pending", title="Ponche andino", ingredients=("1 vaso de ron", "hielo"),
                                  steps=("1 Mezclar", "2 Servir"), url="https://x.com/ponche"),
            ("abuela", "4"): info("pending", title="Ponche andino casero", ingredients=("1 vaso de ron", "hielo"),
                                  steps=("1 Mezclar", "2 Servir", "3 Brindar"), url="https://x.com/p"),
        }

    def test_pending_copy_is_removed_and_the_harvested_one_stays(self):
        removals, _ = d.find_duplicates(self.items())
        removed = {r for r, _k, _key in removals}
        self.assertIn(("abuela", "2"), removed)
        self.assertNotIn(("abuela", "1"), removed)

    def test_same_page_under_another_source_keeps_the_harvested_one(self):
        items = self.items()
        items[("web", "receta-de-pollo-al-sillao-x-111")] = {
            "status": "pending", "keys": d.url_keys("https://www.recetasgratis.net/receta-de-otro-nombre-111.html"),
            "title": None, "url": None, "raw": None}
        removals, _ = d.find_duplicates(items)
        self.assertIn(("web", "receta-de-pollo-al-sillao-x-111"), {r for r, _k, _key in removals})

    def test_almost_identical_recipes_are_only_doubts(self):
        removals, doubts = d.find_duplicates(self.items())
        removed = {r for r, _k, _key in removals}
        self.assertNotIn(("abuela", "3"), removed)
        self.assertNotIn(("abuela", "4"), removed)
        self.assertEqual([(x["a"], x["b"]) for x in doubts], [("abuela/3", "abuela/4")])


class NextItemsTest(unittest.TestCase):
    class Adapter:
        def discover(self, client):
            return ["a", "b", "c"]

    def test_removed_copies_are_not_offered_again(self):
        state = {"pending": [], "done": ["a"], "duplicates": {"b": "x/1"}}
        self.assertEqual(next_items(state, self.Adapter(), None, 10), ["c"])


if __name__ == "__main__":
    unittest.main()
