"""Baseline rule-based ingredient parser (Spanish + English), no AI.

The rules now live in cosecha/reglas.py; this script only runs them over the exam.
Usage: python reglas_base.py examen_ingredientes.jsonl > pred_reglas.jsonl
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # so "cosecha" imports

from cosecha.reglas import parse  # noqa: E402

if __name__ == "__main__":
    for line in open(sys.argv[1], encoding="utf-8"):
        row = json.loads(line)
        pred, _confident = parse(row["raw"])
        print(json.dumps({"id": row["id"], **pred}, ensure_ascii=False))
