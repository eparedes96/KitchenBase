"""RecetasDeLaAbuela (somosnlp, Hugging Face): one CSV (about 44.5 MB) downloaded once
into entrada/, then read from disk. Rows were scraped from several sites (mostly
recetasgratis.net): each recipe keeps its original URL and the source licence note."""
import ast
import csv
import io
import json
import re

from ..guard import safe_open, safe_path
from .base import Adapter, clean

CSV_URL = "https://huggingface.co/datasets/somosnlp/RecetasDeLaAbuela/resolve/main/recetasdelaabuela.csv"
LOCAL = "entrada/recetas-de-la-abuela/recetasdelaabuela.csv"
STEP_SPLIT = re.compile(r",?\s*(?=Paso \d+\s*[.:])")
STEP_PREFIX = re.compile(r"^Paso \d+\s*[.:]\s*")

# Vitonica rows: the dataset lost the empty amount slots of the page and slid every later
# amount up one line ("400 g Salsa picante opcional"), so the CSV lines cannot be trusted.
# The right lists were read from vitonica.com and are kept in revision/ (D-059).
VITONICA_FILE = "revision/vitonica_ingredientes.json"


def vitonica_lists():
    try:
        with safe_open(VITONICA_FILE, encoding="utf-8") as f:
            return json.load(f).get("rows", {})
    except OSError:
        return {}


# A comma glued to the next character that is not part of a decimal number ("1,5 kg").
TIGHT_COMMA = re.compile(r"(?<!\d),(?=\S)|(?<=\d),(?=[^\d\s])")


MOJIBAKE = re.compile("[\u00c2\u00c3\u00e2\u00f0][\u0080-\u00bf\u0152-\u2122]")


def fix_mojibake(text):
    """cookpad rows were stored as UTF-8 read as Windows-1252 ("limÃ³n", "ajÃ\xad"): undo it.
    Text that does not decode cleanly is left as it was."""
    if not text or not MOJIBAKE.search(text):
        return text
    raw = bytearray()
    for ch in text:
        if ord(ch) < 256:
            raw.append(ord(ch))
        else:
            try:
                raw.extend(ch.encode("cp1252"))
            except UnicodeEncodeError:
                return text
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return text


def split_list(text):
    """Split a comma-joined list at commas outside brackets; '1,5 kg' stays whole."""
    if not text:
        return []
    text = text.strip()
    if text.startswith("[") and text.endswith("]"):
        try:
            return join_continuations([clean(x) for x in ast.literal_eval(text) if clean(x)])
        except (ValueError, SyntaxError):
            pass
    # yanuq.com rows separate ingredients with a bare comma ("sin piel,1 cebolla") and use
    # ", " inside one ingredient ("1 cebolla, finamente picada"): 8,019 bare against 2,579
    # spaced commas over its 832 rows (D-061). When a text has bare commas, only those split.
    tight = bool(TIGHT_COMMA.search(text))
    parts, depth, current = [], 0, []
    for i, ch in enumerate(text):
        depth += ch in "(["
        depth -= ch in ")]"
        nxt = text[i + 1] if i + 1 < len(text) else " "
        if tight and nxt.isspace():
            current.append(ch)
            continue
        if ch == "," and depth <= 0 and not (nxt.isdigit() and i and text[i - 1].isdigit()):
            parts.append("".join(current))
            current = []
        else:
            current.append(ch)
    parts.append("".join(current))
    return join_continuations([clean(p) for p in parts if clean(p)])


# "Cayena opcional, dependiendo del gusto por el picante": the second piece is a note on
# the first ingredient, not a new one. Only pieces that start with one of these lowercase
# words are joined back, so a plain "sal" in a list still stays its own ingredient.
CONTINUATION = re.compile(
    r"^(dependiendo|seg[uú]n|preferiblemente|aproximadamente|aunque|mejor|si|o|u|para|que|"
    r"sin|con|en|picad[oa]s?|cortad[oa]s?|trocead[oa]s?|rallad[oa]s?|pelad[oa]s?|"
    r"virgen|extra|fresc[oa]s?|molid[oa]s?|maduro?s?|madura?s?|"
    # yanuq.com rows split "1 diente de ajo, finamente picado", "2 pimientos verdes, grandes,
    # sin venas", "Orégano seco, al gusto" into loose pieces (review of doubts, 2026-12-09).
    r"y|ni|al gusto|a gusto|cantidad necesaria|finamente|ligeramente|bien|muy|"
    r"limpi[oa]s?|deshuesad[oa]s?|partid[oa]s?|tostad[oa]s?|batid[oa]s?|cocid[oa]s?|"
    r"escurrid[oa]s?|lavad[oa]s?|grandes?|pequeñ[oa]s?|median[oa]s?|light|desgrasad[oa]s?|"
    # Batch 6 (2026-12-10): more yanuq pieces that had passed silently as ingredients
    # ("longitudinalmente", "trituradas", "suave", "preparado", "cernida") or as doubts.
    r"la cantidad|longitudinalmente|triturad[oa]s?|suaves?|preparad[oa]s?|cernid[oa]s?|"
    r"helad[oa]s?|secad[oa]s?|remojad[oa]s?)\b")


def join_continuations(parts):
    joined = []
    for part in parts:
        if joined and CONTINUATION.match(part):
            joined[-1] = f"{joined[-1]}, {part}"
        else:
            joined.append(part)
    return joined


def split_steps(text):
    if not text:
        return []
    stripped = text.strip()
    if "Paso 1" in text:
        chunks = STEP_SPLIT.split(text)
    elif stripped.startswith("[") and stripped.endswith("]"):
        chunks = split_list(stripped)
    elif "\n" in stripped:
        # yanuq.com: one step per line; its sentences hold commas, so never split at them.
        chunks = stripped.splitlines()
    else:
        # Plain prose with no step marks stays one step: cutting it at every comma left
        # pieces like "la canela" or "peras" as steps (batch 6 review, D-061).
        chunks = [stripped]
    steps = [clean(STEP_PREFIX.sub("", c.strip().rstrip(","))) for c in chunks]
    return [s for s in steps if s]


# yanuq.com step lines that are not steps (D-062, measured over its 832 rows): data lines
# (time, servings, nutrition), credits, and trailing blocks (wine pairing, links to other
# recipes, lunchbox ideas, lúcuma notes) whose loose lines carry no mark of their own.
YANUQ_TIME = re.compile(r"^tiempo\s+(?:de\s+preparaci[oó]n|total)\s*:\s*(.+)$", re.I)
YANUQ_SERVINGS = re.compile(r"^(?:porciones\s*:\s*)?(\d+(?:\s*(?:a|–|-)\s*\d+)?\s*(?:personas|porciones))\.?$", re.I)
YANUQ_NUTRITION = re.compile(r"^(?:(?:carbohidratos|grasas|prote[ií]nas|calor[ií]as|fibra)\b.*\d|"
                             r"\d+(?:[.,]\d+)?\s*(?:k?cal|calor[ií]as)\b)", re.I)
YANUQ_CREDIT = re.compile(r"^(?:receta\s+(?:de|del|proporcionada)\b|colaboraci[oó]n\s+de\b|menci[oó]n\s+honrosa|"
                          r"(?:publicado|editado)\s+por\b|universidad\s)", re.I)
YANUQ_TAIL = re.compile(r"^(?:maridaje\b|\*?\s*l[uú]cuma\s+deshidratada|(?:otr[oa]s|m[aá]s)\b.*:$|"
                        r"(?:pruebe|prepar[ae]|brinde)\b.*:$|(?:sugerencias?|ideas)\s+para\s+(?:la\s+|las\s+)?loncheras?|"
                        r"acompañamientos\s+sugeridos\s*:$)", re.I)


def clean_yanuq_steps(steps):
    """Return (steps, time, servings) with the non-step lines of a yanuq.com recipe removed."""
    kept, time, servings = [], None, None
    for step in steps:
        if YANUQ_TAIL.match(step):
            break
        found = YANUQ_TIME.match(step)
        if found:
            time = time or found.group(1)
            continue
        found = YANUQ_SERVINGS.match(step)
        if found:
            servings = servings or found.group(1)
            continue
        if YANUQ_NUTRITION.match(step) or YANUQ_CREDIT.match(step):
            continue
        kept.append(step)
    return kept, time, servings


def split_tags(*fields):
    """"Bajo en calorías, Sin grasa" -> two tags; repeated tags are kept once."""
    tags = []
    for field in fields:
        for tag in (clean(field) or "").split(","):
            tag = clean(tag)
            if tag and tag not in tags:
                tags.append(tag)
    return tags


class RecetasDeLaAbuela(Adapter):
    id = "recetas-de-la-abuela"
    name = "RecetasDeLaAbuela (somosnlp)"
    language = "es"

    def __init__(self, source_config):
        super().__init__(source_config)
        self._rows = None
        self._url_counts = {}

    def _ensure_csv(self, client):
        if not safe_path(LOCAL).exists():
            data = client.get(CSV_URL, timeout=600)
            with safe_open(LOCAL + ".part", "wb") as f:
                f.write(data)
            safe_path(LOCAL + ".part").replace(safe_path(LOCAL))

    def _load(self, client):
        if self._rows is None:
            self._ensure_csv(client)
            with safe_open(LOCAL, newline="", encoding="utf-8-sig") as f:
                self._rows = {row["Id"]: row for row in csv.DictReader(f) if row.get("Id")}
            for row in self._rows.values():
                url = clean(row.get("URL"))
                self._url_counts[url] = self._url_counts.get(url, 0) + 1
        return self._rows

    def discover(self, client):
        rows = self._load(client)
        return [i for i, r in rows.items() if clean(r.get("Ingredientes"))]

    def fetch(self, client, item_id):
        row = self._load(client).get(str(item_id))
        if row is None:
            return {"Id": item_id}, None
        row = {k: v for k, v in row.items() if k}  # drop the unnamed trailing columns
        return row, self.to_raw(row, item_id)

    def to_raw(self, row, item_id):
        """Raw recipe from the stored CSV row (needs the CSV already on disk for URL counts)."""
        if not row or set(row) <= {"Id"}:
            return None
        # Repair cookpad's broken encoding here, so rebuilds from entrada/ get it too (D-061).
        row = {k: fix_mojibake(v) if isinstance(v, str) else v for k, v in row.items()}
        url = clean(row.get("URL"))
        raw = {
            # Rows copied from Directo al Paladar come from that source directly, which is
            # clean; the copy here has shifted amounts (review 2026-12-06).
            "copy_of": "directo-al-paladar" if "directoalpaladar.com" in (url or "") else None,
            "item_id": item_id, "url": url, "original_url": url,
            # Several recipes pointing at one URL means a listing page, not the recipe.
            "url_shared": self._url_counts.get(url, 1) > 1,
            "title": clean(row.get("Nombre")),
            "author": None, "language": self.language,
            "servings_raw": clean(row.get("Comensales")) or clean(row.get("Porciones")),
            "time_raw": clean(row.get("Duracion")) or clean(row.get("Tiempo")),
            "difficulty_raw": clean(row.get("Dificultad")),
            "ingredients": split_list(row.get("Ingredientes")),
            "steps": split_steps(row.get("Pasos")),
            # "Pais" is the country of the site the row came from, not of the dish (a Thai
            # salad says "España"), so it is not used as the cuisine.
            "cuisine": None,
            "tags": split_tags(row.get("Categoria"), row.get("Categoria 2")),
        }
        if "yanuq.com" in (url or ""):
            raw["steps"], time, servings = clean_yanuq_steps(raw["steps"])
            raw["time_raw"] = raw["time_raw"] or time
            raw["servings_raw"] = raw["servings_raw"] or servings
        if "vitonica.com" in (url or ""):
            checked = vitonica_lists().get(str(item_id))
            if checked:
                raw["ingredients"] = list(checked)
        return raw
