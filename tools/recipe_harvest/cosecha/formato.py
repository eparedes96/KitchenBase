"""Turn one downloaded recipe into the final format (docs/recetas/formato_final_recetas.md).

Input: a "raw recipe" dict made by a source adapter:
    {"item_id", "title", "url", "author", "language", "servings_raw", "time_raw",
     "difficulty_raw", "ingredients": [str], "steps": [str], "cuisine", "tags"}
Output: (final_dict, doubt_lines). Nothing is invented: what is missing gets a flag.
"""
import datetime

from .medidas import parse_minutes, parse_servings
from .troceo import parse_line

FORMAT_VERSION = "1.0"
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
    for order, line in enumerate(merge_notes(raw.get("ingredients") or []), start=1):
        result = line_parser(line, settings=settings)
        pred = result["pred"] or {}
        counts[result["source"]] += 1
        status = "doubt" if result["source"] == "dudas" else "ok"
        if status == "doubt":
            doubts.append({"sort_order": order, "raw_text": line, "problems": result["problems"],
                           "pred": pred, "second": result.get("second")})
        ingredients.append({
            "sort_order": order, "raw_text": line,
            "quantity": None if pred.get("quantity") is None else float(pred["quantity"]),
            "unit": pred.get("unit"), "name": pred.get("name"),
            "section": None, "optional": bool(pred.get("optional", False)), "is_key": False,
            "resolution": {"status": status, "ingredient_id": None, "unit_note": None,
                           "notes": pred.get("note"), "parsed_by": result["source"]},
        })
    if not ingredients:
        flags.append("no_ingredients")
    steps = [{"step_number": i, "instruction": s, "rewritten": False}
             for i, s in enumerate(raw.get("steps") or [], start=1) if s and s.strip()]
    if not steps:
        flags.append("no_steps")
    if doubts:
        flags.append("has_doubts")

    final = {
        "format_version": FORMAT_VERSION,
        "source": {
            "name": source["name"], "url": raw.get("url"), "license": source.get("license"),
            "original_author": raw.get("author"), "origin": "system",
            "retrieved_at": datetime.date.today().isoformat(), "url_verified": bool(raw.get("url")),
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
