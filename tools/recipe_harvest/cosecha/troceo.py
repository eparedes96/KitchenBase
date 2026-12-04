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
from .reglas import parse, unit_written


def _norm(text):
    if text is None:
        return ""
    text = unicodedata.normalize("NFKD", str(text).lower())
    return " ".join("".join(c for c in text if not unicodedata.combining(c)).split())


def agree(a, b):
    """True when two answers match on quantity (1 %), unit and roughly on name."""
    qa, qb = a.get("quantity"), b.get("quantity")
    if (qa is None) != (qb is None):
        return False
    if qa is not None and abs(float(qa) - float(qb)) > 0.01 * max(1.0, abs(float(qb))):
        return False
    if a.get("unit") != b.get("unit"):
        return False
    na, nb = _norm(a.get("name")), _norm(b.get("name"))
    return na.rstrip("s") == nb.rstrip("s") or SequenceMatcher(None, na, nb).ratio() >= 0.8


STARTS_WITH_AMOUNT = re.compile(r"^\s*(\d|[½¼¾⅓⅔⅛])")


def _model_answer(raw, model, settings):
    try:
        pred = safety_net(raw, normalize(ask(raw, model=model, settings=settings)))
        problems = validate(pred)
    except Exception as exc:  # a failed call counts as an invalid answer
        return None, [f"error: {exc}"]
    # "1 Lemon Zest" answered as "no amount": never drop a written leading number silently.
    if not problems and STARTS_WITH_AMOUNT.match(raw) and pred.get("quantity") is None:
        problems = ["amount dropped"]
    if not problems and not unit_written(raw, pred.get("unit")):
        problems = ["unit not in line"]
    return pred, problems


HALF_WORD = re.compile(r"^\s*(?:medio|media|half(?:\s+an?)?)\s+", re.I)


def prepare(raw):
    """Write leading half-words as a number ("Media cebolla" -> "0,5 cebolla"), so neither
    the rules nor the model can lose the amount. The original text is kept by the caller."""
    return HALF_WORD.sub("0,5 ", raw, count=1)


def parse_line(raw, settings=None, second_opinion=True):
    settings = settings or load_settings()
    raw = prepare(raw)
    rules_pred, confident = parse(raw)
    if confident:
        return {"pred": rules_pred, "source": "reglas", "problems": []}
    pred, problems = _model_answer(raw, settings["model"], settings)
    if problems:
        return {"pred": rules_pred, "source": "dudas", "problems": problems}
    if second_opinion and settings.get("second_model"):
        other, other_problems = _model_answer(raw, settings["second_model"], settings)
        if other_problems or not agree(pred, other):
            return {"pred": pred, "source": "dudas", "problems": ["models disagree"],
                    "second": other}
    return {"pred": pred, "source": "modelo", "problems": []}
