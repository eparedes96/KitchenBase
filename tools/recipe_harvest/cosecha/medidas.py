"""Recipe metadata and metric conversion, without the model.

parse_servings("4 servings") -> 4      parse_minutes("2 horas") -> 120
to_base(250, "gramo") -> {"unit": "g", "amount": 250}
Count and vague units (unidad, diente, cucharada...) return None here: their weight
depends on the ingredient and comes from the app's catalog (unit_conversions), not
from this program.
"""
import re

METRIC = {"gramo": ("g", 1), "kilogramo": ("g", 1000), "mililitro": ("ml", 1), "litro": ("ml", 1000),
          "libra": ("g", 453.592), "onza": ("g", 28.3495)}

_NUMBER = re.compile(r"\d+(?:[.,]\d+)?")
_HOURS = re.compile(r"(\d+(?:[.,]\d+)?)\s*(?:h\b|hora|horas|hour|hours|hr|hrs)", re.I)
_MINUTES = re.compile(r"(\d+(?:[.,]\d+)?)\s*(?:m\b|min|mins|minuto|minutos|minute|minutes)", re.I)
_ISO = re.compile(r"^P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:\d+S)?$", re.I)


def _num(text):
    return float(text.replace(",", "."))


def parse_servings(raw):
    """First whole number in the text, or None when there is none or it is absurd."""
    if raw is None:
        return None
    match = _NUMBER.search(str(raw))
    if not match:
        return None
    value = int(_num(match.group()))
    return value if 0 < value <= 100 else None


def parse_minutes(raw):
    """Total minutes from "140", "30 minutos", "1 hora", "1 h 30 min" or ISO "PT1H30M"."""
    if raw is None:
        return None
    text = str(raw).strip()
    if not text:
        return None
    iso = _ISO.match(text)
    if iso and any(iso.groups()):
        total = int(iso.group(1) or 0) * 1440 + int(iso.group(2) or 0) * 60 + int(iso.group(3) or 0)
        return total or None
    if re.fullmatch(r"\d+", text):
        return int(text)
    hours = sum(_num(h) for h in _HOURS.findall(text))
    minutes = sum(_num(m) for m in _MINUTES.findall(text))
    total = round(hours * 60 + minutes)
    return total if total > 0 else None


def to_base(quantity, unit):
    """Grams or millilitres for metric units; None for anything else."""
    if quantity is None or unit not in METRIC:
        return None
    base_unit, factor = METRIC[unit]
    return {"unit": base_unit, "amount": round(quantity * factor, 2)}
