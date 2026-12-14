"""Trial of the staged harvest on a few recipes per source (D-070), offline.

Usage, from the harvest folder (Ollama must be running):
    python -m cosecha.ensayo                       # 10 recipes per source
    python -m cosecha.ensayo --por-fuente 5 --semilla 7
    python -m cosecha.ensayo --fuente themealdb --fuente recetas-cocina
    python -m cosecha.ensayo --pegadas-nuevas 10   # 10 more of each glued site, never seen before

With "judge_model" in config/settings.json (a model of another family, proposal A of D-070)
the judge decides the points in dispute; without it, such recipes go to the section box.

Nothing is downloaded and nothing of the real harvest is touched (bandeja/, dudas/,
estado/ stay as they are). Recipes are taken at random (fixed seed) from what entrada/
already holds; for the glued sites of recetas-cocina (recetas.com, recetasgratis.net),
which were never harvested, rows are taken from the CSV already on disk. Everything goes
to ensayo/<time>/, with informe.md comparing each recipe with its current version in
bandeja/ when there is one.
"""
import argparse
import datetime
import json
import random

from . import etapas, memoria, revision, secciones
from .adaptadores import ADAPTERS
from .adaptadores.base import safe_item_name
from .adaptadores.recetas_cocina import GLUED_SITES, site_of
from .articulos import article_reason
from . import modos
from .ejecutar import load_sources
from .formato import build
from .guard import enter_root, load_settings, safe_open, safe_path
from .modelos import check_models
from .repaso import retry_doubt

DEFAULT_SEED = 20261214


def stored_items(source):
    folder = safe_path(f"entrada/{source}")
    if not folder.exists():
        return []
    return sorted(f.stem for f in folder.glob("*.json"))


def current_version(source, name):
    """The recipe as the current harvest left it in bandeja/ (newest batch), or None."""
    tray = safe_path("bandeja")
    if not tray.exists():
        return None
    found = sorted(tray.glob(f"*/{source}/{name}.json"))
    if not found:
        return None
    with open(found[-1], encoding="utf-8") as f:
        return json.load(f)


def _lines(recipe):
    return [(i.get("raw_text"), i.get("quantity"), i.get("unit"), i.get("name"),
             i["resolution"]["status"]) for i in recipe.get("ingredients", [])]


def compare(old, new):
    """Short comparison of the ingredient lines of two versions of one recipe."""
    if old is None:
        return {"before": None}
    a, b = _lines(old), _lines(new)
    changed = [{"before": x, "after": y} for x, y in zip(a, b) if x != y]
    return {"lines_before": len(a), "lines_after": len(b), "changed": changed[:20],
            "steps_before": len(old.get("steps", [])), "steps_after": len(new.get("steps", []))}


def pick(adapter, n, rng):
    """(item, original, raw) for n recipes of one source, from disk only."""
    chosen = []
    names = stored_items(adapter.id)
    rng.shuffle(names)
    for name in names:
        if len(chosen) >= n:
            break
        with safe_open(f"entrada/{adapter.id}/{name}.json") as f:
            original = json.load(f)
        if not isinstance(original, dict) or name.endswith(".csv"):
            continue
        raw = adapter.to_raw(original, name)
        if raw is not None:
            chosen.append((name, original, raw))
    return chosen


def pick_glued(adapter, n, rng, exclude=()):
    """For recetas-cocina: n rows of each glued site, from the CSV on disk, never one in
    exclude (the rows of an earlier trial)."""
    rows = adapter._load(None)
    out = []
    for site in GLUED_SITES:
        ids = sorted(i for i, r in rows.items() if site_of(r.get("url")) == site and i not in exclude)
        for item in rng.sample(ids, min(n, len(ids))):
            row = {k: v for k, v in rows[item].items() if k}
            raw = adapter.to_raw(row, item)
            if raw is not None:
                out.append((item, row, raw))
    return out


def run(sources, per_source, seed, settings, new_glued=0):
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    base = f"ensayo/{stamp}"
    configs = load_sources()
    corrections, answers = revision.load(), secciones.load_answers()
    report = {"stamp": stamp, "seed": seed, "per_source": per_source, "sources": {}}
    for source_id in sources:
        adapter = ADAPTERS[source_id](configs.get(source_id))
        if hasattr(adapter, "_load"):
            adapter._load(None)  # CSV already on disk; never downloads here
        rng = random.Random(f"{seed}-{source_id}")
        chosen = pick(adapter, per_source, rng)
        groups = {}
        if source_id == "recetas-cocina":
            earlier = pick_glued(adapter, per_source, rng)  # same rows as the earlier trials
            groups = {item: "glued-earlier" for item, _o, _r in earlier}
            chosen += earlier
            if new_glued:
                fresh = pick_glued(adapter, new_glued, random.Random(f"{seed}-new-glued"),
                                   exclude={item for item, _o, _r in earlier})
                groups.update({item: "glued-new" for item, _o, _r in fresh})
                chosen += fresh
        summary = {"recipes": 0, "section_box": 0, "articles": 0, "doubt_lines": 0,
                   "lines": {}, "recipes_detail": []}
        for item, _original, raw in chosen:
            name = safe_item_name(item)
            staged = etapas.prepare(raw, source_id, settings, answers=answers)
            _dump(f"{base}/etapas/{source_id}/{name}.json", staged["record"])
            detail = {"item": name, "group": groups.get(item), "url": raw.get("url"), "sections": {
                "ingredients": staged["record"].get("ingredients", {}).get("how"),
                "steps": staged["record"].get("steps", {}).get("how")}}
            if staged["status"] == "cajon":
                summary["section_box"] += 1
                _dump(f"{base}/cajon/{source_id}-{name}.json", etapas.cajon_entry(staged, source_id, item))
                summary["recipes_detail"].append({**detail, "result": "cajon", "reason": staged["reason"]})
                continue
            raw = staged["raw"]
            reason = article_reason(raw) or revision.discard_reason(corrections, source_id, raw.get("title"))
            if reason:
                summary["articles"] += 1
                summary["recipes_detail"].append({**detail, "result": "descarte", "reason": reason})
                continue
            final, doubts = build(raw, {"id": source_id, "name": adapter.name, "license": adapter.license,
                                        "language": adapter.language}, f"ensayo-{stamp}", settings,
                                  retry=retry_doubt, corrections=corrections)
            _dump(f"{base}/bandeja/{source_id}/{name}.json", final)
            if doubts:
                _dump(f"{base}/dudas/{source_id}-{name}.json", {"title": final["recipe"]["title"], "lines": doubts})
            summary["recipes"] += 1
            summary["doubt_lines"] += len(doubts)
            for k, v in final["harvest"]["lines"].items():
                summary["lines"][k] = summary["lines"].get(k, 0) + v
            summary["recipes_detail"].append({**detail, "result": "ok", "title": final["recipe"]["title"],
                                              "doubts": len(doubts),
                                              "compare": compare(current_version(source_id, name), final)})
        report["sources"][source_id] = summary
    report["model_answers"] = dict(memoria.stats)
    _dump(f"{base}/resumen.json", report)
    with safe_open(f"{base}/informe.md", "w") as f:
        f.write(informe(report))
    return base, report


def informe(report):
    out = [f"# Ensayo de la cosecha por etapas ({report['stamp']})", "",
           f"Semilla {report['seed']}, {report['per_source']} recetas por fuente "
           f"(y {report['per_source']} por cada web pegada de recetas-cocina).", "",
           "| Fuente | Recetas | Cajón | Descartes | Líneas en duda | Líneas por método |",
           "|---|---|---|---|---|---|"]
    for source, s in report["sources"].items():
        methods = ", ".join(f"{k} {v}" for k, v in sorted(s["lines"].items()) if v)
        out.append(f"| {source} | {s['recipes']} | {s['section_box']} | {s['articles']} | "
                   f"{s['doubt_lines']} | {methods} |")
    out += ["", f"Respuestas del modelo: {report['model_answers']}", ""]
    for source, s in report["sources"].items():
        out += [f"## {source}", ""]
        for d in s["recipes_detail"]:
            cmp_ = d.get("compare") or {}
            change = ""
            if cmp_.get("before") is None and "lines_before" not in cmp_:
                change = "sin versión anterior"
            elif cmp_:
                change = (f"líneas {cmp_['lines_before']}→{cmp_['lines_after']}, "
                          f"{len(cmp_['changed'])} cambiadas, pasos {cmp_['steps_before']}→{cmp_['steps_after']}")
            out.append(f"- {d['item']} [{d['result']}] secciones: {d['sections']} "
                       f"{d.get('reason') or ''} {change}".rstrip())
        out.append("")
    return "\n".join(out) + "\n"


def _dump(path, data):
    with safe_open(path, "w") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
        f.write("\n")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Trial of the staged harvest (D-070)")
    parser.add_argument("--por-fuente", type=int, default=10)
    parser.add_argument("--semilla", type=int, default=DEFAULT_SEED)
    parser.add_argument("--fuente", choices=sorted(ADAPTERS), action="append")
    parser.add_argument("--pegadas-nuevas", type=int, default=0,
                        help="more recipes of each glued site that no earlier trial used")
    parser.add_argument("--sin-memoria", action="store_true")
    parser.add_argument("--modo", choices=modos.MODES,
                        help="extraction mode (D-071); without it the settings are used as they are")
    args = parser.parse_args(argv)
    enter_root()
    settings = load_settings()
    if args.modo:
        settings = modos.mode_settings(settings, args.modo)
    check_models(settings)
    memoria.set_enabled(not args.sin_memoria)
    base, report = run(args.fuente or list(ADAPTERS), args.por_fuente, args.semilla, settings,
                      args.pegadas_nuevas)
    print(json.dumps({"folder": base, "sources": {k: {x: v[x] for x in ("recipes", "section_box",
                      "articles", "doubt_lines")} for k, v in report["sources"].items()}},
                     ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
