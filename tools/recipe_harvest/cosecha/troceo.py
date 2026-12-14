"""Split one ingredient line: rules first, then the local model with a second opinion.

parse_line() returns a dict with the chosen answer and where it came from:
  "reglas"  rules were confident (a written, recognised unit);
  "modelo"  the main model answered validly and the second model agreed;
  "dudas"   invalid answer, model error, or the two models disagree -> doubts tray.
"""
import re
import unicodedata
from difflib import SequenceMatcher

from .guard import load_settings
from .pinche import ask, normalize, safety_net, validate
from .reglas import NUM, UNITS, parse, to_number, unit_written


def _norm(text):
    if text is None:
        return ""
    text = unicodedata.normalize("NFKD", str(text).lower())
    return " ".join("".join(c for c in text if not unicodedata.combining(c)).split())


def agree(a, b):
    """True when two answers match on quantity (1 %), unit and roughly on name. a is the main
    model's answer (the one kept): it may carry one or two describing words more than b."""
    qa, qb = a.get("quantity"), b.get("quantity")
    if (qa is None) != (qb is None):
        return False
    if qa is not None and abs(float(qa) - float(qb)) > 0.01 * max(1.0, abs(float(qb))):
        return False
    if a.get("unit") != b.get("unit"):
        return False
    na, nb = _norm(a.get("name")), _norm(b.get("name"))
    return (na.rstrip("s") == nb.rstrip("s") or SequenceMatcher(None, na, nb).ratio() >= 0.8
            or _singular_words(na) == _singular_words(nb) or _adjective_only(na, nb))


def _singular_words(name):
    """"bay leaves" and "bay leaf", "tomatoes" and "tomato" are the same name."""
    out = []
    for word in name.split():
        if word.endswith("ves") and len(word) > 4:
            word = word[:-3] + "f"
        elif word.endswith("ies") and len(word) > 4:
            word = word[:-3] + "y"
        elif word.endswith(("oes", "ches", "shes", "xes")) and len(word) > 4:
            word = word[:-2]
        else:
            word = word.rstrip("s")
        out.append(word)
    return " ".join(out)


# Words that join or attach another food: a name differing by one of them is another food.
LINK_WORDS = {"y", "o", "u", "e", "and", "or", "con", "with", "de", "del", "of", "en", "in", "al", "a"}


def _adjective_only(na, nb):
    """True when the kept name na is nb plus one or two describing words ("cebolla larga" /
    "cebolla", "papa blanca mediana" / "papa"): the second model often moves such words to
    the note (batches 7-9, D-066). Never the other way round, so the kept name loses no
    detail. Words that link another food ("aceite de oliva", "sal y pimienta") never count
    as describing words."""
    long_ = [w.rstrip("s") for w in re.findall(r"[a-z0-9]+", na)]
    short = [w.rstrip("s") for w in re.findall(r"[a-z0-9]+", nb)]
    if not short or "," in na + nb:
        return False
    extra = list(long_)
    for word in short:
        if word not in extra:
            return False
        extra.remove(word)
    return 0 < len(extra) <= 2 and not any(w in LINK_WORDS for w in extra)


def _rules_back_main(pred, rules_pred, other_problems):
    """True when the second model's answer was invalid ("1 mazorca" -> mililitro, "To serve"
    with an empty name) but the rules read the same amount and unit as the main model.
    The rules then settle the tie (batches 7-9, D-066). A bare number read as more than 12
    pieces is never settled this way: it may be grams the source forgot to write."""
    if any(p.startswith("error") for p in other_problems):
        return False
    if pred.get("unit") != rules_pred.get("unit"):
        return False
    qa, qb = pred.get("quantity"), rules_pred.get("quantity")
    if (qa is None) != (qb is None):
        return False
    if qa is not None and abs(float(qa) - float(qb)) > 0.01 * max(1.0, abs(float(qb))):
        return False
    return not (pred.get("unit") == "unidad" and qa is not None and float(qa) > 12)


STARTS_WITH_AMOUNT = re.compile(r"^\s*(\d|[½¼¾⅓⅔⅛])")


def fix_with_code(raw, pred):
    """Put right, with code, two mistakes the model repeats (batches 7-9), instead of
    sending the line to the doubts tray:
    - the line shows exactly ONE number and the model answered another ("4 Clavo de olor"
      -> 1): the written number wins. Lines with several numbers ("1 taza (200 g)") and
      cl lines are never touched;
    - a bare "k" after the first number ("1 k (2 lb 4 oz)") is kilos, never pounds."""
    if not isinstance(pred, dict):
        return pred
    q = pred.get("quantity")
    if isinstance(q, (int, float)) and q > 0 and STARTS_WITH_AMOUNT.match(raw):
        written = _numbers(raw)
        if len(written) == 1 and written[0] > 0 and not re.search(r"\bcl\b", raw, re.I):
            if abs(q - written[0]) > 0.01 * max(1.0, written[0]):
                pred["quantity"] = written[0]
    # "500 k (1 lb)" is a source error (grams, not 500 kg): it stays a doubt
    if (pred.get("unit") in ("libra", "onza") and BARE_KILO.match(raw)
            and isinstance(q, (int, float)) and q <= 10):
        pred["unit"] = "kilogramo"
    return pred


BARE_KILO = re.compile(r"^\s*\d+(?:[.,]\d+)?\s*k\b(?!g)", re.I)


def _model_answer(raw, model, settings):
    try:
        pred = fix_with_code(raw, safety_net(raw, normalize(ask(raw, model=model, settings=settings))))
        problems = validate(pred)
    except Exception as exc:  # a failed call counts as an invalid answer
        return None, [f"error: {exc}"]
    # "1 Lemon Zest" answered as "no amount": never drop a written leading number silently.
    if not problems and STARTS_WITH_AMOUNT.match(raw) and pred.get("quantity") is None:
        problems = ["amount dropped"]
    if not problems and not unit_written(raw, pred.get("unit")):
        problems = ["unit not in line"]
    if not problems and number_changed(raw, pred.get("quantity")):
        problems = ["number changed"]
    return pred, problems


def _numbers(text):
    """Every amount written in the line, as floats ("1 ½" -> 1.5, "1/4" -> 0.25)."""
    found = []
    for m in re.finditer(NUM, text):
        number = to_number(m.group(0))
        found.append(number)
        # "1 litro y medio", "2 cups and a half": the half is written after the unit
        if HALF_AFTER.match(text[m.end():]):
            found.append(number + 0.5)
    return found


HALF_AFTER = re.compile(r"^\s*[a-záéíóúñ.]*\s+(?:y|and)\s+(?:medio|media|a half)\b", re.I)


def number_changed(raw, quantity):
    """True when the line starts with a number and the model answered a number that the line
    does not show at all ("2 Lima" -> 1). Kept: another written amount ("1 taza (200 g)"),
    and cl turned into ml (x10), which the prompt allows."""
    if quantity is None or not STARTS_WITH_AMOUNT.match(raw):
        return False
    written = _numbers(raw)
    if not written:
        return False
    q = float(quantity)
    allowed = written + ([n * 10 for n in written] if re.search(r"\bcl\b", raw, re.I) else [])
    return not any(abs(q - n) <= 0.01 * max(1.0, n) for n in allowed)


HALF_WORD = re.compile(r"^\s*(?:medio|media|half(?:\s+an?)?)\s+", re.I)


# RecetasDeLaAbuela sometimes glues the amount of one ingredient onto the next one and
# leaves the real amount at the end: "1.5 l Cúrcuma molida 1 cucharadita". Only Spanish
# unit words are looked for at the end, so English lines ("2 Bay Leaves") are not touched.
WORD_NUMBERS = {"un": 1, "una": 1, "uno": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5,
                "seis": 6, "siete": 7, "ocho": 8, "nueve": 9, "diez": 10, "medio": 0.5, "media": 0.5}
LATE_UNITS = ["gramos", "gramo", "gr", "g", "kilos", "kilo", "kg", "mililitros", "ml", "litros", "litro",
              "l", "cucharadas soperas", "cucharada sopera", "cucharadas", "cucharada", "cucharaditas",
              "cucharadita", "cdas", "cda", "cdtas", "cdta", "tazas", "taza", "pizcas", "pizca",
              "dientes", "diente", "hojas", "hoja", "ramitas", "ramita", "ramas", "rama", "chorritos",
              "chorrito", "chorro", "puñados", "puñado", "trozos", "trozo", "rodajas", "rodaja",
              "vasos", "vaso", "unidades", "unidad", "filetes", "filete", "latas", "lata",
              "lonchas", "loncha"]
BARE_UNITS = [u for u in LATE_UNITS if len(u) > 2]  # a bare "g" or "l" at the end is too risky
_UNIT_ALT = "|".join(re.escape(u) for u in LATE_UNITS)
_AMOUNT = r"(\d+\s+\d+/\d+|\d+/\d+|\d+(?:[.,]\d+)?|[½¼¾⅓⅔]|" + "|".join(WORD_NUMBERS) + ")"
LATE_AMOUNT = re.compile(r"(?<=\s)" + _AMOUNT + r"\s*(" + _UNIT_ALT + r")(?![a-záéíóúñ])", re.I)
_ALL_ALIASES = sorted({a for al in UNITS.values() for a in al}, key=len, reverse=True)
LEAD = re.compile(r"^\s*" + NUM + r"\s*(?:(?:" + "|".join(re.escape(a) for a in _ALL_ALIASES)
                  + r")(?![a-záéíóúñ]))?\s*", re.I)
BARE_END = re.compile(r"^(.+?)\s+(" + "|".join(re.escape(u) for u in BARE_UNITS) + r")$", re.I)


def shift_amount(raw):
    """Return (line, problem). line puts a trailing amount first ("1 cucharadita Cúrcuma
    molida"); problem is set when a line has two amounts and we cannot tell which is right
    ("100 g Dorada de ración de 600 g": the second one is a size, not the amount)."""
    lead = LEAD.match(raw) if STARTS_WITH_AMOUNT.match(raw) else None
    body = raw[lead.end():] if lead else raw
    late = None
    for m in LATE_AMOUNT.finditer(body):
        late = m
    if late is None or not body[:late.start()].strip():
        bare = BARE_END.match(body.strip())
        lead_text = lead.group(0).strip() if lead else ""
        if (lead and bare and lead_text and re.fullmatch(NUM, lead_text)
                and not re.search(r"\b(?:en|o|u|y|de)$", bare.group(1), re.I)):
            return f"{lead_text} {bare.group(2)} {bare.group(1)}", None  # "2 Romero fresco rama"
        return raw, None
    before = body[:late.start()].rstrip()
    if before.count("(") > before.count(")"):
        return raw, None  # a second measure in brackets: "2 cucharadas (unos 30 g)"
    if re.search(r"(?:\b(?:de|x|en|o|u|y)|\d)$", before, re.I):
        # a size or a range, not the amount: "Dorada de ración de 600 g", "1/2 o 1 cucharadita"
        return raw, ("two amounts in line" if lead else None)
    number = late.group(1).lower()
    number = str(WORD_NUMBERS.get(number, late.group(1)))
    rest = body[late.end():].strip()
    line = f"{number} {late.group(2)} {before}"
    if rest:
        line += f" {rest}" if rest.startswith("(") else f", {rest}"
    return line, None


def prepare(raw):
    """Write leading half-words as a number ("Media cebolla" -> "0,5 cebolla") and move a
    trailing amount to the front, so neither the rules nor the model can lose the amount.
    The original text is kept by the caller. Returns (line, problem)."""
    return shift_amount(HALF_WORD.sub("0,5 ", raw, count=1))



def parse_line(raw, settings=None, second_opinion=True):
    settings = settings or load_settings()
    original = raw
    raw, shift_problem = prepare(raw)
    result = _parse(raw, shift_problem, settings, second_opinion)
    result["moved"] = shift_problem is None and raw != HALF_WORD.sub("0,5 ", original, count=1)
    return result


def _parse(raw, shift_problem, settings, second_opinion):
    rules_pred, confident = parse(raw)
    if shift_problem:
        return {"pred": rules_pred, "source": "dudas", "problems": [shift_problem]}
    if confident:
        return {"pred": rules_pred, "source": "reglas", "problems": []}
    pred, problems = _model_answer(raw, settings["model"], settings)
    if problems:
        return {"pred": rules_pred, "source": "dudas", "problems": problems}
    if second_opinion and settings.get("second_model"):
        other, other_problems = _model_answer(raw, settings["second_model"], settings)
        if other_problems and _rules_back_main(pred, rules_pred, other_problems):
            return {"pred": pred, "source": "modelo", "problems": [], "second": other}
        if other_problems or not agree(pred, other):
            return {"pred": pred, "source": "dudas", "problems": ["models disagree"],
                    "second": other}
    return {"pred": pred, "source": "modelo", "problems": []}
