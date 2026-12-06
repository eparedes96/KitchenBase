"""Directo al Paladar: recipe list from /recipe/sitemap.xml (about 10,400 entries),
then one page per recipe, reading its schema.org Recipe block (JSON-LD). Images are
never copied (some are excluded from the CC BY-NC licence)."""
import json
import re
from urllib.parse import urlparse

from .base import Adapter, clean

BASE = "https://www.directoalpaladar.com"
SITEMAP = BASE + "/recipe/sitemap.xml"
LOC = re.compile(r"<loc>\s*([^<\s]+)\s*</loc>")
LD_JSON = re.compile(r'<script[^>]*type=["\']application/ld\+json["\'][^>]*>(.*?)</script>', re.S | re.I)


def _is_recipe(node):
    kind = node.get("@type") if isinstance(node, dict) else None
    return kind == "Recipe" or (isinstance(kind, list) and "Recipe" in kind)


def find_recipe(page_html):
    for block in LD_JSON.findall(page_html):
        try:
            data = json.loads(block.strip())
        except ValueError:
            continue
        nodes = data if isinstance(data, list) else data.get("@graph", [data]) if isinstance(data, dict) else []
        for node in nodes:
            if _is_recipe(node):
                return node
    return None


# A sub-title glued to the text around it: "asustarse.Manteca de achiote: para la masa y
# para el rellenoPonemos en un cazo...", "nevera.RellenoSellamos..." (review 2026-12-06).
# The glue is a full stop, or a word of 3+ letters (lowercase, or capitalised at the start
# of a sentence, then the next word needs 4+ letters), followed at once by a capital word.
# "iPhone" and "KitchenAid" are left alone.
GLUE = re.compile(r"((?<![A-Za-zÁÉÍÓÚÑáéíóúñü])[a-záéíóúñü]{3,}(?=[A-ZÁÉÍÓÚÑ][a-záéíóúñü])"
                  r"|(?:^|(?<=[.!?]))[A-ZÁÉÍÓÚÑ][a-záéíóúñü]{2,}(?=[A-ZÁÉÍÓÚÑ][a-záéíóúñü]{3,})"
                  r"|[^\s]*[a-záéíóúñü0-9)][.!?](?=[A-ZÁÉÍÓÚÑ][a-záéíóúñü]))")
SENTENCE_END = (".", "!", "?", ":", ";")


def unglue(paragraph):
    """Split a paragraph at glued sub-titles; each sub-title joins the text after it."""
    pieces = [clean(p) for p in GLUE.sub(lambda m: m.group(1) + "\n", paragraph).split("\n")]
    pieces = [p for p in pieces if p]
    if len(pieces) == 1:
        return pieces
    steps, heading = [], None
    for index, piece in enumerate(pieces):
        if heading:
            piece = f"{heading.rstrip(':')}: {piece}" if ":" not in heading else f"{heading}. {piece}"
            heading = None
        if not piece.endswith(SENTENCE_END) and len(piece.split()) <= 10 and index < len(pieces) - 1:
            heading = piece  # "Relleno", "Masa de las hallacas"
            continue
        steps.append(piece)
    if heading:
        steps.append(heading)
    return steps


def split_steps(instructions):
    if isinstance(instructions, str):
        # Paragraphs are steps; some recipes separate them with a single line break.
        return [s for p in re.split(r"\s*\n\s*", instructions) if clean(p) for s in unglue(clean(p))]
    steps = []
    for item in instructions or []:
        if isinstance(item, str):
            steps.extend(unglue(clean(item)))
        elif isinstance(item, dict) and item.get("@type") == "HowToSection":
            steps.extend(split_steps(item.get("itemListElement")))
        elif isinstance(item, dict):
            steps.extend(unglue(clean(item.get("text") or item.get("name"))))
    return [s for s in steps if s]


def authors(value):
    items = value if isinstance(value, list) else [value]
    names = [clean(a.get("name")) if isinstance(a, dict) else clean(a) for a in items if a]
    return ", ".join(n for n in names if n) or None


class DirectoAlPaladar(Adapter):
    id = "directo-al-paladar"
    name = "Directo al Paladar"
    language = "es"

    def discover(self, client):
        xml = client.get(SITEMAP).decode("utf-8", "replace")
        ids = []
        for url in LOC.findall(xml):
            parsed = urlparse(url)
            if parsed.hostname == "www.directoalpaladar.com" and parsed.path.count("/") == 2:
                ids.append(parsed.path.strip("/"))
        return ids

    def fetch(self, client, item_id):
        url = f"{BASE}/{item_id}"
        page = client.get(url).decode("utf-8", "replace")
        node = find_recipe(page)
        if node is not None:
            node = {k: v for k, v in node.items() if k not in {"image", "video"}}
        original = {"url": url, "recipe_json_ld": node}
        return original, self.to_raw(original, item_id)

    def to_raw(self, original, item_id):
        """Raw recipe from what entrada/ stores, so a batch can be rebuilt offline."""
        url, node = original.get("url"), original.get("recipe_json_ld")
        if node is None:
            return None
        item_id = urlparse(url).path.strip("/") or item_id  # file names lose the "/"
        category = node.get("recipeCategory")
        raw = {
            "item_id": item_id, "url": url, "title": clean(node.get("name")),
            "author": authors(node.get("author")), "language": self.language,
            "servings_raw": clean(node.get("recipeYield") if not isinstance(node.get("recipeYield"), list)
                                  else node["recipeYield"][0]),
            "time_raw": node.get("totalTime") or node.get("cookTime") or node.get("prepTime"),
            "difficulty_raw": None,
            "ingredients": [clean(i) for i in node.get("recipeIngredient") or [] if clean(i)],
            "steps": split_steps(node.get("recipeInstructions")),
            "cuisine": None,  # the site marks almost everything as "española"
            "tags": [clean(category)] if isinstance(category, str) else [],
            "original_url": url,
        }
        return raw
