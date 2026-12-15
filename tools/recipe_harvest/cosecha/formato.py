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
from .patrones import settle
from .normalizar import normalize_item
from .revision import answered_lines
from .revision import apply as apply_reviews
from .troceo import parse_line

FORMAT_VERSION = "1.2"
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


# "Sal y aceite de oliva": two basic seasonings on one line, with no amount. The parser
# kept only the first one and hid the second in the note (round review 2026-12-07), so
# such lines are split in two. Any other line joining foods with "y"/"and" and no amount
# goes to doubts, because the split cannot be done safely.
SEASONING = re.compile(r"^(?:sal(?: gorda| fina| marina| en escamas)?|pimienta(?: negra| negro| blanca)?(?: molida| reci[eé]n molida)?|"
                       r"aceite(?: de oliva)?(?: virgen)?(?: extra)?|salt|(?:black |white )?pepper|"
                       r"(?:extra virgin )?olive oil|oil|"
                       # spices and water also come in pairs or lists with no amount: "Sal,
                       # pimienta y comino al gusto", "Pimentón dulce y cúrcuma", "Agua y sal
                       # para cocinar los tamales", "Sal o pimienta" (batches 7-9, D-067)
                       r"comino(?: molido)?|cumin|c[uú]rcuma|turmeric|piment[oó]n(?: dulce| picante| ahumado)?|"
                       r"paprika|or[eé]gano(?: seco)?|oregano|canela(?: molida)?|cinnamon|nuez moscada|nutmeg|"
                       r"ajo en polvo|garlic powder|agua|water)$", re.I)
JOINER = re.compile(r"\s+(?:y|and|&)\s+", re.I)
SPLIT_JOINER = re.compile(r"\s+(?:y|and|&|o|or)\s+|\s*,\s*", re.I)
TRAILING = re.compile(r",?\s+(al gusto|a su gusto|a gusto|para probar|to taste|c\.?\s?s\.?|"
                      r"cantidad necesaria|para (?:cocinar|servir|freír|freir|adornar|decorar)\b.*)$", re.I)


def split_seasonings(lines):
    """Split "Sal y aceite de oliva" into "Sal" and "aceite de oliva" (amount-free lines only).
    Up to four seasonings joined by y/and/o/or or commas; "negro" is read as "negra"."""
    result = []
    for line in lines:
        text = line.strip()
        if any(ch.isdigit() for ch in text) or "(" in text:
            result.append(line)
            continue
        tail = TRAILING.search(text)
        core = text[:tail.start()] if tail else text
        parts = [p for p in SPLIT_JOINER.split(core) if p.strip()]
        if 2 <= len(parts) <= 4 and all(SEASONING.match(p.strip()) for p in parts):
            suffix = f" {tail.group(1)}" if tail else ""
            result.extend(re.sub(r"\bnegro$", "negra", p.strip(), flags=re.I) + suffix for p in parts)
        else:
            result.append(line)
    return result


# "pelada y picada", "lavadas y limpias", "Sliced and Seeded", "y más para servir": the
# joiner links two ways of preparing one food, not two foods (batches 7-9, D-066).
PREP_WORD = re.compile(r"^(?:[a-záéíóúñ]+(?:ad|id)[oa]s?|limpi[oa]s?|sec[oa]s?|frescos?|frescas?|"
                       r"[a-z]+ed)$", re.I)
MORE_WORD = re.compile(r"^(?:m[aá]s|more|extra)$", re.I)
AMOUNT_MARK = re.compile(r"[\d½¼¾⅓⅔⅛]")


def joined_foods(raw_line):
    """True for an amount-free line that still joins two foods ("Berros y tomates cherry")."""
    text = re.sub(r"\([^)]*\)", "", raw_line)
    if AMOUNT_MARK.search(text):
        return False
    for m in JOINER.finditer(text):
        before = re.findall(r"[^\s,]+", text[:m.start()])
        after = re.findall(r"[^\s,]+", text[m.end():])
        if after and MORE_WORD.match(after[0]):
            continue
        if before and after and PREP_WORD.match(before[-1]) and PREP_WORD.match(after[0]):
            continue
        return True
    return False


# "25 Salsa de ostras", "5 Chilli Powder": a bare number on a food that is not counted in
# pieces. The source left out the unit, so "25 unidades" is wrong; the line goes to doubts.
UNCOUNTABLE = re.compile(r"\b(salsas?|sauces?|polvo|powder|molid[oa]s?|ground|aceites?|oils?|vinagres?|"
                         r"vinegars?|vinos?|wines?|zumos?|juices?|caldos?|stocks?|broths?|fumet|leches?|"
                         r"milks?|natas?|creams?|miel|honey|siropes?|syrups?|harinas?|flours?|az[uú]car|sugars?|"
                         r"sal|salt|aguas?|waters?|especias?|spices?|piment[oó]n|paprika|comino|cumin|"
                         r"sake|mirin|licor|liqueur|ron|rum|brandy|co[nñ]ac|cerveza|beer|tomate (?:rallado|"
                         r"triturado|frito)|pur[eé]|pasta de|paste|mantequilla|butter|yogur(?:t)? griego|"
                         r"queso (?:crema|rallado)|levadura|yeast|bicarbonato|baking|"
                         # herbs, ginger, condiments, extracts, zest and cooked pulses have no
                         # natural piece either (second-look review 2026-12-09, D-054)
                         r"perejil|parsley|cilantro|coriander|albahaca|basil|menta|mint|hierbabuena|"
                         r"tomillo|thyme|romero|rosemary|eneldo|dill|or[eé]gano|oregano|cebollino|chives|"
                         r"jengibre|ginger|alcaparras?|capers?|esencias?|extractos?|extracts?|vainilla|"
                         r"vanilla|ralladura|zest|pan rallado|breadcrumbs?|gochujang|miso|tahini|harissa|"
                         r"alubias?|jud[ií]as|beans?|garbanzos?|chickpeas?|lentejas?|lentils?|mashed|"
                         r"tofu|cayenne)\b", re.I)
PIECE_WORDS = re.compile(r"\b(cubos?|cubitos?|cubes?|pastillas?|tabletas?|sobres?|sachets?|tarros?|jars?|botes?|"
                         r"latas?|cans?|tins?|envases?|pots?|vasos?|briks?|bricks?|sticks?|barras?|bars?|"
                         r"blocks?|bloques?|hojas?|sheets?|l[aá]minas?|unidad(?:es)?)\b", re.I)


# In Colombia "pimentón" is the bell pepper, counted in pieces ("1 pimentón rojo"), not the
# Spanish paprika powder (batches 7-9, D-066). Only for the Colombian recetas-cocina rows.
PIECE_SOURCES = {"recetas-cocina"}
PEPPER_POWDER = re.compile(r"\b(molid[oa]|polvo|dulce|picante|ahumad[oa]|de la vera|powder)\b", re.I)


def unitless_bulk(raw_line, pred, source_id=None):
    """True when a bare number was read as pieces of something that is not counted in pieces,
    or when the line counts in "parts" ("6 parts Thyme")."""
    if re.search(r"\bparts?\b", raw_line, re.I) and pred.get("quantity") is not None:
        return True
    if pred.get("unit") != "unidad" or pred.get("quantity") is None:
        return False
    name = pred.get("name") or ""
    if (source_id in PIECE_SOURCES and re.search(r"\bpiment[oó]n(?:es)?\b", name, re.I)
            and not PEPPER_POWDER.search(raw_line + " " + name)):
        name = re.sub(r"\bpiment[oó]n(?:es)?\b", "", name, flags=re.I)
    return bool(UNCOUNTABLE.search(name)) and not PIECE_WORDS.search(raw_line)


# "5 Jamón cocido", "8 Queso Gouda", "12 Bacon": cold cuts and cheese are usually counted
# in slices, but the source wrote no unit, so "5 unidades" could be read as 5 whole pieces
# (round review 2026-12-07). Such lines go to doubts; a whole piece ("1 Ham Hock",
# "1 Paleta de jamón") is left alone.
SLICED = re.compile(r"\b(jam[oó]n|bacon|beicon|bac[oó]n|panceta|lac[oó]n|mortadela|salami|salchich[oó]n|"
                    r"pastrami|prosciutto|fiambre|pavo (?:cocido|braseado|ahumado)|ham|"
                    r"queso|cheese|"
                    # sliced bread: "3 Pan de molde", "2 Bread" are slices, not loaves (D-056)
                    r"pan de molde|bread)\b", re.I)
# "2 sliced Bacon" still means 2 slices read as "unidad": a written "sliced" or "slices" does
# not exempt the line (round review 2026-12-08). Lines read as "loncha"/"rodaja" never reach
# this check, because it only looks at "unidad".
WHOLE_PIECE = re.compile(r"\b(hock|bones?|huesos?|codillos?|patas?|paletas?|piernas?|piezas?|enteros?|"
                         r"whole|joints?|cuñas?|wedges?|tacos?|bolas?|balls?|"
                         r"rulos?|logs?|crema|cream|rallado|grated|en polvo|"
                         r"naan|pitta|pita|buns?|rolls?|loaf|loaves|barras?|baguettes?|panecillos?|"
                         r"breadcrumbs?)\b", re.I)


def unitless_slices(raw_line, pred):
    """True when a bare number was read as pieces of a cold cut or cheese sold in slices."""
    if pred.get("unit") != "unidad" or pred.get("quantity") is None:
        return False
    if not re.match(r"^\s*[\d½¼¾⅓⅔][\d\s/.,]*\s*[A-Za-zÁÉÍÓÚáéíóúÑñ]", raw_line):
        return False
    name = pred.get("name") or ""
    return bool(SLICED.search(name)) and not WHOLE_PIECE.search(raw_line + " " + name)


# "3 chopped Garlic", "4 Apio", "1 chopped Celery": garlic is counted in cloves and celery in
# stalks, but "unidad" could be read as whole heads, about ten times more (round review
# 2026-12-08). Without a written clove, head or stalk word the line goes to doubts. Spring
# garlic ("2 ajos tiernos") and celeriac are whole pieces and are left alone.
CLOVE_OR_STALK_FOODS = re.compile(r"\b(ajos?|garlic|apio|celery)\b", re.I)
CLOVE_OR_STALK_WORDS = re.compile(r"\b(dientes?|cloves?|cabezas?|heads?|bulbs?|bulbos?|ramas?|ramitas?|"
                                  r"stalks?|sticks?|ribs?|tallos?|pencas?|tiernos?|tender|green|spring|"
                                  r"nabo|root|celeriac|polvo|powder|granulado|granulated|sal|salt|"
                                  r"semillas?|seeds?|pasta|paste|negro|black)\b", re.I)


def unitless_cloves(raw_line, pred):
    """True when a bare number was read as whole pieces of garlic or celery."""
    if pred.get("unit") != "unidad" or pred.get("quantity") is None:
        return False
    if not re.match(r"^\s*[\d½¼¾⅓⅔][\d\s/.,]*\s*[A-Za-zÁÉÍÓÚáéíóúÑñ]", raw_line):
        return False
    name = pred.get("name") or ""
    return bool(CLOVE_OR_STALK_FOODS.search(name)) and not CLOVE_OR_STALK_WORDS.search(raw_line + " " + name)


# RecetasDeLaAbuela (Vitónica rows) also garbles small amounts: "3 ml Claras de huevo",
# "5 ml Leche" (round review 2026-12-08). A few millilitres only make sense for seasonings,
# extracts and condiments; on any other food the line goes to doubts.
TINY_ML_OK = re.compile(r"\b(especias?|molid[oa]s?|c[uú]rcuma|comino|piment[oó]n|canela|jengibre|"
                        r"vinagres?|aceites?|esencias?|extractos?|vainilla|aromas?|zumos?|salsas?|soja|"
                        r"mostaza|licor|ron|brandy|co[nñ]ac|vino|sal|levadura|edulcorante|colorante|"
                        r"sirope|miel|agua de azahar|tabasco|perrins|worcestershire)\b", re.I)
TINY_ML = 10


def tiny_volume_suspect(pred):
    qty, unit, name = pred.get("quantity"), pred.get("unit"), pred.get("name") or ""
    return (unit == "mililitro" and qty is not None and float(qty) < TINY_ML
            and not TINY_ML_OK.search(name))


# Bolita di Keshi: the list says "1 beaten Eggs", the steps say "6 eggs" (round review
# 2026-12-08). When the steps give a larger count of a counted ingredient than the list,
# one of the two is wrong: the line goes to doubts.
# A fraction or decimal is not a count: the "2" of "1/2 egg" or "1.5 eggs" is skipped
# (review 2026-12-08: four lines sent to doubts by mistake).
STEP_COUNT = re.compile(r"(?<![\d/.,])(\d{1,2})(?![\d/.,])\s+(?:[a-záéíóúñ]+\s+)?([a-záéíóúñ]{3,})", re.I)


def _singular(word):
    word = _plain(word)
    if len(word) > 5 and word.endswith(("oes", "ones", "ses")):
        return word[:-2]  # tomatoes, limones
    if len(word) > 3 and word.endswith("s") and not word.endswith("ss"):
        return word[:-1]  # eggs, huevos
    return word


def steps_count_mismatch(ingredient, steps):
    """Return the larger count the steps give for this counted ingredient, or None."""
    if ingredient.get("unit") != "unidad" or ingredient.get("quantity") is None:
        return None
    words = [_singular(w) for w in re.findall(r"[a-záéíóúñ]{3,}", (ingredient.get("name") or "").lower())]
    if not words:
        return None
    head = words[-1] if ingredient.get("language") == "en" else words[0]
    found = None
    for step in steps:
        for number, word in STEP_COUNT.findall(step):
            if _singular(word) == head and float(number) > float(ingredient["quantity"]):
                found = max(found or 0, int(number))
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


# "4 cucharaditas de jugo de", "½ cucharadita de ralladura de": the food was cut off in the
# source; the line cannot be read with certainty (review of doubts, 2026-12-09).
CUT_OFF = re.compile(r"\b(de|del|of|con|with|y|and|o|or)\s*[,.;:]?\s*$", re.I)
# "Ralladura de ½": the food after the amount is missing (yanuq, batch 6).
CUT_OFF_AMOUNT = re.compile(r"\b(de|del|of)\s+[\d½¼¾⅓⅔/.,\s]+$", re.I)


def cut_off(line):
    return bool(CUT_OFF.search(line or "") or CUT_OFF_AMOUNT.search(line or ""))


def line_check(line, pred, source_id, moved=False):
    """The code checks every accepted line must pass, in order; returns the first problem or
    None. Used by build() and by the second look at doubtful lines (repaso.py, D-053)."""
    if implausible(pred):
        return "implausible amount"
    if cut_off(line):
        return "line cut off"
    if joined_foods(line):
        return "two foods on one line"
    if unitless_slices(line, pred):
        return "number without unit on a food usually sliced"
    if unitless_cloves(line, pred):
        return "number without unit on a food counted in cloves or stalks"
    if source_id in SHIFT_SOURCES and tiny_volume_suspect(pred):
        return "very small volume for this food"
    if unitless_bulk(line, pred, source_id):
        return "number without unit on a food not counted in pieces"
    if source_id in SHIFT_SOURCES and not moved and shifted_suspect(line, pred):
        return "amount may belong to another line"
    return None


def build(raw, source, batch, settings, line_parser=parse_line, retry=None, corrections=None):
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

    ingredients, doubts, counts = [], [], {"reglas": 0, "modelo": 0, "patron": 0, "dudas": 0}
    # lines already answered in revision/correcciones.json keep that answer (D-057/D-067)
    answered = answered_lines(corrections, source.get("id"), raw.get("title"))
    moved = False
    # D-070: the sections stage gives groups of lines under a heading ("Para la salsa");
    # a raw recipe without groups is one group with no heading, as before.
    groups = raw.get("ingredient_groups") or [[None, raw.get("ingredients") or []]]
    lines = [(section, line) for section, group in groups
             for line in split_seasonings(merge_notes(group))]
    for order, (section, line) in enumerate(lines, start=1):
        result = line_parser(line, settings=settings)
        pred = result["pred"] or {}
        moved = moved or bool(result.get("moved"))
        if result["source"] != "dudas":
            problem = line_check(line, pred, source.get("id"), bool(result.get("moved")))
            if problem:
                result = {**result, "source": "dudas", "problems": [problem]}
        if result["source"] == "dudas" and normalize_item(line) not in answered:
            # D-067: a doubt that matches a pattern Enrique approved is answered by that
            # pattern, and the answer must still pass every line check.
            settled = settle(line, pred, result.get("problems") or [], source.get("id"))
            if settled and not line_check(line, settled[0], source.get("id")):
                pred = settled[0]
                result = {**result, "source": "patron", "problems": [], "pattern": settled[1]}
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
            "section": section, "optional": bool(pred.get("optional", False)), "is_key": False,
            "resolution": {"status": status, "ingredient_id": None, "unit_note": None,
                           "notes": pred.get("note"), "parsed_by": result["source"]},
        })
        if result.get("pattern"):
            ingredients[-1]["resolution"]["pattern"] = result["pattern"]
    if not ingredients:
        flags.append("no_ingredients")
    texts = [strip_step_number(s) for s in raw.get("steps") or [] if s and s.strip()]
    texts = [t for t in texts if not JUNK_STEP.match(t)]
    steps = [{"step_number": i, "instruction": t, "rewritten": False}
             for i, t in enumerate((t for t in texts if t), start=1)]
    if not steps:
        flags.append("no_steps")
    for maybe in raw.get("step_doubts") or []:
        # Filler that cannot be told with certainty stays in the step and goes to doubts.
        # Like the recipe-level doubts (raw_text None): the sentence is in the problem text.
        doubts.append({"sort_order": None, "raw_text": None, "pred": None, "second": None,
                       "problems": [f"step {maybe['step']} may hold text that is not part of the "
                                    f"recipe ({maybe['rule']}): {maybe['text']}"]})
    language = raw.get("language") or source.get("language")
    for item in ingredients:
        if item["resolution"]["status"] != "ok":
            continue
        more = steps_count_mismatch({**item, "language": language}, [s["instruction"] for s in steps])
        if more:
            item["resolution"]["status"] = "doubt"
            counts[item["resolution"]["parsed_by"]] -= 1
            counts["dudas"] += 1
            doubts.append({"sort_order": item["sort_order"], "raw_text": item["raw_text"],
                           "problems": [f"the steps say {more}, the list says {item['quantity']:g}"],
                           "pred": None, "second": None})
    if retry is not None:
        # D-053: the local model takes a second look at each doubtful line with the reason
        # and the recipe as context. Accepted only when certain, agreed and backed by the
        # written text (see repaso.py); everything else stays in doubts for Claude.
        counts.setdefault("repaso", 0)
        context = {"lines": [i["raw_text"] for i in ingredients],
                   "steps": [s["instruction"] for s in steps],
                   "source_id": source.get("id"), "language": language}
        kept = []
        reviewed = answered_lines(corrections, source.get("id"), raw.get("title"))
        for doubt in doubts:
            item = next((i for i in ingredients if i["sort_order"] == doubt["sort_order"]), None)
            if normalize_item(doubt["raw_text"]) in reviewed:
                kept.append(doubt)  # Claude already reviewed this line (D-057): its answer wins
                continue
            answer = retry(doubt["raw_text"], doubt["problems"], context, settings) if item else None
            if not answer:
                kept.append(doubt)
                continue
            pred, evidence = answer
            item["quantity"] = None if pred.get("quantity") is None else float(pred["quantity"])
            item["unit"] = pred.get("unit")
            item["name"] = leaf_name(pred, language)
            item["optional"] = bool(pred.get("optional", False))
            item["resolution"].update(status="ok", notes=pred.get("note"), parsed_by="repaso",
                                      retried={"problems": doubt["problems"], "evidence": evidence})
            counts["dudas"] -= 1
            counts["repaso"] += 1
        if counts["repaso"]:
            flags.append("doubts_resolved_by_model")
        doubts = kept
    share = step_match([i["name"] or i["raw_text"] for i in ingredients], [s["instruction"] for s in steps])
    if share is not None and share < MIN_STEP_MATCH:
        flags.append("steps_mismatch")
        doubts.append({"sort_order": None, "raw_text": None, "pred": None, "second": None,
                       "problems": [f"steps name only {share:.0%} of the ingredients"]})
    foreign = foreign_foods([i["raw_text"] for i in ingredients], [s["instruction"] for s in steps],
                            language)
    if len(foreign) >= MAX_FOREIGN_FOODS:
        if "steps_mismatch" not in flags:
            flags.append("steps_mismatch")
        doubts.append({"sort_order": None, "raw_text": None, "pred": None, "second": None,
                       "problems": ["steps use foods missing from the list: " + ", ".join(foreign)]})
    elif foreign:
        flags.append("ingredients_maybe_missing")
    if counts["patron"]:
        flags.append("doubts_resolved_by_pattern")
    if moved:
        flags.append("amount_moved")
    if doubts:
        flags.append("has_doubts")
    traced, trace_flags = resolve(raw, source)
    flags.extend(trace_flags)
    flags.extend(f for f in raw.get("extra_flags") or [] if f not in flags)  # from the stages (D-070)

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
    if raw.get("removed_filler"):
        final["harvest"]["removed_filler"] = raw["removed_filler"]  # audit: nothing vanishes
    if corrections:
        final, doubts = apply_reviews(final, doubts, corrections, source.get("id"))
    return final, doubts
