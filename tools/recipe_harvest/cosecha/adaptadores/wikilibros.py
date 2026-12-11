"""Wikilibros (es.wikibooks.org, "Artes culinarias" book, CC BY-SA 4.0).

Recipe list: the category page /wiki/Categoría:Recetas (about 1,064 entries, 200 per page,
paged with ?pagefrom=; /w/index.php is closed by robots.txt, /wiki/ is not). Each recipe is
read as wikitext with ?action=raw. 92% of the pages use the template
{{Artes culinarias/Datos de receta}} (comensales, tiempo, dificultad, ingredientes as a "*"
list, procedimiento as a "#" list); the rest use "== Ingredientes ==" and "== Preparación =="
sections (D-063)."""
import re
from urllib.parse import parse_qs, quote, unquote, urlparse

from .base import Adapter, clean

BASE = "https://es.wikibooks.org"
PREFIX = "Artes_culinarias/Recetas/"
CATEGORY = BASE + "/wiki/" + quote("Categoría:Recetas", safe=":")
TEMPLATE = "artes culinarias/datos de receta"
NUMBERED = re.compile(r"^\d+\s*[.)-]\s*")
HREF = re.compile(r'href="([^"]+)"')
MAX_CATEGORY_PAGES = 20

# Templates that stand for words inside a line: {{vaso|1}} -> "1 vaso", {{min|10}} -> "10 min".
INLINE = {
    "vaso": lambda a: f"{a[0]} vaso" if a else "vaso",
    "min": lambda a: f"{a[0]} min" if a else "",
    "temperatura": lambda a: f"{a[0]} °C" if a else "",
    "presión": lambda a: f"presión {a[0]}" if a else "",
    "menú": lambda a: f"menú {a[0]}" if a else "",
    "despresurización": lambda a: f"despresurización {a[0]}" if a else "",
}
SCALE = {"1": "baja", "2": "baja", "3": "media", "4": "alta", "5": "alta"}
PLACEHOLDERS = ("nº de comensales", "tiempo de preparación (min)", "dificultad (1 a 5)")


def _split_top(text, sep="|"):
    """Split at sep outside {{...}} and [[...]]."""
    parts, depth, current, i = [], 0, [], 0
    while i < len(text):
        pair = text[i:i + 2]
        if pair in ("{{", "[["):
            depth += 1
            current.append(pair)
            i += 2
            continue
        if pair in ("}}", "]]") and depth:
            depth -= 1
            current.append(pair)
            i += 2
            continue
        if text[i] == sep and depth == 0:
            parts.append("".join(current))
            current = []
        else:
            current.append(text[i])
        i += 1
    parts.append("".join(current))
    return parts


def _replace_template(match):
    parts = [p.strip() for p in _split_top(match.group(1))]
    name, args = parts[0].lower(), [p for p in parts[1:] if "=" not in p]
    if name == "ing":
        return args[-1] if args else ""
    if name in INLINE:
        return INLINE[name](args)
    # Word templates whose text belongs to the sentence: links to Wikipedia/Wiktionary
    # ({{w|flor de jamaica}}), cooking verbs ({{coc|entibia}}) and utensils ({{ute|paño}}).
    # Dropping them left "125g de" and steps with missing words (batch 7).
    if name in ("tbc", "rec", "w", "wp", "wikipedia", "wikt", "wikcionario", "coc", "ute", "utensilio"):
        return args[-1] if args else ""
    return ""  # layout or navigation templates carry no recipe text


def wiki_text(text):
    """Plain text of one wikitext line or paragraph."""
    if not text:
        return ""
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    text = re.sub(r"<ref[^>/]*/>", "", text, flags=re.I)
    text = re.sub(r"<ref[^>]*>.*?</ref>", "", text, flags=re.I | re.S)
    for _ in range(5):  # nested templates, innermost first
        new = re.sub(r"\{\{([^{}]*)\}\}", _replace_template, text)
        if new == text:
            break
        text = new
    text = re.sub(r"\[\[(?:Archivo|Imagen|File|Image|Categoría|Category):[^\]]*\]\]", "", text, flags=re.I)
    text = re.sub(r"\[\[[^\]|]*\|([^\]]*)\]\]", r"\1", text)
    text = re.sub(r"\[\[([^\]]*)\]\]", lambda m: m.group(1).split(":")[-1], text)
    text = re.sub(r"\[https?://\S+\s+([^\]]*)\]", r"\1", text)
    text = text.replace("'''", "").replace("''", "")
    text = re.sub(r"<[^>]+>", "", text)
    return clean(text) or ""


def find_template(wikitext):
    """Parameters of {{Artes culinarias/Datos de receta ...}}, or None."""
    lower = wikitext.lower()
    start = lower.find("{{" + TEMPLATE)
    if start < 0:
        return None
    depth, i = 0, start
    while i < len(wikitext):
        pair = wikitext[i:i + 2]
        if pair == "{{":
            depth += 1
            i += 2
            continue
        if pair == "}}":
            depth -= 1
            i += 2
            if depth == 0:
                break
            continue
        i += 1
    body = wikitext[start + 2:i - 2]
    params = {}
    for part in _split_top(body)[1:]:
        if "=" in part:
            key, value = part.split("=", 1)
            params[key.strip().lower()] = value.strip()
    return params


def list_items(block, marks):
    """Items of a wikitext list; unmarked lines continue the previous item."""
    items = []
    for line in (block or "").splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        if stripped[0] in marks:
            text = wiki_text(stripped.lstrip("*#:").strip())
            if text:
                items.append(text)
        elif items and not stripped.startswith(("==", "{{", "[[", "<")):
            items[-1] = clean(f"{items[-1]} {wiki_text(stripped)}")
    return items


def plain_lines(block):
    """One item per line, for a list written without "*" marks (Acemita, batch 7)."""
    items = []
    for line in (block or "").splitlines():
        stripped = line.strip()
        if stripped and not stripped.startswith(("==", "[[", "<", "|")):
            text = wiki_text(stripped)
            if text:
                items.append(text)
    return items


def sections(wikitext):
    """{heading in lowercase: body} for "== Heading ==" sections."""
    found, current, lines = {}, None, []
    for line in wikitext.splitlines():
        heading = re.match(r"^\s*==+\s*(.*?)\s*==+\s*$", line)
        if heading:
            if current is not None:
                found[current] = "\n".join(lines)
            current, lines = heading.group(1).lower(), []
        elif current is not None:
            lines.append(line)
    if current is not None:
        found[current] = "\n".join(lines)
    return found


def paragraph_steps(block):
    """Steps of a section: a "#" list if there is one, else one step per paragraph."""
    steps = list_items(block, "#")
    if steps:
        return steps
    paragraphs = re.split(r"\n\s*\n", block or "")
    steps = (wiki_text(" ".join(x.strip() for x in par.splitlines())) for par in paragraphs)
    return [NUMBERED.sub("", p) for p in steps if NUMBERED.sub("", p)]


def _value(text):
    value = wiki_text((text or "").lstrip("= ").strip())
    if not value or value.lower() in PLACEHOLDERS:
        return None
    # "Tiempo de preparación 10 (min)": the template's hint left in front of the value.
    value = re.sub(r"^tiempo de preparaci[oó]n\s*", "", value, flags=re.I) or None
    if value is None:
        return None
    # "5 (min)" -> "5 min", so the time parser reads it.
    return re.sub(r"(\d)\s*\((min)\)", r"\1 \2", value)


def categories(wikitext):
    names = re.findall(r"\[\[\s*Categor[ií]a\s*:\s*([^\]|]+)", wikitext, flags=re.I)
    tags = []
    for name in names:
        name = clean(name.replace("_", " ").replace("‎", ""))
        if name and name.lower() != "recetas" and name not in tags:
            tags.append(name)
    return tags


def is_recipe_path(path):
    """True for /wiki/Artes_culinarias/Recetas/X pages that can be recipes (not "A" indexes)."""
    if not path.startswith(PREFIX):
        return False
    rest = path[len(PREFIX):]
    return bool(rest) and len(rest) > 2 and not rest.endswith("/")


class Wikilibros(Adapter):
    id = "wikilibros"
    name = "Wikilibros (Libro de Cocina)"
    language = "es"

    def discover(self, client):
        ids, url, seen_pages = [], CATEGORY, set()
        for _ in range(MAX_CATEGORY_PAGES):
            if url in seen_pages:
                break
            seen_pages.add(url)
            page = client.get(url).decode("utf-8", "replace")
            next_from = None
            for href in HREF.findall(page):
                href = href.replace("&amp;", "&")
                parsed = urlparse(href)
                if parsed.path.startswith("/wiki/"):
                    path = unquote(parsed.path[len("/wiki/"):])
                    if not parsed.query and is_recipe_path(path) and path not in ids:
                        ids.append(path)
                # The real "next page" link ends in #mw-pages; the page also links to itself
                # with pagefrom= (useparsoid=0, mobile view), which must not be followed.
                if ("pagefrom=" in parsed.query and parsed.fragment == "mw-pages"
                        and "Recetas" in unquote(href)):
                    next_from = parse_qs(parsed.query).get("pagefrom", [None])[0]
            if not next_from:
                break
            url = CATEGORY + "?pagefrom=" + quote(next_from)
        return ids

    def fetch(self, client, item_id):
        url = f"{BASE}/wiki/{quote(item_id, safe='/:,()')}"
        wikitext = client.get(url + "?action=raw").decode("utf-8", "replace")
        original = {"url": url, "path": item_id, "wikitext": wikitext}
        return original, self.to_raw(original, item_id)

    def to_raw(self, original, item_id):
        """Raw recipe from what entrada/ stores, so a batch can be rebuilt offline."""
        wikitext = original.get("wikitext") or ""
        path = original.get("path") or item_id
        params = find_template(wikitext)
        if params is not None:
            ingredients = (list_items(params.get("ingredientes"), "*")
                           or plain_lines(params.get("ingredientes")))
            # Most use a "#" list; some number paragraphs by hand ("1. Poner a remojo...").
            steps = list_items(params.get("procedimiento"), "#*") or paragraph_steps(params.get("procedimiento"))
            servings = _value(params.get("comensales") or params.get("cantidad para"))
            time, difficulty = _value(params.get("tiempo")), _value(params.get("dificultad"))
        else:
            found = sections(wikitext)
            ingredients = list_items(next((v for k, v in found.items() if k.startswith("ingrediente")), ""), "*#")
            steps = paragraph_steps(next((v for k, v in found.items()
                                          if k.startswith(("preparaci", "elaboraci", "procedimiento", "modo de"))), ""))
            servings = time = difficulty = None
        if not ingredients and not steps:
            return None
        title = path.rsplit("/", 1)[-1].replace("_", " ")
        return {
            "item_id": path, "url": original.get("url"), "original_url": original.get("url"),
            "title": clean(title), "author": "Autores de Wikilibros", "language": self.language,
            "servings_raw": servings, "time_raw": time,
            # dificultad is a 1-5 scale of dots in the template: 1-2 easy, 3 medium, 4-5 hard.
            "difficulty_raw": SCALE.get(difficulty, difficulty),
            "ingredients": [i.rstrip(".").strip() for i in ingredients if i.rstrip(".").strip()],
            "steps": steps, "cuisine": None, "tags": categories(wikitext),
        }
