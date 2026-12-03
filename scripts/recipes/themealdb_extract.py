#!/usr/bin/env python3
"""Extract recipes from TheMealDB and write them in the common KitchenBase draft format.

Usage:
  python themealdb_extract.py fetch  OUT_DIR ID [ID ...]   # official API lookup, 0.3 s pause
  python themealdb_extract.py convert RAW_DIR OUT_DIR      # raw API JSON -> common format

Nothing is written to Supabase. Uses only the official API endpoints.
"""
import json, re, sys, time, unicodedata
from fractions import Fraction
from pathlib import Path

API = "https://www.themealdb.com/api/json/v1/1/lookup.php?i={}"
AUTHOR = "Administrador (TheMealDB)"

# unit -> (kind, factor to base). Base: g for mass, ml for volume (US customary).
UNITS = {
    "g": ("mass", 1), "kg": ("mass", 1000), "oz": ("mass", 28.3495), "lb": ("mass", 453.592),
    "pound": ("mass", 453.592), "pounds": ("mass", 453.592),
    "ml": ("volume", 1), "l": ("volume", 1000), "cup": ("volume", 236.588), "cups": ("volume", 236.588),
    "tbs": ("volume", 14.7868), "tbsp": ("volume", 14.7868), "tablespoon": ("volume", 14.7868),
    "tablespoons": ("volume", 14.7868),
    "tsp": ("volume", 4.92892), "teaspoon": ("volume", 4.92892), "teaspoons": ("volume", 4.92892),
}
IMPRECISE = {"pinch", "sprinkling", "handful", "dash", "to serve", "to taste"}
MODIFIERS = {"sliced", "chopped", "shredded", "large", "small", "medium", "peeled"}
COUNT_WORDS = {"clove", "cloves", "leaves", "leaf", "sprigs", "sprig", "fillets", "tin", "pot", "slice", "slices"}


def parse_number(s):
    s = s.replace("½", " 1/2").replace("¼", " 1/4").replace("¾", " 3/4").strip()
    total, ok = Fraction(0), False
    for tok in s.split():
        try:
            total += Fraction(tok); ok = True
        except (ValueError, ZeroDivisionError):
            break
    return (float(total) if ok else None), s


def parse_measure(measure):
    m = (measure or "").strip()
    low = m.lower()
    if not m:
        return {"qty": None, "unit": None, "kind": "none", "base_qty": None, "base_unit": None, "note": None}
    if low in IMPRECISE:
        return {"qty": None, "unit": m, "kind": "imprecise", "base_qty": None, "base_unit": None, "note": None}
    mt = re.match(r"^(\d+(?:\.\d+)?(?:/\d+)?(?: \d+/\d+)?|[½¼¾])\s*([A-Za-z]*)\b\.?\s*(.*)$", m)
    if not mt:
        return {"qty": None, "unit": None, "kind": "unparsed", "base_qty": None, "base_unit": None, "note": m}
    qty, _ = parse_number(mt.group(1))
    unit, rest = mt.group(2).lower(), mt.group(3).strip() or None
    if qty is None:
        return {"qty": None, "unit": None, "kind": "unparsed", "base_qty": None, "base_unit": None, "note": m}
    if unit in UNITS:
        kind, f = UNITS[unit]
        return {"qty": qty, "unit": unit, "kind": kind, "base_qty": round(qty * f, 1),
                "base_unit": "g" if kind == "mass" else "ml", "note": rest}
    if unit in COUNT_WORDS:
        return {"qty": qty, "unit": unit, "kind": "count", "base_qty": None, "base_unit": None, "note": rest}
    if unit == "" or unit in MODIFIERS:
        if unit:
            rest = (unit + " " + (rest or "")).strip()
        return {"qty": qty, "unit": None, "kind": "count", "base_qty": None, "base_unit": None, "note": rest}
    return {"qty": qty, "unit": unit, "kind": "unparsed", "base_qty": None, "base_unit": None, "note": m}


def convert(meal):
    ings = []
    for k in range(1, 21):
        name = (meal.get(f"strIngredient{k}") or "").strip()
        if not name:
            continue
        meas = (meal.get(f"strMeasure{k}") or "").strip()
        ings.append({"raw": f"{meas} {name}".strip(), "ingredient_en": name.lower(), **parse_measure(meas)})
    steps = [s.strip() for s in re.split(r"\r?\n", meal.get("strInstructions") or "") if s.strip()]
    mid = meal["idMeal"]
    return {
        "source": {"name": "TheMealDB", "id": mid, "api_url": API.format(mid),
                   "page_url": f"https://www.themealdb.com/meal/{mid}",
                   "original_source_url": meal.get("strSource") or None,
                   "license": "TheMealDB terms: free key is for development; publishing in an app store needs paid subscription and citing TheMealDB; no CC confirmed",
                   "creative_commons_confirmed": meal.get("strCreativeCommonsConfirmed") or None},
        "author_credit": AUTHOR,
        "title": meal["strMeal"], "language": "en",
        "cuisine": meal.get("strArea"), "category": meal.get("strCategory"),
        "tags": [t for t in (meal.get("strTags") or "").split(",") if t],
        "servings": None, "time_minutes": None,
        "ingredients": ings, "steps": steps,
    }


def main():
    cmd = sys.argv[1]
    if cmd == "fetch":
        import urllib.request
        out = Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
        for i in sys.argv[3:]:
            data = json.load(urllib.request.urlopen(API.format(i)))
            (out / f"{i}.json").write_text(json.dumps(data["meals"][0], ensure_ascii=False, indent=1), encoding="utf-8")
            time.sleep(0.3)
    elif cmd == "convert":
        raw, out = Path(sys.argv[2]), Path(sys.argv[3]); out.mkdir(parents=True, exist_ok=True)
        for f in sorted(raw.glob("*.json")):
            r = convert(json.loads(f.read_text(encoding="utf-8")))
            slug = unicodedata.normalize("NFKD", r["title"]).encode("ascii", "ignore").decode()
            slug = re.sub(r"[^a-z0-9]+", "-", slug.lower()).strip("-")
            (out / f"{r['source']['id']}_{slug}.json").write_text(json.dumps(r, ensure_ascii=False, indent=2), encoding="utf-8")
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
