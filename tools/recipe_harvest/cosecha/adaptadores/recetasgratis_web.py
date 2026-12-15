"""recetasgratis (now recetas.elperiodico.com; the old recetasgratis.net address redirects
there and keeps the recipe number), read from its pages (D-074). Each page carries a
schema.org Recipe block: ingredients and steps as separate entries (12 of 14 pages of a
2026-12-14 sample; the other two were gone, HTTP 404).

The site publishes no complete recipe list (its only public sitemap holds recent news), so
the list comes from the recetas-cocina CSV already on disk: its recetasgratis.net rows whose
URL RecetasDeLaAbuela does not hold either (the rows that used to arrive glued, D-070).
Item id = the page name without ".html", for example "receta-de-lentejas-viudas-73997"."""
import re
from urllib.parse import quote, urlparse

from . import recetas_abuela, recetas_cocina
from ..duplicados import url_keys
from .web_receta import WebRecipe

BASE = "https://www.recetasgratis.net"
HOSTS = {"recetasgratis.net", "www.recetasgratis.net", "recetas.elperiodico.com"}
PAGE_NAME = re.compile(r"^receta-de-[^/]+-\d+$")


def item_of(url):
    """"receta-de-x-123" from a recetasgratis URL, or None when it is not a recipe page."""
    parsed = urlparse((url or "").strip())
    if (parsed.hostname or "").lower() not in HOSTS:
        return None
    path = parsed.path.strip("/")
    path = path[:-len(".html")] if path.endswith(".html") else path
    return path if PAGE_NAME.match(path) else None


class RecetasGratisWeb(WebRecipe):
    id = "recetasgratis-web"
    name = "Recetasgratis (recetas.elperiodico.com)"
    language = "es"
    strip_filler = True  # the last step often ends with "send us a photo", blog links...

    def page_url(self, item_id):
        return f"{BASE}/{quote(str(item_id), safe='-_.,()~%')}.html"

    def discover(self, client):
        rows = recetas_cocina.RecetasCocina({})._load(client)
        # D-076: RecetasDeLaAbuela may hold the same recipe under another page name (the
        # recipe number is the identity), so those numbers are not offered a second time.
        held = {k for r in recetas_abuela.RecetasDeLaAbuela({})._load(client).values()
                for k in url_keys(r.get("URL"))}
        ids = [item_of(r.get("url")) for r in rows.values()]
        return sorted({i for i in ids if i and not set(url_keys(self.page_url(i))) & held})
