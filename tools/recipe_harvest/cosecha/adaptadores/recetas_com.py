"""recetas.com: the recipe list comes from its sitemaps (sitemap.xml -> sitemap-recetas-N.xml,
about 15,000 recipes); each page carries a schema.org Recipe block (D-074). Measured
2026-12-14 on 20 recipes spread over the first sitemap: 20 of 20 with every ingredient and
step as its own entry. Item id = the page name without ".html"."""
import re
from urllib.parse import quote, urlparse

from .web_receta import WebRecipe

BASE = "https://www.recetas.com"
SITEMAP = BASE + "/sitemap.xml"
LOC = re.compile(r"<loc>\s*([^<\s]+)\s*</loc>")


class RecetasCom(WebRecipe):
    id = "recetas-com"
    name = "Recetas.com"
    language = "es"

    def page_url(self, item_id):
        return f"{BASE}/{quote(str(item_id), safe='-_.,()~%')}.html"

    def discover(self, client):
        index = client.get(SITEMAP).decode("utf-8", "replace")
        ids = []
        for sitemap in LOC.findall(index):
            if "sitemap-recetas-" not in sitemap or urlparse(sitemap).hostname not in {"www.recetas.com", "recetas.com"}:
                continue
            for url in LOC.findall(client.get(sitemap).decode("utf-8", "replace")):
                parsed = urlparse(url)
                path = parsed.path.strip("/")
                if parsed.hostname in {"www.recetas.com", "recetas.com"} and path.endswith(".html") and "/" not in path:
                    ids.append(path[:-len(".html")])
        return ids
