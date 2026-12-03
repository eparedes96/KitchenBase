#!/usr/bin/env python3
"""Extract 5 varied recipes from datahiveai/recipes-with-nutrition into the common format.

Streams only the first ~40 MB of the CSV (no full download). Standard library only.
Usage: python extract_datahiveai.py OUTPUT_DIR
Nothing is uploaded to any database.
"""
import csv, io, json, re, sys, urllib.request, pathlib, collections

URL = "https://huggingface.co/datasets/datahiveai/recipes-with-nutrition/resolve/main/recipes-with-nutrition.csv"
MAX_BYTES = 40 * 1024 * 1024
AUTHOR = "Administrador (datahiveai)"

def fetch_head(url, n):
    req = urllib.request.Request(url, headers={"Range": f"bytes=0-{n-1}", "User-Agent": "kitchenbase-extractor/1.0"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read(n)

def parse_json_field(v):
    if v is None or v == "":
        return None
    for f in (json.loads,):
        try:
            return f(v)
        except Exception:
            pass
    try:
        import ast
        return ast.literal_eval(v)
    except Exception:
        return None

def to_common(row):
    ings = parse_json_field(row.get("ingredients")) or []
    lines = parse_json_field(row.get("ingredient_lines")) or []
    out = []
    for i in ings:
        out.append({
            "raw": None,
            "name": i.get("food"),
            "quantity": i.get("quantity"),
            "unit": i.get("measure"),
            "grams": i.get("weight"),
            "note": None,
        })
    for k, line in enumerate(lines):
        if k < len(out):
            out[k]["raw"] = line
    try:
        servings = float(row.get("servings") or 0) or None
    except ValueError:
        servings = None
    return {
        "title": row.get("recipe_name"),
        "language": "en",
        "servings": servings,
        "time_min": None,
        "cuisine": row.get("cuisine_type"),
        "meal_type": row.get("meal_type"),
        "dish_type": row.get("dish_type"),
        "ingredients": out,
        "steps": [],
        "steps_note": "Dataset provides no preparation steps; only the original URL.",
        "source": {
            "name": "datahiveai/recipes-with-nutrition",
            "original_site": row.get("source"),
            "url": row.get("url"),
            "license": "CC BY-NC 4.0 (declared on dataset card)",
            "risk_note": "Likely derived from Edamam data (Edamam terms forbid copying/archiving). Validated by Enrique.",
        },
        "author": AUTHOR,
        "nutrition": {"calories": row.get("calories"), "total_weight_g": row.get("total_weight_g")},
    }

def main(outdir):
    out = pathlib.Path(outdir); out.mkdir(parents=True, exist_ok=True)
    data = fetch_head(URL, MAX_BYTES).decode("utf-8", errors="ignore")
    data = data[: data.rfind("\n")]  # drop truncated last row
    rows = list(csv.DictReader(io.StringIO(data)))
    print(f"rows read: {len(rows)}")
    # pick 5 varied: different cuisine_type, prefer complete ingredients and 4-12 lines
    seen, picked = set(), []
    def ok(r):
        ings = parse_json_field(r.get("ingredients")) or []
        return 4 <= len(ings) <= 12 and all(i.get("weight") for i in ings) and r.get("url")
    for r in rows:
        c = (parse_json_field(r.get("cuisine_type")) or [r.get("cuisine_type")])
        key = str(c[0] if isinstance(c, list) and c else c)
        if key in seen or not ok(r):
            continue
        seen.add(key); picked.append(r)
        if len(picked) == 5:
            break
    stats = collections.Counter()
    for n, r in enumerate(picked, 1):
        rec = to_common(r)
        slug = re.sub(r"[^a-z0-9]+", "-", (rec["title"] or "x").lower()).strip("-")[:50]
        (out / f"{n}_{slug}.json").write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding="utf-8")
        for i in rec["ingredients"]:
            stats["lines"] += 1
            stats["with_grams"] += bool(i["grams"])
            stats["with_quantity"] += bool(i["quantity"])
            stats["with_unit"] += bool(i["unit"])
    (out / "stats.json").write_text(json.dumps({"rows_scanned": len(rows), **stats}, indent=2))
    print(dict(stats), [p["recipe_name"] for p in picked])

if __name__ == "__main__":
    main(sys.argv[1])
