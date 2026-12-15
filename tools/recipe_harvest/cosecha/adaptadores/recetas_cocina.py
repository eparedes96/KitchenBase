"""somosnlp/recetas-cocina (Hugging Face): one CSV (about 39 MB, columns title, url,
ingredients, steps, uuid) downloaded once into entrada/, then read from disk.

Most rows are copies of what RecetasDeLaAbuela already holds: 17,613 recetasgratis.net rows
share their URL with it and 3,223 more repeat a URL inside this file (measured 2026-12-11).
Only rows whose URL is in neither are offered, so no recipe is harvested twice (D-064).

Each site stored its text in its own shape, and only some can be read with certainty:
- mycolombianrecipes.com: one ingredient and one step per line;
- recetasnestle.com.co: items separated by runs of spaces, steps numbered "1.", "2.";
- recetas.com and the rest of recetasgratis.net: every ingredient glued into one sentence,
  sometimes with letters lost ("SaAceite"), and recetas.com rows have no title. They were
  left out (D-064). Since D-070 (Enrique, 2026-12-14: "poder usar las fuentes pegadas")
  they come in as glued text: the sections stage (secciones.py) cuts them with rules and
  the local models' marks, or puts them in the section box; recetas.com titles are taken
  from the start of the steps, checked against the page address.
"""
import csv
import hashlib
import re

from ..guard import safe_open, safe_path
from . import recetas_abuela
from .base import Adapter, clean

CSV_URL = "https://huggingface.co/datasets/somosnlp/recetas-cocina/resolve/main/dataset.csv"
LOCAL = "entrada/recetas-cocina/dataset.csv"
# Sites whose rows are offered (Enrique's choice, 2026-12-11). Add a site here only after
# its rows can be split with certainty.
SITES = ("mycolombianrecipes.com", "recetasnestle.com.co")
# Sites whose rows arrive glued and go through the sections stage (D-070).
GLUED_SITES = ("recetas.com", "recetasgratis.net")

SPACE_RUN = re.compile(r"\s{3,}")
NESTLE_STEP = re.compile(r"\s{2,}(?=\d{1,2}\.\s)")
STEP_NUMBER = re.compile(r"^\d{1,2}\s*[.)]\s*")
# mycolombianrecipes links a sub-recipe inside the line: "2 tazas de hogao Mira la receta".
# Also "ver la receta aquí", "vea la receta aquí" (34 lines in the PC dry run, 2026-12-11).
# Bare "receta aquí" too ("8 patacones receta aquí"); "1 receta de carne desmechada" stays.
SEE_RECIPE = re.compile(r"\s*\(?\b(?:(?:mira|ver|vea)\s+(?:la\s+)?receta(?:\s+aqu[ií])?|"
                        r"receta\s+aqu[ií])\)?\s*\.?$", re.I)
# recetasnestle brands carry the registered mark ("MAGGI®"): the mark is dropped, the brand kept.
MARKS = re.compile(r"\s*[®™]")
# recetasnestle titles such as "Receta de Pollo con yogur griego ¡Disfrútalo!".
TITLE_PREFIX = re.compile(r"^receta\s+de\s+", re.I)
TITLE_CHEER = re.compile(r"\s*¡[^!]*!\s*$")


def norm_url(url):
    """Comparable form of a URL: no scheme, no www, no query, fragment or trailing slash."""
    url = (url or "").strip().lower().split("#")[0].split("?")[0].rstrip("/")
    return re.sub(r"^https?://(www\.)?", "", url)


def site_of(url):
    return norm_url(url).split("/")[0]


def item_id_of(url):
    """Stable id from the URL: recetasnestle rows have no uuid, and row order may change."""
    return hashlib.sha1(norm_url(url).encode("utf-8")).hexdigest()[:16]


def lines_of(text):
    return [clean(l) for l in (text or "").splitlines() if clean(l)]


# Typos the dataset carries in these two sites' rows (batches 7-9, D-066). Only these exact
# words are fixed, so no other text can change.
TYPOS = {"to mate": "tomate", "to mates": "tomates", "pimientón": "pimentón",
         "pimientuón": "pimentón", "pimientones": "pimentones", "aliuños": "aliños",
         "pequeuños": "pequeños", "pequeuñas": "pequeñas", "cortdos": "cortados",
         "cortdas": "cortadas", "muás": "más", "cuchjaradita": "cucharadita",
         "cuchjaraditas": "cucharaditas"}
TYPO = re.compile(r"(?<![a-záéíóúñ])(" + "|".join(sorted(map(re.escape, TYPOS), key=len, reverse=True))
                  + r")(?![a-záéíóúñ])", re.I)


def fix_typos(text):
    def repl(m):
        fixed = TYPOS[m.group(1).lower()]
        return fixed.capitalize() if m.group(1)[0].isupper() else fixed
    return TYPO.sub(repl, text or "")


def tidy(line):
    return clean(fix_typos(MARKS.sub("", SEE_RECIPE.sub("", line or ""))))


def split_ingredients(site, text):
    if site == "mycolombianrecipes.com":
        parts = lines_of(text)
    elif site == "recetasnestle.com.co":
        parts = SPACE_RUN.split(text or "")
    else:
        return []
    return [tidy(p) for p in parts if tidy(p)]


def tidy_title(title):
    title = TITLE_CHEER.sub("", TITLE_PREFIX.sub("", clean(title) or ""))
    return (title[:1].upper() + title[1:]) if title else None


def split_steps(site, text):
    if site == "mycolombianrecipes.com":
        chunks = lines_of(text)
    elif site == "recetasnestle.com.co":
        chunks = NESTLE_STEP.split((text or "").strip())
    else:
        return []
    steps = [clean(fix_typos(MARKS.sub("", STEP_NUMBER.sub("", c.strip())))) for c in chunks]
    return [s for s in steps if s]


class RecetasCocina(Adapter):
    id = "recetas-cocina"
    name = "recetas-cocina (somosnlp)"
    language = "es"

    def __init__(self, source_config):
        super().__init__(source_config)
        self._rows = None

    def _ensure_csv(self, client):
        if not safe_path(LOCAL).exists():
            data = client.get(CSV_URL, timeout=600)
            with safe_open(LOCAL + ".part", "wb") as f:
                f.write(data)
            safe_path(LOCAL + ".part").replace(safe_path(LOCAL))

    def _known_urls(self, client):
        """URLs RecetasDeLaAbuela already offers (its CSV is downloaded if missing)."""
        abuela = recetas_abuela.RecetasDeLaAbuela({})
        return {norm_url(r.get("URL")) for r in abuela._load(client).values()}

    def _load(self, client):
        if self._rows is None:
            self._ensure_csv(client)
            known = self._known_urls(client)
            csv.field_size_limit(1 << 30)
            self._rows = {}
            with safe_open(LOCAL, newline="", encoding="utf-8-sig") as f:
                for row in csv.DictReader(f):
                    url = norm_url(row.get("url"))
                    if not url or url in known or site_of(url) not in SITES + GLUED_SITES:
                        continue
                    if not clean(row.get("ingredients")) or not clean(row.get("steps")):
                        continue
                    self._rows.setdefault(item_id_of(url), row)  # first copy of a URL wins
        return self._rows

    def discover(self, client):
        return [i for i in self._load(client) if self.still_offered(i)]

    def still_offered(self, item_id):
        """The glued sites (recetas.com, recetasgratis.net) are no longer harvested from this
        CSV: their pages are read directly by the recetas-com and recetasgratis-web sources
        (D-074). Rows already harvested stay as they are and can still be rebuilt."""
        row = (self._rows or {}).get(str(item_id))
        return row is None or site_of(row.get("url")) not in GLUED_SITES

    def fetch(self, client, item_id):
        row = self._load(client).get(str(item_id))
        if row is None:
            return {"item_id": item_id}, None
        row = {k: v for k, v in row.items() if k}
        return row, self.to_raw(row, item_id)

    def to_raw(self, row, item_id):
        if not row or not row.get("url"):
            return None
        url = clean(row.get("url"))
        site = site_of(url)
        if site in GLUED_SITES:
            return self.glued_raw(row, item_id, url)
        ingredients = split_ingredients(site, row.get("ingredients"))
        steps = split_steps(site, row.get("steps"))
        if not ingredients and not steps:
            return None
        return {
            "copy_of": None, "item_id": item_id, "url": url, "original_url": url,
            "url_shared": False, "title": tidy_title(row.get("title")), "author": None,
            "language": self.language, "servings_raw": None, "time_raw": None,
            "difficulty_raw": None, "ingredients": ingredients, "steps": steps,
            "cuisine": None, "tags": [],
        }

    def glued_raw(self, row, item_id, url):
        """A glued row: the text blocks go to the sections stage as they are (D-070)."""
        ingredients, steps = (row.get("ingredients") or "").strip(), (row.get("steps") or "").strip()
        if not ingredients and not steps:
            return None
        title = tidy_title(row.get("title"))
        return {
            "copy_of": None, "item_id": item_id, "url": url, "original_url": url,
            "url_shared": False, "title": title, "title_in_steps": not title, "author": None,
            "language": self.language, "servings_raw": None, "time_raw": None,
            "difficulty_raw": None, "ingredients": [], "steps": [],
            "ingredients_text": ingredients, "steps_text": steps, "cuisine": None, "tags": [],
        }
