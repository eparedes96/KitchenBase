"""Cut exam and training export for the two cut-marking models (D-072, D-073).

Real glued recipes (recetas.com, recetasgratis.net) are prepared by the judges system, confirmed
by Enrique on the review screen, and become the exam: 50 to 100 per site that no model ever sees
while training. Nothing here trains anything or touches the database.

Folders inside the harvest folder (texts of third parties: never in the repository):
  entrenamiento/examen_cortes/propuestas/<site>/<id>.json    prepared for the review screen
  entrenamiento/examen_cortes/confirmadas/<site>/<id>.json   Enrique's answers (screen output)
  entrenamiento/examen_cortes/examen_ids.json                the frozen exam list
  entrenamiento/banco/*.jsonl                                fabricated examples, training export

Commands (from the harvest folder):
  python -m cosecha.examen_cortes fabricar --semilla 1 [--por-sitio 1]
  python -m cosecha.examen_cortes fidelidad
  python -m cosecha.examen_cortes preparar --por-fuente 75 [--semilla N]   (needs Ollama)
  python -m cosecha.examen_cortes exportar
  python -m cosecha.examen_cortes corregir --predicciones <file.jsonl>
"""
import argparse
import hashlib
import json
import random
import re

from . import banco, cortes, normalizar, secciones
from .guard import enter_root, safe_open, safe_path

BASE = "entrenamiento"
SITE_NAMES = {"recetas.com": "recetas.com", "recetasgratis.net": "recetasgratis"}
THRESHOLDS = {"silent_errors": 0, "repeat_same": True}
ID_SAFE = re.compile(r"[^A-Za-z0-9_.-]")


def site_name(url):
    from .adaptadores.recetas_cocina import site_of
    return SITE_NAMES.get(site_of(url))


def text_hash(*texts):
    return hashlib.sha1(cortes.squeeze("".join(texts)).lower().encode("utf-8")).hexdigest()


# --- proposals of the judges system ----------------------------------------------------------

def _ingredient_proposal(text, settings, asker):
    result = secciones.split_glued_ingredients(text, settings, asker)
    cuts = result.get("cuts") or {}
    pieces = cuts.get("proposal") or result.get("rules_proposal")
    doubts = [{"trozo": d["context"], "motivo": "los jueces no coinciden: a favor " + ", ".join(d["yes"]) +
               "; en contra " + ", ".join(d["no"])} for d in cuts.get("disputed", [])]
    doubts += [{"trozo": None, "motivo": p} for p in result.get("problems", [])]
    return pieces, doubts, result["how"]


def _step_proposal(text, settings, asker, site=None):
    if site == "recetas.com":
        # unnumbered web: one step per sentence, the user joins the ones that are one step
        return cortes.sentence_pieces(text), [], "frases"
    tokens = secciones.tokenize_spaces(text)
    starts, sure = secciones.numbered_step_starts(tokens)
    if starts is None:
        return [text.strip()], [], "bloque único"
    if sure:
        return secciones.pieces(tokens, starts), [], "reglas"
    result = secciones.split_glued_steps(text, settings, asker)
    cuts = result.get("cuts") or {}
    pieces = cuts.get("proposal") or result.get("rules_proposal") or secciones.pieces(tokens, starts)
    doubts = [{"trozo": None, "motivo": p} for p in result.get("problems", [])]
    return pieces, doubts, result["how"]


def proposal_file(raw, site, settings, asker):
    """The file the review screen opens for one real glued recipe (format agreed with the screen's
    thread). raw comes from the recetas-cocina adapter."""
    ready, _changed = normalizar.normalize_raw(raw)
    title = ready.get("title")
    steps_text = ready.get("steps_text") or ""
    if not title and ready.get("title_in_steps") and steps_text:
        title, steps_text, _how = secciones.title_from_steps(steps_text, ready.get("url"))
    ing_original = ready.get("ingredients_text") or ""
    ing_work = cortes.work_text(ing_original, "ingredients")
    steps_work = cortes.work_text(steps_text, "steps")
    ing_pieces, ing_doubts, ing_how = _ingredient_proposal(ing_original, settings, asker)
    step_pieces, step_doubts, step_how = _step_proposal(steps_work, settings, asker, site)
    url = ready.get("original_url") or ready.get("url")
    from .licencias import license_class, lookup
    return {
        "id": f"{site}-{ready.get('item_id')}", "fuente": site, "titulo": title,
        "texto_original": f"{ing_original}\n\n{steps_text}".strip(),
        "ingredientes_original": ing_original, "ingredientes_trabajo": ing_work,
        "ingredientes_propuestos": ing_pieces,
        "pasos_original": steps_text, "pasos_trabajo": steps_work, "pasos_propuestos": step_pieces,
        "licencia": lookup(url)[2], "licencia_clase": license_class(url), "fuente_url": url,
        "origen": "real", "examen": True,
        "propuesta_por": {"jueces": {"ingredientes": ing_how, "pasos": step_how}, "haiku": None},
        "dudas": ing_doubts + step_doubts,
        "une_bien": {"ingredientes": cortes.joins_back(ing_original, ing_pieces, "ingredients"),
                     "pasos": cortes.joins_back(steps_text, step_pieces, "steps")},
    }


def choose_exam(rows, per_site, seed, excluded=()):
    """rows: {site: [item ids]}. A fixed pick per site, never one in `excluded`."""
    chosen = {}
    for site, ids in rows.items():
        pool = sorted(i for i in ids if i not in set(excluded))
        chosen[site] = random.Random(f"{seed}-{site}").sample(pool, min(per_site, len(pool)))
    return chosen


# --- confirmed answers -> examples -------------------------------------------------------------

def confirmed_examples(proposal, confirmed, exam=True):
    """Examples (ingredients, steps) from a proposal and the screen's answer. Only confirmed
    recipes count. Returns (examples, problems): a problem is a part whose final pieces do not
    join back to the text or whose cut falls inside a word."""
    if confirmed.get("estado") != "confirmada":
        return [], []
    examples, problems = [], []
    for part, key_text, key_final in (("ingredients", "ingredientes_trabajo", "ingredientes_finales"),
                                      ("steps", "pasos_trabajo", "pasos_finales")):
        ex = cortes.example(
            proposal[key_text], confirmed.get(key_final) or [], part,
            ident=f"{proposal['id']}-{part}", source=proposal["fuente"], origin="real",
            license=proposal["licencia"], source_url=proposal.get("fuente_url"), exam=exam,
            extra={"licencia_clase": proposal.get("licencia_clase"), "dudas": len(proposal.get("dudas") or [])})
        if ex is None:
            problems.append(f"{proposal['id']} {part}: los trozos finales no son cortes puros del texto "
                            "(o un corte cae dentro de una palabra)")
        else:
            examples.append(ex)
    return examples, problems


def check_separation(training, exam):
    """Errors when anything of the exam can reach training: same id, same recipe it was made
    from, same address, or the same text (spaces and dashes ignored). Empty list = clean."""
    errors = []
    exam_ids = {e["id"] for e in exam}
    exam_texts = {text_hash(e["texto"]) for e in exam}
    exam_urls = {e.get("fuente_url") for e in exam if e.get("fuente_url")}
    exam_recipes = {e["id"].rsplit("-", 1)[0] for e in exam}
    for t in training:
        if t["id"] in exam_ids or t.get("examen"):
            errors.append(f"{t['id']}: ejemplo del examen dentro del entrenamiento")
        elif text_hash(t["texto"]) in exam_texts:
            errors.append(f"{t['id']}: mismo texto que un ejemplo del examen")
        elif t.get("fuente_url") in exam_urls or t.get("derivada_de") in exam_recipes \
                or t["id"].rsplit("-", 1)[0] in exam_recipes:
            errors.append(f"{t['id']}: sale de una receta del examen")
    return errors


# --- scoring a model on the exam -----------------------------------------------------------------

def grade(exam, predictions, baseline=None):
    """exam: examples with "examen": true. predictions: {id: {"cortes": [...], "dudas": [...]}}.
    Returns a per-site report against the thresholds (D-072, D-073): 0 silent errors in the exam. The
    "better than today" and "same result twice" thresholds need `baseline` and a second run, which
    the caller compares."""
    by_site, missing = {}, []
    for ex in exam:
        pred = predictions.get(ex["id"])
        if pred is None:
            missing.append(ex["id"])
            continue
        result = cortes.score(pred["cortes"], ex["cortes"], pred.get("dudas", ()))
        by_site.setdefault(ex["fuente"], []).append({"id": ex["id"], **result})
    report = {"missing": missing, "sites": {}}
    for site, results in by_site.items():
        total = cortes.summarise(results)
        report["sites"][site] = {**total, "passes_silent_threshold": total["silent_errors"] == 0,
                                 "failures": [r for r in results if not r["exact"]][:20]}
    report["passes"] = bool(report["sites"]) and not missing and all(
        s["passes_silent_threshold"] for s in report["sites"].values())
    if baseline:
        report["baseline"] = baseline
    return report


def same_predictions(first, second):
    return {k: sorted(v["cortes"]) for k, v in first.items()} == {k: sorted(v["cortes"]) for k, v in second.items()}


# --- files ---------------------------------------------------------------------------------------

def read_json(path):
    with safe_open(path, encoding="utf-8") as f:
        return json.load(f)


def write_json(path, data):
    with safe_open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)


def read_jsonl(path):
    with safe_open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def write_jsonl(path, rows):
    with safe_open(path, "w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")


def load_clean_recipes():
    tray = safe_path("bandeja")
    out = []
    for path in sorted(tray.glob("*/*/*.json")) if tray.exists() else []:
        if path.parent.name in ("recetas-cocina",):
            continue  # glued sources are never an answer key
        out.append(read_json(path))
    return out


def load_exam_ids():
    path = safe_path(f"{BASE}/examen_cortes/examen_ids.json")
    return read_json(path) if path.exists() else {}


def load_confirmed(only_exam=None):
    """(examples, problems) of every confirmed recipe with its proposal."""
    base = safe_path(f"{BASE}/examen_cortes")
    examples, problems = [], []
    for path in sorted((base / "confirmadas").glob("*/*.json")) if (base / "confirmadas").exists() else []:
        proposal_path = base / "propuestas" / path.parent.name / path.name
        if not proposal_path.exists():
            problems.append(f"{path.name}: no hay propuesta con ese id")
            continue
        proposal, confirmed = read_json(proposal_path), read_json(path)
        exam = proposal.get("examen", True)
        if only_exam is not None and exam != only_exam:
            continue
        ex, prob = confirmed_examples(proposal, confirmed, exam=exam)
        examples += ex
        problems += prob
    return examples, problems


# --- commands ----------------------------------------------------------------------------------------

def cmd_fabricar(args):
    recipes = load_clean_recipes()
    examples, report = banco.build_bank(recipes, args.semilla, per_site=args.por_sitio)
    write_jsonl(f"{BASE}/banco/fabricados.jsonl", examples)
    write_json(f"{BASE}/banco/fabricados_informe.json", report)
    print(json.dumps(report, ensure_ascii=False, indent=1))


def cmd_fidelidad(args):
    fake = read_jsonl(f"{BASE}/banco/fabricados.jsonl")
    real = {}
    base = safe_path(f"{BASE}/examen_cortes/propuestas")
    for path in sorted(base.glob("*/*.json")) if base.exists() else []:
        p = read_json(path)
        real.setdefault(p["fuente"], []).append(p["ingredientes_original"])
    report = {}
    for site in banco.SITES:
        texts = [e["texto"] for e in fake if e["fuente"] == site and e["parte"] == "ingredients"
                 and e["origen"] == "fabricada" and e.get("estilo") != "dificil"]
        if not real.get(site):
            report[site] = "sin textos reales todavía: ejecuta antes «preparar»"
            continue
        report[site] = banco.compare_styles(banco.style_stats(texts), banco.style_stats(real[site]))
    write_json(f"{BASE}/banco/fidelidad.json", report)
    print(json.dumps(report, ensure_ascii=False, indent=1))


def cmd_preparar(args):
    from . import pinche
    from .adaptadores.recetas_cocina import RecetasCocina
    from .ejecutar import load_sources
    from .guard import load_settings
    from . import modos
    settings = modos.mode_settings(load_settings(), "jueces")
    adapter = RecetasCocina(load_sources().get("recetas-cocina"))
    rows = adapter._load(None)
    ids = {}
    for item, row in rows.items():
        name = site_name(row.get("url"))
        if name:
            ids.setdefault(name, []).append(item)
    previous = load_exam_ids()
    keep = {s: previous.get(s, []) for s in ids}
    pending = {s: max(0, args.por_fuente - len(keep[s])) for s in ids}
    picked = choose_exam({s: ids[s] for s in ids}, 10 ** 6, args.semilla,
                         excluded={i for v in previous.values() for i in v})
    for site in ids:
        keep[site] += picked[site][:pending[site]]
    write_json(f"{BASE}/examen_cortes/examen_ids.json", keep)
    for site, items in keep.items():
        if args.fuente and site != args.fuente:
            continue
        for item in items:
            target = f"{BASE}/examen_cortes/propuestas/{site}/{ID_SAFE.sub('_', site + '-' + item)}.json"
            if safe_path(target).exists() and not args.rehacer:
                continue
            raw = adapter.to_raw({k: v for k, v in rows[item].items() if k}, item)
            if raw is None:
                continue
            write_json(target, proposal_file(raw, site, settings, pinche.ask))
            print("preparada", target)


def cmd_exportar(args):
    fabricated = read_jsonl(f"{BASE}/banco/fabricados.jsonl")
    confirmed, problems = load_confirmed()
    real_exam = [e for e in confirmed if e["examen"]]
    # real recipes confirmed but kept out of the exam would go to training; today all are exam
    training = fabricated + [e for e in confirmed if not e["examen"]]
    errors = check_separation(training, real_exam)
    if errors:
        raise SystemExit("SEPARACIÓN ROTA:\n" + "\n".join(errors[:20]))
    write_jsonl(f"{BASE}/exportado/entrenamiento.jsonl", training)
    write_jsonl(f"{BASE}/exportado/examen.jsonl", real_exam)
    print(json.dumps({"entrenamiento": len(training), "examen": len(real_exam), "problemas": problems},
                     ensure_ascii=False, indent=1))


def cmd_corregir(args):
    exam = read_jsonl(f"{BASE}/exportado/examen.jsonl")
    predictions = {r["id"]: r for r in read_jsonl(args.predicciones)}
    report = grade(exam, predictions)
    write_json(f"{BASE}/exportado/resultado_examen.json", report)
    print(json.dumps(report, ensure_ascii=False, indent=1))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("fabricar")
    f.add_argument("--semilla", type=int, default=1)
    f.add_argument("--por-sitio", type=int, default=1)
    f.set_defaults(fn=cmd_fabricar)
    sub.add_parser("fidelidad").set_defaults(fn=cmd_fidelidad)
    p = sub.add_parser("preparar")
    p.add_argument("--por-fuente", type=int, default=75)
    p.add_argument("--semilla", type=int, default=20261214)
    p.add_argument("--fuente", choices=sorted(SITE_NAMES.values()), help="only this site")
    p.add_argument("--rehacer", action="store_true", help="rebuild proposals that already exist")
    p.set_defaults(fn=cmd_preparar)
    sub.add_parser("exportar").set_defaults(fn=cmd_exportar)
    c = sub.add_parser("corregir")
    c.add_argument("--predicciones", required=True)
    c.set_defaults(fn=cmd_corregir)
    args = parser.parse_args()
    enter_root()
    args.fn(args)


if __name__ == "__main__":
    main()
