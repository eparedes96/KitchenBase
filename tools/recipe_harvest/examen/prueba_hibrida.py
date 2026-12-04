"""Run the golden exam in hybrid mode: rules for clean lines, the local model for the rest.

Usage (from the KitchenBase_cosecha folder):  python -m examen.prueba_hibrida [model] [output] [--doble]
--doble adds the second opinion (settings.second_model): lines where the two models
disagree go to "dudas".
Then:  python examen/corregir_examen.py examen/pred_hibrido.jsonl examen/examen_ingredientes.jsonl -v

Each output line has "source": "reglas" (rules were confident), "modelo" (model answer
passed validation) or "dudas" (model answer was invalid or failed; the rules answer is
kept and the line would go to the doubts tray).
"""
import json
import sys
import time
from collections import Counter

from cosecha.guard import enter_root, load_settings, safe_open
from cosecha.pinche import ask, normalize, safety_net, validate
from cosecha.reglas import parse
from cosecha.troceo import parse_line


def main():
    enter_root()
    args = [a for a in sys.argv[1:] if a != "--doble"]
    double = "--doble" in sys.argv
    model = args[0] if args else "qwen3.5:9b"
    out = args[1] if len(args) > 1 else "examen/pred_hibrido.jsonl"
    settings = dict(load_settings(), model=model)
    start, sources = time.time(), Counter()
    with safe_open("examen/examen_ingredientes.jsonl") as exam, safe_open(out, "w") as f:
        for line in exam:
            row = json.loads(line)
            if double:
                result = parse_line(row["raw"], settings=settings)
                pred, source, problems = result["pred"], result["source"], result["problems"]
                sources[source] += 1
                f.write(json.dumps({"id": row["id"], **pred, "source": source, "problems": problems},
                                   ensure_ascii=False) + "\n")
                print(row["id"], source, row["raw"], "->", pred.get("quantity"), pred.get("unit"),
                      pred.get("name"))
                continue
            rules_pred, confident = parse(row["raw"])
            problems = []
            if confident:
                pred, source = rules_pred, "reglas"
            else:
                try:
                    pred = safety_net(row["raw"], normalize(ask(row["raw"], model=model)))
                    problems = validate(pred)
                except Exception as exc:  # a failed call is treated like an invalid answer
                    problems = [f"error: {exc}"]
                if problems:
                    pred, source = rules_pred, "dudas"
                else:
                    source = "modelo"
            sources[source] += 1
            f.write(json.dumps({"id": row["id"], **pred, "source": source, "problems": problems},
                               ensure_ascii=False) + "\n")
            print(row["id"], source, row["raw"], "->", pred.get("quantity"), pred.get("unit"),
                  pred.get("name"))
    elapsed = time.time() - start
    total = sum(sources.values())
    print(f"Saved {out} in {elapsed:.0f} s ({elapsed / total:.2f} s/line); "
          f"reglas: {sources['reglas']}, modelo: {sources['modelo']}, dudas: {sources['dudas']}")


if __name__ == "__main__":
    main()
