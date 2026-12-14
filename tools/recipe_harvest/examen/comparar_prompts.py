"""Compare prompt variants of the main model on an exam, several times each.

Usage (from the KitchenBase_cosecha folder, with Ollama running):
  python -m examen.comparar_prompts --exam examen/examen_dudas.jsonl --variants base fewshot hint --repeats 3
Writes examen/comparacion_<exam>.json and prints a table per variant:
  buena      the answer passes every check of the pipeline AND matches the expected one
  mala-muda  passes every check but is WRONG: the dangerous kind, nothing would warn about it
  duda       the pipeline would send the line to the doubts tray (a check fails)
  acierta    the answer equals the expected one, whatever the checks say. In examen_dudas.jsonl
             about a quarter of the expected answers (laurel -> hoja, "30 Queso" -> gramos) can
             never pass the checks by design: the pattern rules settle those, not the model.
Only the main model is measured here (no second opinion, no pattern rules): the question is
how often Qwen alone gives a usable answer.
"""
import argparse
import json
import time
from collections import defaultdict

from cosecha.guard import enter_root, safe_open
from cosecha.pinche import ask, normalize, safety_net, validate
from cosecha.reglas import unit_written
from cosecha.troceo import STARTS_WITH_AMOUNT, fix_with_code, number_changed
from examen.corregir_examen import norm, same_name, same_quantity
from examen.variantes_prompt import VARIANTS


def pipeline_problems(raw, pred):
    problems = validate(pred)
    if not problems and STARTS_WITH_AMOUNT.match(raw) and pred.get("quantity") is None:
        problems = ["amount dropped"]
    if not problems and not unit_written(raw, pred.get("unit")):
        problems = ["unit not in line"]
    if not problems and number_changed(raw, pred.get("quantity")):
        problems = ["number changed"]
    return problems


def matches(pred, exp):
    return (same_quantity(pred.get("quantity"), exp["quantity"])
            and norm(pred.get("unit")) == norm(exp["unit"])
            and same_name(pred.get("name"), exp["name"]))


def run_line(row, variant, model, ask_fn=ask, with_code=False):
    raw = row["raw"]
    try:
        pred = safety_net(raw, normalize(ask_fn(raw, model=model, prompt=VARIANTS[variant](raw))))
        if with_code:
            pred = fix_with_code(raw, pred)
    except Exception as exc:  # a failed call is a doubt
        return "duda", ["error: " + str(exc)], {}
    problems = pipeline_problems(raw, pred)
    pred["_acierta"] = matches(pred, row["expected"])  # right answer, whatever the checks say
    if problems:
        return "duda", problems, pred
    return ("buena" if pred["_acierta"] else "mala-muda"), [], pred


def main(argv=None, ask_fn=ask):
    parser = argparse.ArgumentParser()
    parser.add_argument("--exam", default="examen/examen_dudas.jsonl")
    parser.add_argument("--variants", nargs="+", default=list(VARIANTS))
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--model", default="qwen3.5:9b")
    parser.add_argument("--con-codigo", action="store_true",
                        help="apply troceo.fix_with_code to every answer (the code fixes of D-069)")
    args = parser.parse_args(argv)
    enter_root()
    with safe_open(args.exam) as f:
        rows = [json.loads(line) for line in f if line.strip()]
    report, detail = {}, {}
    for variant in args.variants:
        counts, per_line, start = defaultdict(int), defaultdict(list), time.time()
        for rep in range(args.repeats):
            for row in rows:
                verdict, problems, pred = run_line(row, variant, args.model, ask_fn, args.con_codigo)
                counts[verdict] += 1
                counts["acierta"] += bool(pred.get("_acierta"))
                per_line[row["id"]].append(verdict)
        total = len(rows) * args.repeats
        unstable = sum(1 for v in per_line.values() if len(set(v)) > 1)
        report[variant] = {k: counts[k] for k in ("buena", "mala-muda", "duda", "acierta")}
        report[variant].update(total=total, unstable_lines=unstable, seconds=round(time.time() - start))
        detail[variant] = {str(i): v for i, v in per_line.items()}
        r = report[variant]
        print(f"{variant:10s} buena {100 * r['buena'] / total:5.1f}%  mala-muda {100 * r['mala-muda'] / total:5.1f}%  "
              f"duda {100 * r['duda'] / total:5.1f}%  acierta {100 * r['acierta'] / total:5.1f}%  lineas inestables {unstable}/{len(rows)}  {r['seconds']} s")
    name = args.exam.rsplit("/", 1)[-1].replace(".jsonl", "") + ("_codigo" if args.con_codigo else "")
    with safe_open(f"examen/comparacion_{name}.json", "w") as f:
        json.dump({"model": args.model, "repeats": args.repeats, "report": report, "detail": detail},
                  f, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
