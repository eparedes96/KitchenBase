"""Prompt variants for the main model, to compare against the doubts exam.

Every variant is a function (raw) -> prompt text. "base" is the prompt in production
(cosecha/pinche.py). The extra examples here are invented lines of the same kinds as the
doubts of batches 7-9; none of them is a line of examen_dudas.jsonl, so the exam stays fair.
"""
from cosecha.pinche import PROMPT, UNITS
from cosecha.troceo import _numbers

EXTRA_EXAMPLES = """\
6 Chile ancho -> {"quantity": 6, "unit": "unidad", "name": "chile ancho", "note": "", "optional": false}
3 Clavos de olor -> {"quantity": 3, "unit": "unidad", "name": "clavo de olor", "note": "", "optional": false}
2 Yemas de huevo -> {"quantity": 2, "unit": "unidad", "name": "yema de huevo", "note": "", "optional": false}
5 Pork Chops -> {"quantity": 5, "unit": "unidad", "name": "pork chop", "note": "", "optional": false}
1 k (2 lb 4 oz) de arroz -> {"quantity": 1, "unit": "kilogramo", "name": "arroz", "note": "2 lb 4 oz", "optional": false}
Splash Soy Sauce -> {"quantity": 1, "unit": "chorro", "name": "soy sauce", "note": "", "optional": false}
Pinch Cinnamon -> {"quantity": 1, "unit": "pizca", "name": "cinnamon", "note": "", "optional": false}
Pimienta negra en grano -> {"quantity": 1, "unit": "", "name": "pimienta negra", "note": "en grano", "optional": false}
4 Cebollas medianas peladas -> {"quantity": 4, "unit": "unidad", "name": "cebolla", "note": "medianas, peladas", "optional": false}
2 Dientes de ajo picados -> {"quantity": 2, "unit": "diente", "name": "ajo", "note": "picados", "optional": false}
"""

NUMBER_RULE = ("- The quantity must be one of the numbers written in the line. Copy it exactly: "
               "never change it, round it or replace it with 1.\n")


def base(raw):
    return PROMPT.format(units=", ".join(UNITS), raw=raw)


def _insert_examples(raw, examples):
    text = base(raw)
    return text.replace("Line: <<<", examples + "Line: <<<", 1)


def fewshot(raw):
    return _insert_examples(raw, EXTRA_EXAMPLES)


def hint(raw):
    """Few-shot plus the numbers that the line really contains, found by code."""
    text = _insert_examples(raw, EXTRA_EXAMPLES).replace("Examples:", NUMBER_RULE + "Examples:", 1)
    numbers = ", ".join(f"{n:g}" for n in _numbers(raw)) or "none"
    return text.replace("Line: <<<", f"Numbers written in the line: {numbers}\nLine: <<<", 1)


VARIANTS = {"base": base, "fewshot": fewshot, "hint": hint}
