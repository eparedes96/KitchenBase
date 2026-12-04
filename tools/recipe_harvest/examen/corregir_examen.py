"""Score ingredient-line predictions against the golden exam.

Usage: python corregir_examen.py predicciones.jsonl [examen_ingredientes.jsonl]
Each prediction line: {"id": 1, "quantity": 600, "unit": "gramo", "name": "contramuslos de pollo"}
A line is correct when quantity, unit and name all match.
"""
import json
import sys
import unicodedata
from collections import defaultdict
from difflib import SequenceMatcher


def norm(text):
    if text is None:
        return None
    text = unicodedata.normalize("NFKD", str(text).lower())
    text = "".join(c for c in text if not unicodedata.combining(c))
    return " ".join(text.replace(",", " ").split())


def same_quantity(a, b):
    if a is None or b is None:
        return a is None and b is None
    try:
        return abs(float(a) - float(b)) <= 0.01 * max(1.0, abs(float(b)))
    except (TypeError, ValueError):
        return False


def same_name(pred, exp):
    p, e = norm(pred), norm(exp)
    if not p or not e:
        return p == e
    if p == e or p.rstrip("s") == e.rstrip("s"):
        return True
    return SequenceMatcher(None, p, e).ratio() >= 0.85


def main():
    pred_path = sys.argv[1]
    exam_path = sys.argv[2] if len(sys.argv) > 2 else "examen_ingredientes.jsonl"
    exam = {r["id"]: r for r in map(json.loads, open(exam_path, encoding="utf-8"))}
    preds = {r["id"]: r for r in map(json.loads, open(pred_path, encoding="utf-8"))}
    totals = defaultdict(int)
    by_cat = defaultdict(lambda: [0, 0])
    failures = []
    for i, row in exam.items():
        exp, p = row["expected"], preds.get(i, {})
        q = same_quantity(p.get("quantity"), exp["quantity"])
        u = norm(p.get("unit")) == norm(exp["unit"])
        n = same_name(p.get("name"), exp["name"])
        totals["quantity"] += q
        totals["unit"] += u
        totals["name"] += n
        ok = q and u and n
        totals["line"] += ok
        by_cat[row["category"]][0] += ok
        by_cat[row["category"]][1] += 1
        if not ok:
            failures.append((i, row["raw"], exp, p))
    total = len(exam)
    print(f"Lines: {total}")
    for k in ("line", "quantity", "unit", "name"):
        print(f"  {k:9s} {totals[k]:4d}/{total}  {100 * totals[k] / total:5.1f}%")
    print("By category:")
    for cat, (ok, n) in sorted(by_cat.items(), key=lambda x: x[1][0] / x[1][1]):
        print(f"  {cat:20s} {ok:3d}/{n}")
    if "-v" in sys.argv:
        for i, raw, exp, p in failures:
            print(f"#{i} {raw!r}\n   expected q={exp['quantity']} u={exp['unit']} n={exp['name']}\n"
                  f"   got      q={p.get('quantity')} u={p.get('unit')} n={p.get('name')}")


if __name__ == "__main__":
    main()
