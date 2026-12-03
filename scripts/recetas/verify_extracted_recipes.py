#!/usr/bin/env python3
"""Sanity checks for extracted recipe JSON files (common format v1.0).

Usage: python3 scripts/recetas/verify_extracted_recipes.py <dir_with_json_files>

Checks (rough, not a nutrition database): required fields, allowed units,
grams for countable units, grams per serving, salt ratio and kcal per serving.
The kcal table is approximate (per 100 g, from general knowledge) and only
catches gross errors such as 5 kg of salt or a 3000 kcal serving.
"""
import json
import sys
from pathlib import Path

ALLOWED_UNITS = {"g", "ml", "unidad", "diente", "hoja", "pizca"}
# ml -> g density by ingredient keyword (default 1.0)
DENSITY = {"aceite": 0.92, "leche": 1.03, "salsa de pescado": 1.2}
# Approximate kcal per 100 g. Water-like and missing entries count as 0 / unknown.
KCAL = {
    "cerdo": 250, "maíz pozolero": 72, "chile": 280, "cebolla": 40, "ajo": 149,
    "orégano": 265, "agua": 0, "sal": 0, "lechuga": 15, "rábano": 16, "lima": 30,
    "fideos de arroz": 360, "gamba": 85, "tofu": 144, "huevo": 143,
    "brotes de soja": 30, "cebolleta": 32, "aceite": 884, "pasta de tamarindo": 239,
    "salsa de pescado": 35, "azúcar": 387, "cacahuete": 567, "guindilla": 280,
    "berenjena": 25, "cordero": 250, "tomate": 20, "vino": 85, "canela": 247,
    "leche": 61, "mantequilla": 717, "harina": 364, "queso": 400, "nuez moscada": 525,
    "pimienta": 251, "arroz": 360, "caldo": 10, "azafrán": 310, "parmesano": 431,
    "manzana": 52, "hojaldre": 558,
}
REQUIRED = ["title", "servings", "ingredients", "steps", "source"]
SOURCE_REQUIRED = ["origin", "url", "license", "author_credit"]


def kcal_per_100(name):
    for key, val in KCAL.items():
        if key in name:
            return val
    return None


def grams(ing):
    q, unit, name = ing["quantity"], ing["unit"], ing["name"]
    if unit == "g":
        return q
    if unit == "ml":
        d = next((v for k, v in DENSITY.items() if k in name), 1.0)
        return q * d
    est = ing.get("grams_estimate")
    return est if est is not None else None


def check(path):
    doc = json.loads(path.read_text(encoding="utf-8"))
    problems = []
    for f in REQUIRED:
        if not doc.get(f):
            problems.append(f"falta el campo {f}")
    for f in SOURCE_REQUIRED:
        if not doc.get("source", {}).get(f):
            problems.append(f"falta source.{f}")
    total_g = salt_g = kcal = 0.0
    unknown_kcal = []
    for ing in doc.get("ingredients", []):
        if ing["unit"] not in ALLOWED_UNITS:
            problems.append(f"unidad no permitida: {ing['unit']} ({ing['name']})")
        if not ing["quantity"] or ing["quantity"] <= 0:
            problems.append(f"cantidad no válida: {ing['name']}")
        g = grams(ing)
        if g is None:
            problems.append(f"sin equivalente en gramos: {ing['name']}")
            continue
        if ing["unit"] in ("unidad", "diente", "hoja", "pizca") and g > 400:
            problems.append(f"peso estimado sospechoso: {ing['name']} {g} g")
        total_g += g
        if ing["name"] == "sal":
            salt_g += g
        k = kcal_per_100(ing["name"])
        if k is None:
            unknown_kcal.append(ing["name"])
        else:
            kcal += g * k / 100
    n = doc["servings"]
    per_g, per_k = total_g / n, kcal / n
    if not 120 <= per_g <= 900:
        problems.append(f"gramos por ración fuera de rango: {per_g:.0f}")
    if total_g and salt_g / total_g > 0.015:
        problems.append(f"sal por encima del 1,5%: {salt_g / total_g:.1%}")
    if not 250 <= per_k <= 900:
        problems.append(f"kcal por ración fuera de rango: {per_k:.0f}")
    units = [i["unit"] for i in doc["ingredients"]]
    direct = sum(u in ("g", "ml") for u in units)
    return {
        "file": path.name, "lines": len(units), "direct_g_ml": direct,
        "with_estimate": len(units) - direct, "g_per_serving": round(per_g),
        "kcal_per_serving": round(per_k), "salt_pct": round(100 * salt_g / total_g, 2),
        "unknown_kcal": unknown_kcal, "problems": problems,
    }


def main():
    folder = Path(sys.argv[1])
    bad = 0
    for p in sorted(folder.glob("*.json")):
        r = check(p)
        bad += bool(r["problems"])
        print(json.dumps(r, ensure_ascii=False))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
