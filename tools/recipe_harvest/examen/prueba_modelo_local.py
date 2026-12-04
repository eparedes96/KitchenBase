"""Run the golden exam through a local Ollama model, inside the harvest folder.

Usage (from the KitchenBase_cosecha folder):  python -m examen.prueba_modelo_local qwen3.5:9b
Then:  python examen/corregir_examen.py examen/pred_qwen3.5_9b.jsonl examen/examen_ingredientes.jsonl -v
"""
import json
import sys
import time

from cosecha.guard import enter_root, safe_open
from cosecha.pinche import ask, normalize, safety_net, validate


def main():
    enter_root()
    model = sys.argv[1]
    out = f"examen/pred_{model.replace(':', '_').replace('/', '_')}.jsonl"
    start, invalid = time.time(), 0
    with safe_open("examen/examen_ingredientes.jsonl") as exam, safe_open(out, "w") as f:
        for line in exam:
            row = json.loads(line)
            try:
                pred = safety_net(row["raw"], normalize(ask(row["raw"], model=model)))
            except Exception as exc:  # a failed line simply scores as wrong
                pred = {"error": str(exc)}
            problems = validate(pred)
            invalid += bool(problems)
            f.write(json.dumps({"id": row["id"], **pred, "problems": problems}, ensure_ascii=False) + "\n")
            print(row["id"], row["raw"], "->", pred.get("quantity"), pred.get("unit"), pred.get("name"))
    elapsed = time.time() - start
    print(f"Saved {out} in {elapsed:.0f} s ({elapsed / 106:.2f} s/line); invalid answers: {invalid}")


if __name__ == "__main__":
    main()
