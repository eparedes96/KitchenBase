"""Recipe exam: 10 whole recipes, scored as a recipe, not line by line.

Usage (from the KitchenBase_cosecha folder):
    python -m examen.prueba_recetas            # hybrid with second opinion (as in a real batch)
    python -m examen.prueba_recetas --simple   # without the second opinion
    python -m examen.prueba_recetas --umbral 2 # pass mark: max serious errors allowed per recipe

A serious error is a line whose amount is wrong: wrong quantity, wrong unit, an amount
invented for a line without one, or a wrong gram/ml figure. A wrong name or note is a
minor error (it is caught when the ingredient is matched to the catalog). Lines sent to
"dudas" are not errors: a person reviews them; they are counted apart.
Writes examen/informe_recetas.md and examen/pred_recetas.jsonl.
"""
import argparse
import json
import time

from cosecha.guard import enter_root, load_settings, safe_open
from cosecha.medidas import parse_minutes, parse_servings, to_base
from cosecha.troceo import parse_line
from examen.corregir_examen import same_name, same_quantity


def score_line(pred, exp):
    """Return (serious, minor) lists of problems for one line."""
    serious, minor = [], []
    if not same_quantity(pred.get("quantity"), exp.get("quantity")):
        serious.append("quantity")
    if (pred.get("unit") or None) != (exp.get("unit") or None):
        serious.append("unit")
    base = to_base(pred.get("quantity"), pred.get("unit"))
    exp_base = exp.get("base")
    if (base is None) != (exp_base is None) or (
            base and (base["unit"] != exp_base["unit"]
                      or not same_quantity(base["amount"], exp_base["amount"]))):
        if not serious:
            serious.append("base")
    if not same_name(pred.get("name"), exp.get("name")):
        minor.append("name")
    return serious, minor


def run(recipes, settings, second_opinion, max_serious, line_parser=parse_line):
    results = []
    for recipe in recipes:
        row = {"id": recipe["id"], "source": recipe["source"], "lines": [], "serious": 0,
               "minor": 0, "dudas": 0}
        row["servings_ok"] = parse_servings(recipe.get("servings_raw")) == recipe["expected"]["servings"]
        row["minutes_ok"] = parse_minutes(recipe.get("time_raw")) == recipe["expected"]["minutes"]
        for line in recipe["lines"]:
            result = line_parser(line["raw"], settings=settings, second_opinion=second_opinion)
            entry = {"raw": line["raw"], "source": result["source"], "pred": result["pred"]}
            if result["source"] == "dudas":
                row["dudas"] += 1
            else:
                serious, minor = score_line(result["pred"], line["expected"])
                entry.update(serious=serious, minor=minor)
                row["serious"] += bool(serious)
                row["minor"] += bool(minor)
            row["lines"].append(entry)
        row["passed"] = row["servings_ok"] and row["minutes_ok"] and row["serious"] <= max_serious
        results.append(row)
    return results


def report(results, max_serious, elapsed, second_opinion):
    lines_total = sum(len(r["lines"]) for r in results)
    out = ["# Examen de recetas completas", "",
           f"Modo: {'híbrido con segunda opinión' if second_opinion else 'híbrido simple'}. "
           f"Umbral: como mucho {max_serious} errores graves por receta. Tiempo: {elapsed:.0f} s.", "",
           f"**Recetas aprobadas: {sum(r['passed'] for r in results)} de {len(results)}** · "
           f"recetas sin ningún error grave: {sum(r['serious'] == 0 for r in results)} · "
           f"líneas con error grave: {sum(r['serious'] for r in results)} de {lines_total} · "
           f"líneas a dudas: {sum(r['dudas'] for r in results)}", "",
           "| Receta | Raciones | Tiempo | Errores graves | Leves | Dudas | Aprobada |",
           "|---|---|---|---|---|---|---|"]
    for r in results:
        out.append(f"| {r['id']} | {'sí' if r['servings_ok'] else 'NO'} | {'sí' if r['minutes_ok'] else 'NO'} "
                   f"| {r['serious']} | {r['minor']} | {r['dudas']} | {'sí' if r['passed'] else 'NO'} |")
    out += ["", "## Errores graves", ""]
    for r in results:
        for e in r["lines"]:
            if e.get("serious"):
                p = e["pred"]
                out.append(f"- {r['id']}: `{e['raw']}` -> {p.get('quantity')} {p.get('unit')} "
                           f"{p.get('name')} ({', '.join(e['serious'])})")
    return "\n".join(out) + "\n"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--simple", action="store_true", help="no second opinion")
    parser.add_argument("--umbral", type=int, default=0, help="max serious errors per recipe")
    args = parser.parse_args()
    enter_root()
    settings = load_settings()
    with safe_open("examen/examen_recetas.jsonl") as f:
        recipes = [json.loads(line) for line in f if line.strip()]
    start = time.time()
    results = run(recipes, settings, not args.simple, args.umbral)
    elapsed = time.time() - start
    with safe_open("examen/pred_recetas.jsonl", "w") as f:
        for r in results:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    text = report(results, args.umbral, elapsed, not args.simple)
    with safe_open("examen/informe_recetas.md", "w") as f:
        f.write(text)
    print(text)


if __name__ == "__main__":
    main()
