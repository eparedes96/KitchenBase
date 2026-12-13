"""Rule-based ingredient parser (Spanish + English), no AI.

parse() returns (pred, confident). confident is True only for "clean" lines, where the
rules are very likely right; everything else should go to the local model (pinche).
"""
import re

UNITS = {
    "gramo": ["g", "g.", "gr", "grs", "gramo", "gramos"],
    # "½ k (1 lb) de carne molida": yanuq.com writes the kilo as a bare "k" (batch 7).
    "kilogramo": ["kg", "kg.", "k", "kilo", "kilos", "kilogramo", "kilogramos"],
    "mililitro": ["ml", "mililitro", "mililitros", "milliliter", "milliliters",
                  "c.c.", "c.c", "cc", "centímetros cúbicos", "centimetros cubicos"],
    "litro": ["l", "litro", "litros", "liter", "liters", "litre", "litres"],
    "cucharada": ["cucharada", "cucharadas", "cucharada sopera", "cucharadas soperas",
                  "cda.", "cda", "cdas.", "cdas", "tablespoon", "tablespoons", "tbsp", "tbsps", "tbs",
                  "tblsp", "tblsps", "tbls"],
    "cucharadita": ["cucharadita", "cucharaditas", "cucharada postre", "cucharada de postre",
                    "cdta.", "cdta", "cdtas.", "cdtas", "cdita.", "cdita", "teaspoon", "teaspoons", "tsp",
                    # Wikilibros typo repeated in its arroz chaufa pages (batch 9, D-067)
                    "cuchjaradita", "cuchjaraditas"],
    "taza": ["taza", "tazas", "cup", "cups"],
    "pizca": ["pizca", "pizcas", "pinch", "pellizco", "pellizcos"],
    "diente": ["diente", "dientes", "clove", "cloves"],
    "hoja": ["hoja", "hojas", "leaf", "leaves"],
    "rama": ["rama", "ramas", "ramita", "ramitas", "palito", "palitos", "sprig", "sprigs",
             "stick", "sticks", "tallo", "tallos", "stalk", "stalks"],
    "chorro": ["chorro", "chorrito", "splash"],
    "puñado": ["puñado", "puñados", "handful"],
    "trozo": ["trozo", "trozos", "corte", "cortes", "piece"],
    "rodaja": ["rodaja", "rodajas", "slice", "slices"],
    "vaso": ["vaso", "vasos"],
    "unidad": ["unidad", "unidades", "count"],
    "filete": ["filete", "filetes", "fillet", "fillets"],
    "lata": ["lata", "latas", "tin", "tins", "can", "cans"],
    "paquete": ["paquete", "paquetes", "pack", "package", "sobre", "sobres", "bolsa", "bolsas",
                "caja", "cajas"],
    "envase": ["pot", "tarro", "envase", "botella", "botellas", "bottle", "bottles"],
    "libra": ["lb", "lbs", "libra", "libras", "pound", "pounds"],
    "onza": ["oz", "oz.", "ounce", "ounces"],
}
ALIASES = sorted(((a, u) for u, al in UNITS.items() for a in al), key=lambda x: -len(x[0]))
FRACTIONS = {"½": 0.5, "¼": 0.25, "¾": 0.75, "⅓": 1 / 3, "⅔": 2 / 3}
# Mixed amounts come first so "1 ½ cucharadita", "1 y ½ tazas", "1-1 / 4 libras" and
# "2-1/2 cups" are read whole, not as "1" plus a name starting with "½" (batches 7-9, D-066).
_SEP = r"(?:\s*-\s*|\s+(?:y|and)\s+|\s+)"
NUM = (r"(\d+" + _SEP + r"\d+\s*/\s*\d+|\d+(?:\s+(?:y|and)\s+|\s*)[½¼¾⅓⅔]|\d+\s*/\s*\d+"
       r"|\d+(?:[.,]\d+)?|[½¼¾⅓⅔])")
DUAL_MEASURE = re.compile(r"/\s*([\d½¼¾⅓⅔.,]+\s*(?:fl\.?\s*oz|oz|lbs?|cups?|tbsp|tsp)\b\.?)\s*", re.I)


def to_number(text):
    text = text.strip()
    if text in FRACTIONS:
        return FRACTIONS[text]
    m = re.fullmatch(r"(\d+)" + _SEP + r"(\d+)\s*/\s*(\d+)", text)
    if m:
        return float(m.group(1)) + float(m.group(2)) / float(m.group(3))
    m = re.fullmatch(r"(\d+)(?:\s+(?:y|and)\s+|\s*)([½¼¾⅓⅔])", text)
    if m:
        return float(m.group(1)) + FRACTIONS[m.group(2)]
    if "/" in text:
        a, b = text.split("/")
        return float(a) / float(b)
    return float(text.replace(",", "."))


def _parse_fields(raw):
    """Return (pred, unit_found): the plain rule-based split of one line."""
    text = raw.strip().rstrip(".")
    note = None
    m = re.search(r"\(([^)]*)\)", text)
    if m:
        note = m.group(1).strip()
        text = (text[:m.start()] + text[m.end():]).strip()
    m = re.match(NUM + r"\s*(.*)", text)
    if not m:
        return {"quantity": None, "unit": None, "name": text.lower(), "note": note}, False
    qty, rest = to_number(m.group(1)), m.group(2).strip()
    unit = None
    low = rest.lower()
    for alias, canonical in ALIASES:
        if re.match(re.escape(alias) + r"(?![a-záéíóúñ])", low):
            unit, rest = canonical, rest[len(alias):].lstrip(".").strip()  # "250 c.c.de aceite"
            break
    # "175g/6oz butter": keep the metric amount, move the imperial one to the note.
    dual = DUAL_MEASURE.match(rest)
    if unit and dual:
        rest = rest[dual.end():].strip()
        note = (note + "; " if note else "") + dual.group(1).strip()
    rest = re.sub(r"^(de|of)\s+", "", rest, flags=re.I)
    # "750g piece Beef Fillet": the piece word is not part of the name.
    if unit:
        piece = re.match(r"(pieces?|piezas?)\s+", rest, flags=re.I)
        if piece:
            rest = rest[piece.end():]
            note = (note + "; " if note else "") + piece.group(1).lower()
    name, _, tail = rest.partition(",")
    if tail:
        note = (note + "; " if note else "") + tail.strip()
    pred = {"quantity": qty, "unit": unit or "unidad", "name": name.strip().lower(), "note": note}
    return pred, unit is not None


RISKY_WORDS = (" o ", " or ", "opcional", "optional", " y medio", " y media", " and a half")


def is_clean(raw, pred, unit_found):
    """True when the line is simple enough to trust the rules without asking the model."""
    text = raw.strip()
    low = " " + text.lower() + " "
    if not re.match(NUM, text):
        return False  # must start with a number
    _, _, after_first = text.partition(" ")
    if any(word in low for word in RISKY_WORDS):
        return False
    if not pred["name"]:
        return False  # "3 Cloves" (the spice) or a bare "2 cucharadas": the unit ate the name
    if any(ch in text for ch in "(,:") or "/" in after_first:
        return False
    if re.search(r"\d\s*-\s*\d", text):
        return False  # ranges such as "1-2"
    if "count" in low and pred["unit"] == "unidad":
        return False  # "6count Queso": slices or units? ambiguous
    # Only trust the rules when they recognised a written unit. Count lines ("2 large eggs",
    # "5 huevos enteros") need plurals and adjectives removed, which the model does better.
    return unit_found


EXTRA_UNIT_WORDS = {"mililitro": ["cl"],
                    "rodaja": ["tajada", "tajadas", "rebanada", "rebanadas"],
                    "loncha": ["loncha", "lonchas", "slice", "slices", "tajada", "tajadas",
                               "rebanada", "rebanadas", "tira", "tiras", "strip", "strips"]}


def unit_written(raw, unit):
    """True when the line itself shows the unit (or the unit needs no word: unidad / none).
    Used to catch a model that invents a unit, e.g. "20 Mantequilla" -> 20 g."""
    if unit in (None, "", "unidad"):
        return True
    words = UNITS.get(unit, []) + EXTRA_UNIT_WORDS.get(unit, []) + [unit]
    low = raw.lower()
    return any(re.search(r"(?<![a-záéíóúñ])" + re.escape(w.rstrip(".")) + r"(?![a-záéíóúñ])", low)
               for w in words)


def parse(raw):
    """Split one ingredient line with rules. Returns (pred, confident)."""
    pred, unit_found = _parse_fields(raw)
    return pred, is_clean(raw, pred, unit_found)
