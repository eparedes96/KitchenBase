"""Score predictions separately on the held-out part of the exam (id % 3 == 0) and the rest.

The prompt and rules have been tuned while looking at the exam, so the overall score is
optimistic. The held-out lines were not looked at line by line during round 3, so they
are a fairer estimate. (They were seen in rounds 1-2, so they are not fully clean.)

Usage: python examen/nota_por_partes.py pred1.jsonl [pred2.jsonl ...]
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from corregir_examen import norm, same_name, same_quantity  # noqa: E402

EXAM = Path(__file__).resolve().parent / "examen_ingredientes.jsonl"


def correct(pred, exp):
    return (same_quantity(pred.get("quantity"), exp["quantity"])
            and norm(pred.get("unit")) == norm(exp["unit"])
            and same_name(pred.get("name"), exp["name"]))


def main():
    exam = [json.loads(line) for line in open(EXAM, encoding="utf-8")]
    for path in sys.argv[1:]:
        preds = {r["id"]: r for r in map(json.loads, open(path, encoding="utf-8"))}
        parts = {"reservado (id%3==0)": [], "resto": []}
        for row in exam:
            key = "reservado (id%3==0)" if row["id"] % 3 == 0 else "resto"
            parts[key].append(correct(preds.get(row["id"], {}), row["expected"]))
        total = sum(sum(v) for v in parts.values())
        line = f"{path}: total {total}/{len(exam)} ({100 * total / len(exam):.1f} %)"
        for key, oks in parts.items():
            line += f" | {key} {sum(oks)}/{len(oks)} ({100 * sum(oks) / len(oks):.1f} %)"
        print(line)


if __name__ == "__main__":
    main()
