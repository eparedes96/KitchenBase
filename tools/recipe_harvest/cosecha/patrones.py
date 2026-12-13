"""Settle doubtful lines that match a pattern Enrique approved (batches 7-9, D-067).

The 212 doubts left after D-066 were grouped by pattern; Enrique approved answering the
recurring ones with rules ("aplica esas reglas para evitar que surjan esos fallos"). Only a
line that is already a doubt reaches settle(), and only an exact match of one pattern is
settled; everything else stays in doubts. The caller runs line_check() on the answer, so a
settled line passes the same checks as any other.

settle() returns (pred, pattern) or None. pred is {quantity, unit, name, note, optional}.
"""
import re

from .reglas import NUM, UNITS, _parse_fields, to_number
from .troceo import prepare

_ALIASES = sorted({a.rstrip(".") for al in UNITS.values() for a in al}, key=len, reverse=True)
UNIT_START = re.compile(r"^(?:" + "|".join(re.escape(a) for a in _ALIASES) + r")(?![a-záéíóúñ])", re.I)
WORD_ONE = re.compile(r"^\s*(?:una?|one|a)\s+", re.I)
RANGE = re.compile(r"\d\s*(?:-|–|‑|a|to|o|or)\s*\d", re.I)
ALTERNATIVE = re.compile(r"\s(?:o|or|u)\s", re.I)

# Words that describe how a food is prepared or what size it is: they go to the note, so
# the name stays the food ("papas blancas medianas peladas" -> "papas blancas" + note).
EN_PREP = re.compile(r"^((?:(?:finely|roughly|thinly|freshly|very)\s+)?(?:chopped|diced|skinned|grated|sliced|"
                     r"minced|crushed|peeled|trimmed|halved|dried|fresh)\s+)+", re.I)
TAIL_WORDS = {"con", "sin", "en", "para", "mediana", "medianas", "mediano", "medianos", "grande", "grandes",
              "pequeña", "pequeñas", "pequeño", "pequeños", "entero", "enteros", "entera", "enteras",
              "finamente", "hasta", "frito", "fritos", "frita", "fritas", "al"}
# Participles that name a product, not a way of cutting it: "leche condensada", "tomate
# triturado", "queso rallado", "carne molida" keep the word in the name.
KEEP_WORDS = re.compile(r"^(?:condensad|evaporad|triturad|rallad|molid|ahumad|curad|encurtid|desnatad|"
                        r"semidesnatad|azucarad|salad|tostad|cocid|concentrad)[oa]s?$", re.I)
PARTICIPLE = re.compile(r"^[a-záéíóúñ]+(?:ad|id)[oa]s?$", re.I)


def _tail_at(words):
    """Index of the first word that starts the preparation part of a name, or None."""
    for i, word in enumerate(words[1:], start=1):
        low = word.lower()
        if low in TAIL_WORDS:
            return i
        if PARTICIPLE.match(low) and not KEEP_WORDS.match(low):
            if re.match(r"^picad[oa]s?$", low) and words[i - 1].lower() == "carne":
                continue
            return i
    return None


def _note(*parts):
    text = "; ".join(p.strip(" ,;") for p in parts if p and p.strip(" ,;"))
    return text or None


def _split_name(text, note=None):
    """Return (name, note): the food first, preparation and size words in the note."""
    text = text.strip(" .").lower()
    text = re.sub(r"^(?:de|of)\s+", "", text)
    extra = []
    m = EN_PREP.match(text)
    if m:
        extra.append(m.group(0).strip())
        text = text[m.end():]
    name, _, tail = text.partition(",")
    words = name.split()
    cut = _tail_at(words)
    if cut:
        name = " ".join(words[:cut])
        extra.insert(0, " ".join(words[cut:]))
    if tail:
        extra.append(tail)
    return name.strip(), _note(note, *extra)


def _pred(quantity, unit, name, note=None):
    return {"quantity": None if quantity is None else float(quantity), "unit": unit,
            "name": name, "note": note, "optional": False}


def _lead(line):
    """(number, rest) when the line starts with an amount and no unit word, else None."""
    text = WORD_ONE.sub("1 ", line, count=1)
    m = re.match(r"^\s*" + NUM + r"\s*(.+)$", text)
    if not m or UNIT_START.match(m.group(2)):
        return None
    return to_number(m.group(1)), m.group(2).strip()


# --- the patterns, in the order they are tried -----------------------------------------

def _written_unit(line, pred, problems, source_id):
    """The rules read a written unit ("1-1 / 4 libras", "1 k de carne", "1 1/2 tsp yeast")
    and the model changed it, or the second model disagreed with a main answer that says the
    same as the rules. Ranges and alternatives ("o", "or") are never settled here."""
    lead = re.match(r"^\s*" + NUM, line)
    body = line[lead.end():] if lead else line
    if RANGE.search(body) or (lead and re.match(r"^\s*[-–‑]|^\s+(?:a|o|to|or)\s+\d", body))\
            or ALTERNATIVE.search(" " + line + " ") or "+" in line:
        return None
    text = re.sub(r"^(\s*" + NUM + r")\s+de\s+", r"\1 ", prepare(line)[0], count=1)  # "1 ¼ de taza"
    rp, unit_found = _parse_fields(text)
    if not unit_found or not re.search(r"[a-záéíóúñ]{2}", rp["name"]) or rp["quantity"] is None:
        return None
    # yanuq writes the kilo as "k": "500 k (1 lb) de fresas" is 500 g, a kilo is never 500
    if rp["unit"] == "kilogramo" and rp["quantity"] >= 50:
        rp["unit"] = "gramo"
    if set(problems) <= {"number changed", "unit not in line", "amount dropped"}:
        name, note = _split_name(rp["name"], rp["note"])
        return _pred(rp["quantity"], rp["unit"], name, note)
    if problems == ["models disagree"] and pred and "(" not in (pred.get("name") or ""):
        q = pred.get("quantity")
        if pred.get("unit") == rp["unit"] and q is not None and abs(float(q) - rp["quantity"]) < 0.01:
            return _pred(q, pred["unit"], pred.get("name"), pred.get("note"))
    return None


FRUIT = r"(lim[oó]n(?:es)?|limas?|naranjas?|mandarinas?|pomelos?|lemons?|limes?|oranges?|grapefruits?)"
PART = r"(ralladura|zumo|jugo|piel|c[aá]scara|zest|juice|rind|peel)"
ZEST_EN = re.compile(r"^(?:grated\s+)?" + PART + r"\s+of\s+" + NUM + r"\s+" + FRUIT + r"$", re.I)
ZEST_ES = re.compile(r"^" + NUM + r"?\s*" + PART + r"\s+de\s+(?:" + NUM + r"\s+)?" + FRUIT + r"$", re.I)
ZEST_AFTER = re.compile(r"^" + NUM + r"\s+" + FRUIT + r"\s+" + PART + r"$", re.I)


def _fruit_part(line, pred, problems, source_id):
    """"Zest of 1 Orange", "1/2 Zumo de lima", "Ralladura de ½ limón", "1 Lemon Zest": the
    zest or juice of a fruit is counted as the fruit, with the part in the note."""
    text = line.strip(" .")
    m = ZEST_EN.match(text)
    if m:
        grated = "grated " if text.lower().startswith("grated") else ""
        return _pred(to_number(m.group(2)), "unidad", m.group(3).lower(), grated + m.group(1).lower())
    m = ZEST_ES.match(text)
    if m:
        number = m.group(3) or m.group(1) or "1"
        return _pred(to_number(number), "unidad", m.group(4).lower(), m.group(2).lower())
    m = ZEST_AFTER.match(text)
    if m:
        return _pred(to_number(m.group(1)), "unidad", m.group(2).lower(), m.group(3).lower())
    return None


SPLASH = re.compile(r"^(splash|dash|pinch|drizzle)\s+(?:of\s+)?(.+)$", re.I)


def _splash(line, pred, problems, source_id):
    """"Splash Oil", "Dash Salt", "Pinch Nutmeg": a splash is a chorro, a dash or a pinch a pizca."""
    m = SPLASH.match(line.strip(" ."))
    if not m:
        return None
    unit = "chorro" if m.group(1).lower() in ("splash", "drizzle") else "pizca"
    name, note = _split_name(m.group(2))
    return _pred(1, unit, name, note)


HOUSEHOLD = re.compile(r"^(bunch(?:es)?|manojos?|manojitos?|gavillas?|taz[oó]n(?:es)?|pocillos?(?:\s+peque[ñn][oa]s?|"
                       r"\s+grandes?)?|medidas?)\s+(?:de\s+|of\s+)?(.+)$", re.I)


def _household(line, pred, problems, source_id):
    """"1 bunch Kale", "1 manojo de ajos tiernos", "5 tazones de agua", "2 medidas de agua":
    these measures have no fixed size, so no amount is stored; the measure goes to the note."""
    lead = re.match(r"^\s*" + NUM + r"\s*(.+)$", WORD_ONE.sub("1 ", line, count=1))
    if not lead:
        return None
    m = HOUSEHOLD.match(lead.group(2).strip())
    if not m:
        return None
    name, note = _split_name(m.group(2))
    return _pred(None, None, name, _note(f"{lead.group(1)} {m.group(1).lower()}", note))


HERBS = r"(tomillo|thyme|romero|rosemary|cilantro|coriander|perejil|parsley|eneldo|dill|estrag[oó]n|tarragon)"
COUNT_WORDS = [
    (re.compile(r"^(?:laurel|hojas? de laurel|bay\s+lea(?:f|ves))$", re.I), "hoja"),
    (re.compile(r"^(?:apio|celery|ramas? de apio)$", re.I), "rama"),
    (re.compile(r"^(?:ajos?|garlic)$", re.I), "diente"),
    (re.compile(r"^" + HERBS + r"(?:\s+fresc[oa]s?|\s+fresh)?$", re.I), "rama"),
]


def _count_word(line, pred, problems, source_id):
    """"1 Laurel", "2 Bay Leaves", "5 Apio", "3 finely chopped Garlic", "3 Thyme": laurel is
    counted in leaves, celery in stalks, garlic in cloves and fresh herbs in sprigs. Dried
    or ground forms and anything with brackets stay in doubts."""
    lead = _lead(line)
    if not lead or "(" in line or lead[0] > 20:
        return None
    name, note = _split_name(lead[1])
    for pattern, unit in COUNT_WORDS:
        if pattern.match(name):
            if unit == "rama" and lead[0] > 6:
                return None
            return _pred(lead[0], unit, name, note)
    return None


# Directo al Paladar shows grams as "uds." (a fault of the site, D-057): a bare number of
# 100 or more is grams; from 15 up only on foods that are never counted in pieces.
GRAM_SOURCES = {"directo-al-paladar"}
BULK = re.compile(r"\b(tomate (?:triturado|frito|rallado)|queso rallado|aceites?|leches?|natas?|harinas?|"
                  r"az[uú]car|mantequilla|caldos?|salsas?|vinos?|agua|miel|yogur(?:t)?|chocolate|"
                  r"almendras? molidas?|pan rallado)\b", re.I)


def _site_grams(line, pred, problems, source_id):
    if source_id not in GRAM_SOURCES:
        return None
    lead = _lead(line)
    if not lead or lead[0] < 15 or lead[0] != int(lead[0]):
        return None
    name, note = _split_name(lead[1])
    if lead[0] >= 100 or BULK.search(name):
        return _pred(lead[0], "gramo", name, _note(f"«{int(lead[0])}» sin unidad en la web", note))
    return None


RANGE_LEAD = re.compile(r"^\s*(\d+)\s+(?:o|a|or|to)\s+(\d+)\s+(.+)$", re.I)
RANGE_TAIL = re.compile(r"^(.+?),\s*de\s+(\d+)\s+a\s+(\d+)$", re.I)
RANGE_DASH = re.compile(r"^\s*(" + NUM[1:-1] + r")\s*[-–‑]\s*(\d+)\s+(.+)$")


def _range(line, pred, problems, source_id):
    """"2 o 3 dientes de ajo", "Dientes de ajo, de 1 a 3", "1 ½ - 2 libra de rabo": the lowest
    amount is stored and the whole range goes to the note."""
    m = RANGE_LEAD.match(line)
    if m:
        low, high, rest = m.group(1), m.group(2), m.group(3)
    else:
        m = RANGE_TAIL.match(line.strip())
        if m:
            low, high, rest = m.group(2), m.group(3), m.group(1)
        else:
            m = RANGE_DASH.match(line)
            if not m or "/" in m.group(1) or m.group(3).startswith("/"):
                return None
            low, high, rest = m.group(1), m.group(2), m.group(3)
    rp, unit_found = _parse_fields(f"{low} {rest}")
    if not unit_found or not rp["name"]:
        return None
    name, alt = rp["name"], None
    parts = re.split(r"\s+(?:o|or|u)\s+", name, maxsplit=1)
    if len(parts) == 2:
        name, alt = parts[0], "o " + parts[1]  # "rabo o cola de res": the alternative to the note
    name, note = _split_name(name, rp["note"])
    return _pred(rp["quantity"], rp["unit"], name, _note(f"{low} a {high}", alt, note))


WEIGHT_PAREN = re.compile(r"^\s*(\d+)\s*(rashers?|slices?)?\s*\((\d+(?:[.,]\d+)?)\s*(g|gr|kg)\)\s*(.+)$", re.I)
VOLUME_GRAMS = re.compile(r"^\s*(" + NUM[1:-1] + r")\s*(tazas?|cups?)\s*\((\d+)\s*(?:g|gr|grs|gramos)\)\s*(?:de\s+)?(.+)$", re.I)
PIECE_WEIGHT = re.compile(r"^\s*1\s+(.+?)\s+(?:de|alrededor de|de unas?|of about)\s+((?:\d+\s+(?:a|o)\s+)?\d+(?:[.,]\d+)?\s*"
                          r"(?:libras?|lbs?|kg|kilos?))\b(.*)$", re.I)


GLASS_VOLUME = re.compile(r"^\s*(\d+)\s+(copas?|copitas?|vasitos?|chupitos?|shots?)\s+(?:de\s+|of\s+)?(.+?)\s*"
                          r"\((\d+(?:[.,]\d+)?)\s*(cl|ml)\)\s*$", re.I)


def _weight(line, pred, problems, source_id):
    """"2 (460g) Chicken Legs": 2 pieces, the weight in the note. "3 rashers (100g) Bacon"
    and "½ taza (100 gr) de mantequilla": the grams count. "1 lengua de res de 3 a 4
    libras": one whole piece with its weight in the note."""
    m = GLASS_VOLUME.match(line)
    if m:  # "1 copa de vodka (2,5 cl)": the volume in brackets counts
        ml = float(m.group(4).replace(",", ".")) * (10 if m.group(5).lower() == "cl" else 1)
        name, note = _split_name(m.group(3))
        return _pred(ml * int(m.group(1)), "mililitro", name,
                     _note(f"{m.group(1)} {m.group(2).lower()}", note))
    m = WEIGHT_PAREN.match(line)
    if m:
        name, note = _split_name(m.group(5))
        weight = f"{m.group(3)} {m.group(4).lower().replace('gr', 'g')}"
        if m.group(2):
            grams = float(m.group(3).replace(",", ".")) * (1000 if m.group(4).lower() == "kg" else 1)
            return _pred(grams, "gramo", name, _note(f"{m.group(1)} {m.group(2).lower()}", note))
        return _pred(float(m.group(1)), "unidad", name, _note(f"{weight} en total", note))
    m = VOLUME_GRAMS.match(line)
    if m:
        name, note = _split_name(m.group(4))
        return _pred(float(m.group(3)), "gramo", name, _note(f"{m.group(1)} {m.group(2).lower()}", note))
    m = PIECE_WEIGHT.match(line)
    if m:
        name = m.group(1).lower()
        alt = ""
        parts = re.split(r"\s+o\s+", name, maxsplit=1)
        if len(parts) == 2:
            name, alt = parts[0], "o " + parts[1]
        name, note = _split_name(name)
        return _pred(1, "unidad", name, _note(alt, note, m.group(2), m.group(3)))
    return None


SLICE_WORDS = re.compile(r"^(rebanadas?|tajadas?|tiras?|cortadas?|lonchas?|rashers?|slices?|strips?)\s+(?:de\s+|of\s+)?(.+)$", re.I)
SLICED_MEAT = re.compile(r"^(?:bacon|beicon|bac[oó]n|panceta|tocino|jam[oó]n(?: serrano| cocido| york)?|ham|"
                         r"prosciutto|salami|mortadela|pastrami|chorizo en lonchas)(?:\s+en\s+lonchas)?$", re.I)
SLICEABLE = re.compile(r"\b(bacon|beicon|panceta|tocino|jam[oó]n|ham|queso|cheese|pan|bread|salami|mortadela|"
                       r"pavo|turkey|chorizo)\b", re.I)


def _slices(line, pred, problems, source_id):
    """"8 Bacon", "4 Bacon en lonchas", "12 rebanadas de queso", "3 cortadas de panceta",
    "2 tiras de tocino": cold cuts, cheese and bread counted in slices are lonchas."""
    lead = _lead(line)
    if not lead or "(" in line:
        return None
    m = SLICE_WORDS.match(lead[1])
    if m:
        name, note = _split_name(m.group(2))
        return _pred(lead[0], "loncha", name, note) if SLICEABLE.search(name) else None
    name, note = _split_name(lead[1])
    if SLICED_MEAT.match(name):
        return _pred(lead[0], "loncha", re.sub(r"\s+en\s+lonchas$", "", name), note)
    return None


COUNTABLE = re.compile(
    r"^(?:chiles?(?: \w+){0,3}|clavos?(?: de olor)?|cardamomos?|cardamom(?: pods?)?|cubitos? de caldo(?: \w+){0,3}|"
    r"pastillas? de caldo(?: \w+){0,3}|(?:chicken|beef|vegetable|fish) stock cubes?|yemas?(?: de huevo)?|"
    r"egg yolks?|yolks?|muslos?(?: de pollo)?|contramuslos?|(?:chicken|duck) (?:legs?|thighs?|breasts?)|"
    r"pechugas?(?: de pollo)?|papas?(?: \w+){0,2}|patatas?|potato(?:es)?|zanahorias?|carrots?|cebollas?|"
    r"onions?|piment[oó]n(?:es)? (?:rojo|verde|amarillo)s?|pimientos?(?: \w+)?|tomates?|tomato(?:es)?|"
    r"beef tomato(?:es)?|(?:king )?prawns?|langostinos?|gambas?|swedes?|nabos?|mangos?|pepinos?|cucumbers?|"
    r"pepinillos?|(?:dill )?pickles?|cabezas? de ajos?|huevos?|eggs?|limones|limas?|naranjas?)$", re.I)


def _countable(line, pred, problems, source_id):
    """"4 Clavo de olor", "2 Chile seco", "7 Egg Yolks", "½ pimentón rojo picado", "1 cubito
    de caldo": foods counted in pieces. The rules' bare number is kept as unidad when the
    model changed it or a check asked for a unit; up to 30 pieces."""
    lead = _lead(line)
    if not lead or "(" in line or lead[0] > 30:
        return None
    name, note = _split_name(lead[1])
    if not COUNTABLE.match(name):
        return None
    if re.search(r"\bpiment[oó]n", name, re.I) and source_id != "recetas-cocina":
        return None  # paprika in Spain; a pepper only in the Colombian rows (D-066)
    return _pred(lead[0], "unidad", name, note)


def _no_amount(line, pred, problems, source_id):
    """"Sal en escamas", "Finas hierbas", "Gotas de Tabasco": a line with no amount where
    both models agree there is none and only word the name differently."""
    if problems != ["models disagree"] or re.search(r"[\d½¼¾⅓⅔⅛]", line):
        return None
    if re.search(r"\b(?:una?|medio|media|half|one)\b", line, re.I):
        return None  # "Una cabeza de ajos", "Piel de medio limón": there is an amount
    if not pred or pred.get("quantity") is not None or pred.get("unit") or not pred.get("name"):
        return None
    if re.search(r"\b(?:y|and|&)\b", pred["name"]):
        return None
    return _pred(None, None, pred["name"], pred.get("note"))


PATTERNS = [
    ("written unit", _written_unit), ("zest or juice", _fruit_part), ("splash or pinch", _splash),
    ("household measure", _household), ("counted in leaves, stalks or cloves", _count_word),
    ("site grams", _site_grams), ("range", _range), ("weight in brackets", _weight),
    ("slices", _slices), ("pieces", _countable), ("no amount", _no_amount),
]


LINK_ONLY = {"de", "del", "of", "con", "with", "y", "and", "o", "or", "la", "el", "los", "las", "the", "a"}


def settle(line, pred, problems, source_id):
    """Answer a doubtful line with the first matching pattern: (pred, pattern) or None."""
    if not line or not problems:
        return None
    for name, rule in PATTERNS:
        answer = rule(line, pred, problems, source_id)
        words = re.findall(r"[a-záéíóúñü]{2,}", (answer or {}).get("name") or "", re.I)
        if answer and any(w.lower() not in LINK_ONLY for w in words):
            return answer, name
    return None
