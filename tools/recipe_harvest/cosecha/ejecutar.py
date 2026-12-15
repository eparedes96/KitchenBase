"""Harvest run, launched by hand (D-043, D-044).

Usage, from the harvest folder:
    python -m cosecha.ejecutar                      # one batch per approved source
    python -m cosecha.ejecutar --fuente themealdb --max 10
    python -m cosecha.ejecutar --sin-memoria        # ask the models again (D-070)

Each source gets its own batch of at most max_recipes_per_run (30) recipes:
  1. checks: Ollama and pinned models (stop everything if not OK); source not paused.
  2. what to fetch: the source's notebook (estado/<source>.json). While the archive is
     not finished, the next pending recipes; afterwards only new ones.
  3. polite download (allowlist, robots.txt, pauses, two slower retries).
  4. entrada/<source>/<item>.json  original as received (no images).
  5. stages (D-070, etapas.py): common clean-up and sections; what each stage did goes to
     etapas/<batch>/; a recipe whose glued text could not be cut with certainty goes to the
     section box cajon/<batch>/ instead.
  6. bandeja/<batch>/<source>/<item>.json  final format; doubtful lines also in dudas/<batch>/;
     articles that are not recipes go to descartes/<batch>/ instead.
  6b. absolute duplicates (D-076): a recipe whose page or whose title, ingredients and steps
     match one already in bandeja/ goes to descartes/ with the reason, not to bandeja/.
  7. notebook updated; review sample (10 % for the first 10 batches, then 5 %) in logs/.
A network failure after the retries pauses only that source and writes avisos/.
Nothing is ever written to the app database.
"""
import argparse
import datetime
import json

from . import estado
from .adaptadores import ADAPTERS
from .adaptadores.base import safe_item_name
from .articulos import article_reason
from .formato import build
from .repaso import retry_doubt
from . import duplicados, etapas, memoria, modos, revision, secciones
from .guard import enter_root, load_settings, safe_open
from .modelos import ModelCheckError, check_models
from .muestra import pick_sample
from .red import Client, FetchFailed


def requested_size(asked, settings):
    cap = int(settings.get("max_recipes_per_run", 30))
    return cap if asked is None else max(0, min(int(asked), cap))


def load_sources():
    with safe_open("config/fuentes.json") as f:
        return {s["id"]: s for s in json.load(f)["sources"]}


def _write_json(path, data):
    with safe_open(path, "w") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
        f.write("\n")


def next_items(state, adapter, client, size):
    """Refill the pending queue from the source when it is empty, then take up to size."""
    if not state["pending"]:
        offered = adapter.discover(client)
        done = set(state["done"]) | set(state.get("duplicates", {}))  # D-076: copies stay out
        state["pending"] = [i for i in dict.fromkeys(offered) if i not in done]
    keep = getattr(adapter, "still_offered", None)
    if keep:  # D-074: items that must no longer be fetched leave the queue
        state["pending"] = [i for i in state["pending"] if keep(i)]
    return state["pending"][:size]


def run_source(adapter, client, settings, size, batch, log):
    mode = settings.get("extraction_mode", modos.DEFAULT_MODE)
    pre = modos.prefix(mode)
    stamp = datetime.datetime.now().isoformat(timespec="seconds")
    state = estado.load(modos.state_id(mode, adapter.id))
    if state.get("paused"):
        log.write(f"{stamp} {adapter.id} skipped: paused ({state['paused']['reason']})\n")
        return {"source": adapter.id, "status": "paused"}
    written, doubts_total, missing, discarded, retried, boxed = [], 0, 0, 0, 0, 0
    index = duplicados.Index(pre)  # D-076
    corrections = revision.load()  # Claude's reviewed answers (D-057)
    answers = secciones.load_answers()  # answers for the section box (D-070)
    try:
        items = next_items(state, adapter, client, size)
        for item in items:
            original, raw = adapter.fetch(client, item)
            name = safe_item_name(item)
            _write_json(f"entrada/{adapter.id}/{name}.json", original)
            if raw is not None:  # D-070: clean-up and sections before anything else
                staged = etapas.prepare(raw, adapter.id, settings, answers=answers)
                _write_json(f"{pre}etapas/{batch}/{adapter.id}/{name}.json", staged["record"])
                if staged["status"] == "cajon":
                    boxed += 1
                    _write_json(f"{pre}cajon/{batch}/{adapter.id}-{name}.json",
                                etapas.cajon_entry(staged, adapter.id, item))
                    state["pending"].remove(item)
                    state["done"].append(item)
                    estado.save(state)
                    continue
                raw = staged["raw"]
            reason = article_reason(raw) if raw is not None else None
            if raw is not None and not reason:  # reviewed answer: recipe not usable (D-058)
                reason = revision.discard_reason(corrections, adapter.id, raw.get("title"))
            keys = duplicados.keys_of(raw, adapter.id) if raw is not None and not reason else []
            copy = index.match(keys, f"{adapter.id}/{name}") if keys else None
            if copy:
                reason = duplicados.reason_for(*copy)
            if raw is None:
                missing += 1
            elif reason:
                discarded += 1
                _write_json(f"{pre}descartes/{batch}/{adapter.id}-{name}.json",
                            {"reason": reason, "title": raw.get("title"), "url": raw.get("url")})
            else:
                final, doubts = build(raw, {"id": adapter.id, "name": adapter.name,
                                            "license": adapter.license,
                                            "language": adapter.language}, batch, settings,
                                      retry=retry_doubt, corrections=corrections)
                final["harvest"]["extraction_mode"] = mode
                _write_json(f"{pre}bandeja/{batch}/{adapter.id}/{name}.json", final)
                retried += final["harvest"]["lines"].get("repaso", 0)
                if doubts:
                    doubts_total += len(doubts)
                    _write_json(f"{pre}dudas/{batch}/{adapter.id}-{name}.json",
                                {"recipe": f"{pre}bandeja/{batch}/{adapter.id}/{name}.json",
                                 "title": final["recipe"]["title"], "lines": doubts})
                written.append(name)
                index.add(keys, f"{adapter.id}/{name}")
                index.save()
            state["pending"].remove(item)
            state["done"].append(item)
            estado.save(state)  # save after every recipe: a crash loses nothing
    except FetchFailed as exc:
        estado.pause(state, str(exc))
        log.write(f"{stamp} {adapter.id} PAUSED after {len(written)} recipes: {exc}\n")
        return {"source": adapter.id, "status": "paused-now", "written": len(written)}
    fraction = estado.sample_fraction(state)
    sample = pick_sample(written, f"{batch}-{adapter.id}", fraction)
    state["batches"] = state.get("batches", 0) + (1 if written else 0)
    if not state["pending"] and state["done"]:
        state["archive_complete"] = True  # from now on only new recipes are fetched
    estado.save(state)
    with safe_open(f"{pre}logs/muestra-{batch}-{adapter.id}.txt", "w") as f:
        f.write(f"Muestra {int(fraction * 100)} % de {len(written)} recetas:\n")
        f.writelines(f"{pre}bandeja/{batch}/{adapter.id}/{n}.json\n" for n in sample)
    stamp = datetime.datetime.now().isoformat(timespec="seconds")
    log.write(f"{stamp} {adapter.id} batch {batch}: {len(written)} recipes, {doubts_total} doubtful "
              f"lines ({retried} more resolved by the second look), {missing} without recipe data, {discarded} articles set aside, "
              f"{boxed} in the section box, {len(state['pending'])} pending, "
              f"sample {len(sample)} at {int(fraction * 100)} %\n")
    return {"source": adapter.id, "status": "ok", "written": len(written), "doubts": doubts_total,
            "resolved_by_retry": retried, "articles_set_aside": discarded, "section_box": boxed}


def main(argv=None):
    parser = argparse.ArgumentParser(description="KitchenBase harvest run")
    parser.add_argument("--max", type=int, default=None, help="recipes per source in this batch")
    parser.add_argument("--fuente", choices=sorted(ADAPTERS), action="append",
                        help="only this source (repeatable); default: every approved source")
    parser.add_argument("--sin-memoria", action="store_true",
                        help="ask the models again instead of reusing saved answers (D-070)")
    parser.add_argument("--modo", choices=modos.MODES,
                        help="extraction mode for this run (D-071); default: per source in "
                             "config/settings.json, else 'actual'")
    args = parser.parse_args(argv)
    memoria.set_enabled(not args.sin_memoria)
    enter_root()
    settings = load_settings()
    size = requested_size(args.max, settings)
    batch = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    stamp = datetime.datetime.now().isoformat(timespec="seconds")
    configs = load_sources()
    chosen = args.fuente or list(ADAPTERS)
    results = []
    with safe_open("logs/ejecuciones.log", "a") as log:
        if not settings.get("allowed_domains"):
            log.write(f"{stamp} batch {batch} skipped: no approved sources in config/settings.json\n")
            return 0
        try:
            per_source = {sid: modos.mode_settings(settings, modos.mode_for(sid, settings, args.modo))
                          for sid in chosen}
            for mode in sorted({m["extraction_mode"] for m in per_source.values()}):
                check_models(modos.mode_settings(settings, mode))
        except (ModelCheckError, modos.ModeError) as exc:
            log.write(f"{stamp} batch {batch} stopped: {exc}\n")
            print(f"Stopped: {exc}")
            return 1
        for source_id in chosen:
            adapter = ADAPTERS[source_id](configs.get(source_id))
            client = Client(settings, pause_seconds=adapter.pause_seconds)
            results.append(run_source(adapter, client, per_source[source_id], size, batch, log))
    print(json.dumps({"batch": batch, "results": results}, ensure_ascii=False, indent=1))
    return 0 if all(r["status"] != "paused-now" for r in results) else 3


if __name__ == "__main__":
    raise SystemExit(main())
