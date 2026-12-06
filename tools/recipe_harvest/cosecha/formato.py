"""Turn one downloaded recipe into the final format (docs/recetas/formato_final_recetas.md).

Input: a "raw recipe" dict made by a source adapter:
    {"item_id", "title", "url", "author", "language", "servings_raw", "time_raw",
     "difficulty_raw", "ingredients": [str], "steps": [str], "cuisine", "tags"}
Output: (final_dict, doubt_lines). Nothing is invented: what is missing gets a flag.
"""
import datetime
import re
import unicodedata

from .alimentos import FOODS
from .licencias import resolve
from .medidas import parse_minutes, parse_servings
from .troceo import parse_line

FORMAT_VERSION = "1.1"
STEP_NUMBER = re.compile(r"^\s*(?:(?:step|paso)\s*)?\d{1,2}\s*[.):-]\s+", re.I)
# Largest believable amount of one ingredient line, per unit (audit 2026-12-04: "1600 g of
# flour" in a 9-ingredient recipe). Above it the line goes to doubts; nothing is changed.
MAX_AMOUNT = {"gramo": 1000, "mililitro": 1000, "kilogramo": 5, "litro": 5, "libra": 10,
              "onza": 64, "cucharada": 20, "cucharadita": 20, "taza": 12, "pizca": 5,
              "diente": 30, "unidad": 50, "hoja": 20, "rama": 20, "vaso": 10, "lata": 10}
MIN_STEP_MATCH = 0.25  # share of ingredients that must be named somewhere in the steps


def strip_step_number(text):
    """"0. Mix the flour" -> "Mix the flour" (the step order already says it)."""
    return STEP_NUMBER.sub("", text, count=1).strip()


# RecetasDeLaAbuela shifts amounts: "400 g Salsa picante opcional" (the 400 g belongs to
# another line). When the end of the line is not an amount, nothing can be recovered, so
# lines that look shifted go to doubts (review 2026-12-06).
SHIFT_WORDS = re.compile(r"\b(al gusto|opcional|para (?:remojar|rebozar|freir|freír|el|la|las|los)|"
                         r"solo (?:la|lo|el|las|los))\b", re.I)
SOLID_FOODS = re.compile(r"\b(tomates?|puerros?|cebollas?|cebolletas?|ajos?|pimientos?|zanahorias?|"
                         r"patatas?|calabac[ií]n(?:es)?|berenjenas?|hierbas?|especias?|perejil|"
                         r"cilantro|albahaca|or[eé]gano|tomillo|romero|piment[oó]n|comino|canela)\b", re.I)
BIG_VEG = re.compile(r"\b(cebollas?|patatas?|tomates?|pimientos?|calabac[ií]n(?:es)?|berenjenas?|"
                     r"puerros?|boniatos?|coles?|lechugas?|limones?|naranjas?|aguacates?)\b", re.I)
SHIFT_SOURCES = {"recetas-de-la-abuela"}


def shifted_suspect(raw_line, pred):
    """True when a line of a shifting source probably carries another line's amount."""
    qty, unit, name = pred.get("quantity"), pred.get("unit"), pred.get("name") or ""
    if qty is None or not re.match(r"^\s*\d", raw_line):
        return False
    if SHIFT_WORDS.search(re.sub(r"\([^)]*\)", "", raw_line)):
        return True  # "(opcional)" in brackets is a normal note, not a shift
    liquid = re.search(r"\b(salsa|zumo|caldo|concentrad[oa]|pulpa|triturad[oa]|pur[eé])\b", name, re.I)
    if unit in ("mililitro", "litro") and SOLID_FOODS.search(name) and not liquid:
        return True  # "250 ml Tomate maduro"
    if unit in ("gramo", "mililitro") and re.search(r"\b(hierbas?|especias?)\b", name, re.I) and qty >= 20:
        return True  # "50 g Hierbas provenzales"
    return unit == "unidad" and float(qty) > 10 and bool(BIG_VEG.search(name))  # "15 Cebolla morada"


# "10 Hojas de plátano": the leaf itself is the ingredient (to wrap hallacas, tamales,
# dolmas), not the fruit, so the name keeps the word (review 2026-12-06). Laurel, lechuga
# or albahaca leaves are the food itself and stay as they are.
LEAF_ITSELF = re.compile(r"^(pl[aá]tanos?|bananas?|bananos?|bijao|parra|vid|vi[nñ]a|"
                         r"grape(?:vine)?s?|plantains?|banana tree|ma[ií]z|corn|pandan)$", re.I)


def leaf_name(pred, language):
    """Return the ingredient name, keeping "hoja de" when the leaf is what is used."""
    name = pred.get("name")
    if pred.get("unit") != "hoja" or not name or not LEAF_ITSELF.match(name.strip()):
        return name
    return f"{name.strip()} leaf" if language == "en" else f"hoja de {name.strip()}"


def implausible(pred):
    limit = MAX_AMOUNT.get(pred.get("unit"))
    qty = pred.get("quantity")
    return limit is not None and qty is not None and float(qty) > limit


def _plain(text):
    text = unicodedata.normalize("NFKD", (text or "").lower())
    return "".join(c for c in text if not unicodedata.combining(c))


def step_match(ingredients, steps):
    """Share of ingredients (with a word of 4+ letters) whose word appears in the steps.
    None when there is too little to judge. A very low share means the steps belong to
    another dish (audit: TheMealDB "Beef Mechado")."""
    text = _plain(" ".join(steps))
    judged = found = 0
    for name in ingredients:
        words = [w for w in re.findall(r"[a-z]+", _plain(name)) if len(w) >= 4]
        if not words:
            continue
        judged += 1
        stems = {w[:-2] if w.endswith("es") and len(w) > 5 else w.rstrip("s") for w in words}
        found += any(stem in text for stem in stems)
    return None if judged < 4 or not text else found / judged


# Steps that are not steps: links to other recipes, sign-offs (audit 2026-12-06).
JUNK_STEP = re.compile(r"^(?:en [^|]{2,40}\s\||(?:share and )?enjoy\W*$|bon app[ée]tit\W*$|"
                       r"buen provecho\W*$)", re.I)
MAX_FOREIGN_FOODS = 5  # steps naming this many unlisted foods: another dish, or a list with gaps


def foreign_foods(ingredient_texts, steps, language):
    """Foods the steps name that no ingredient line mentions ("vinegar", "ginger"...)."""
    listed = _plain(" ".join(ingredient_texts))
    text = _plain(" ".join(steps))
    found = []
    for food in FOODS.get(language) or []:
        word = _plain(food)
        if re.search(r"\b" + re.escape(word) + r"(?:s|es)?\b", text) and word not in listed:
            found.append(food)
    return found


DIFFICULTY = {"muy baja": "easy", "baja": "easy", "facil": "easy", "fácil": "easy", "easy": "easy",
              "media": "medium", "medium": "medium", "alta": "hard", "muy alta": "hard",
              "dificil": "hard", "difícil": "hard", "hard": "hard"}


def map_difficulty(raw):
    if not raw:
        return None
    text = str(raw).lower().replace("dificultad", "").strip()
    return DIFFICULTY.get(text)


def merge_notes(lines):
    """A line that is only a note in brackets ("(remojados ½ hora en agua)") belongs to the
    ingredient before it, not to a new ingredient."""
    merged = []
    for line in lines:
        text = line.strip()
        if merged and text.startswith("(") and text.endswith(")"):
            merged[-1] = f"{merged[-1]} {text}"
        else:
            merged.append(line)
    return merged


def build(raw, source, batch, settings, line_parser=parse_line):
    flags = []
    servings = parse_servings(raw.get("servings_raw"))
    if servings is None:
        flags.append("servings_missing")
    minutes = parse_minutes(raw.get("time_raw"))
    if minutes is None:
        flags.append("time_missing")
    elif minutes > 24 * 60:
        flags.append("time_suspect")
    difficulty = map_difficulty(raw.get("difficulty_raw"))
    if difficulty is None:
        difficulty = "medium"
        flags.append("difficulty_assumed")

    ingredients, doubts, counts = [], [], {"reglas": 0, "modelo": 0, "dudas": 0}
    moved = False
    for order, line in enumerate(merge_notes(raw.get("ingredients") or []), start=1):
        result = line_parser(line, settings=settings)
        pred = result["pred"] or {}
        moved = moved or bool(result.get("moved"))
        if result["source"] != "dudas" and implausible(pred):
            result = {**result, "source": "dudas", "problems": ["implausible amount"]}
        elif (result["source"] != "dudas" and source.get("id") in SHIFT_SOURCES
              and not result.get("moved") and shifted_suspect(line, pred)):
            result = {**result, "source": "dudas", "problems": ["amount may belong to another line"]}
        counts[result["source"]] += 1
        status = "doubt" if result["source"] == "dudas" else "ok"
        if status == "doubt":
            doubts.append({"sort_order": order, "raw_text": line, "problems": result["problems"],
                           "pred": pred, "second": result.get("second")})
        ingredients.append({
            "sort_order": order, "raw_text": line,
            "quantity": None if pred.get("quantity") is None else float(pred["quantity"]),
            "unit": pred.get("unit"),
            "name": leaf_name(pred, raw.get("language") or source.get("language")),
            "section": None, "optional": bool(pred.get("optional", False)), "is_key": False,
            "resolution": {"status": status, "ingredient_id": None, "unit_note": None,
                           "notes": pred.get("note"), "parsed_by": result["source"]},
        })
    if not ingredients:
        flags.append("no_ingredients")
    texts = [strip_step_number(s) for s in raw.get("steps") or [] if s and s.strip()]
    texts = [t for t in texts if not JUNK_STEP.match(t)]
    steps = [{"step_number": i, "instruction": t, "rewritten": False}
             for i, t in enumerate((t for t in texts if t), start=1)]
    if not steps:
        flags.append("no_steps")
    share = step_match([i["name"] or i["raw_text"] for i in ingredients], [s["instruction"] for s in steps])
    if share is not None and share < MIN_STEP_MATCH:
        flags.append("steps_mismatch")
        doubts.append({"sort_order": None, "raw_text": None, "pred": None, "second": None,
                       "problems": [f"steps name only {share:.0%} of the ingredients"]})
    language = raw.get("language") or source.get("language")
    foreign = foreign_foods([i["raw_text"] for i in ingredients], [s["instruction"] for s in steps],
                            language)
    if len(foreign) >= MAX_FOREIGN_FOODS:
        if "steps_mismatch" not in flags:
            flags.append("steps_mismatch")
        doubts.append({"sort_order": None, "raw_text": None, "pred": None, "second": None,
                       "problems": ["steps use foods missing from the list: " + ", ".join(foreign)]})
    elif foreign:
        flags.append("ingredients_maybe_missing")
    if moved:
        flags.append("amount_moved")
    if doubts:
        flags.append("has_doubts")
    traced, trace_flags = resolve(raw, source)
    flags.extend(trace_flags)

    final = {
        "format_version": FORMAT_VERSION,
        "source": {
            "name": source["name"], "url": raw.get("url"), "original_author": raw.get("author"),
            "origin": "system", "retrieved_at": datetime.date.today().isoformat(), **traced,
        },
        "recipe": {
            "title": raw.get("title"), "language": raw.get("language") or source.get("language"),
            "servings": servings, "prep_time_minutes": minutes, "difficulty": difficulty,
            "cuisine": raw.get("cuisine"), "tags": raw.get("tags") or [], "nutrition": None,
        },
        "ingredients": ingredients,
        "steps": steps,
        "quality": {"review_status": "draft", "flags": flags},
        "harvest": {"batch": batch, "source_id": source["id"], "item_id": str(raw["item_id"]),
                    "lines": counts, "servings_raw": raw.get("servings_raw"),
                    "time_raw": raw.get("time_raw")},
    }
    return final, doubts
