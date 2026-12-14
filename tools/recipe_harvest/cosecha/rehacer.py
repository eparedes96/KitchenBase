"""Rebuild a finished batch with the current code, offline, from what entrada/ stores.

Usage, from the harvest folder:
    python -m cosecha.rehacer 20261204-125117
    python -m cosecha.rehacer 20261204-125117 --sin-memoria   # ask the models again
    python -m cosecha.rehacer 20261211-093250 --modo jueces   # a batch made in another mode (D-071)

Used when a fix lands after a batch was made (audit 2026-12-04: "medio/media" amounts
lost in the first batch). Nothing is downloaded: every recipe is rebuilt from its stored
original. The old bandeja/, dudas/ and descartes/ folders of that batch are moved, not
deleted, to archivo/<batch>-<time>/ so the before and after can be compared. The source
notebooks are not touched: the recipes stay "done".
"""
import datetime
import json
import os
import re
import sys

from .adaptadores import ADAPTERS
from .articulos import article_reason
from .ejecutar import _write_json, load_sources
from .formato import build
from .repaso import retry_doubt
from . import etapas, memoria, modos, revision, secciones
from .troceo import parse_line
from .guard import enter_root, load_settings, safe_open, safe_path
from .modelos import check_models

BATCH_ID = re.compile(r"^\d{8}-\d{6}$")
FOLDERS = ("bandeja", "dudas", "descartes", "cajon", "etapas")


def batch_items(batch, pre=""):
    """(source, item) pairs that the batch produced, from bandeja/ and descartes/."""
    items = []
    tray = safe_path(f"{pre}bandeja/{batch}")
    if tray.exists():
        for source_dir in sorted(p for p in tray.iterdir() if p.is_dir()):
            items += [(source_dir.name, f.stem) for f in sorted(source_dir.glob("*.json"))]
    for folder in ("descartes", "cajon"):  # cajon/: the section box (D-070)
        aside = safe_path(f"{pre}{folder}/{batch}")
        if aside.exists():
            for f in sorted(aside.glob("*.json")):
                source = next((s for s in sorted(ADAPTERS, key=len, reverse=True)
                               if f.stem.startswith(s + "-")), None)
                if source:
                    items.append((source, f.stem[len(source) + 1:]))
    return items


def archive(batch, pre=""):
    stamp = datetime.datetime.now().strftime("%H%M%S")
    target = f"{pre}archivo/{batch}-{stamp}"
    for folder in FOLDERS:
        old = safe_path(f"{pre}{folder}/{batch}")
        if old.exists():
            new = safe_path(f"{target}/{folder}")
            new.parent.mkdir(parents=True, exist_ok=True)
            safe_path(new.parent)
            os.replace(old, new)
    return target


def rebuild(batch, settings, line_parser=parse_line, retry=None, corrections=None, answers=None):
    pre = modos.prefix(settings.get("extraction_mode", modos.DEFAULT_MODE))
    items = batch_items(batch, pre)
    if not items:
        raise SystemExit(f"Batch {batch} has no recipes in {pre}bandeja/ or {pre}descartes/")
    configs = load_sources()
    adapters = {s: ADAPTERS[s](configs.get(s)) for s in {s for s, _ in items}}
    for adapter in adapters.values():
        if hasattr(adapter, "_load"):
            adapter._load(None)  # needs the CSV already on disk; never downloads here
    archived = archive(batch, pre)
    summary = {}
    for source, item in items:
        with safe_open(f"entrada/{source}/{item}.json") as f:
            original = json.load(f)
        adapter = adapters[source]
        raw = adapter.to_raw(original, item)
        counts = summary.setdefault(source, {"recipes": 0, "doubt_lines": 0, "articles": 0, "empty": 0})
        if raw is None:
            counts["empty"] += 1
            continue
        staged = etapas.prepare(raw, source, settings, answers=answers)  # D-070
        _write_json(f"{pre}etapas/{batch}/{source}/{item}.json", staged["record"])
        if staged["status"] == "cajon":
            counts["section_box"] = counts.get("section_box", 0) + 1
            _write_json(f"{pre}cajon/{batch}/{source}-{item}.json", etapas.cajon_entry(staged, source, item))
            continue
        raw = staged["raw"]
        reason = article_reason(raw)
        if reason:
            counts["articles"] += 1
        else:
            reason = revision.discard_reason(corrections, source, raw.get("title"))
            if reason:
                counts["discarded_by_review"] = counts.get("discarded_by_review", 0) + 1
        if reason:
            _write_json(f"{pre}descartes/{batch}/{source}-{item}.json",
                        {"reason": reason, "title": raw.get("title"), "url": raw.get("url")})
            continue
        final, doubts = build(raw, {"id": source, "name": adapter.name, "license": adapter.license,
                                    "language": adapter.language}, batch, settings,
                              line_parser=line_parser, retry=retry, corrections=corrections)
        final["harvest"]["extraction_mode"] = settings.get("extraction_mode", modos.DEFAULT_MODE)
        final["harvest"]["rebuilt_at"] = datetime.datetime.now().isoformat(timespec="seconds")
        _write_json(f"{pre}bandeja/{batch}/{source}/{item}.json", final)
        counts["recipes"] += 1
        counts["resolved_by_pattern"] = (counts.get("resolved_by_pattern", 0)
                                         + final["harvest"]["lines"].get("patron", 0))
        if retry is not None:
            counts["resolved_by_retry"] = (counts.get("resolved_by_retry", 0)
                                           + final["harvest"]["lines"].get("repaso", 0))
        if corrections:
            counts["resolved_by_claude"] = (counts.get("resolved_by_claude", 0)
                                            + final["harvest"]["lines"].get("claude", 0))
            counts["manual_review"] = (counts.get("manual_review", 0)
                                       + sum(1 for d in doubts if d.get("manual_review")))
        if doubts:
            counts["doubt_lines"] += len(doubts)
            _write_json(f"{pre}dudas/{batch}/{source}-{item}.json",
                        {"recipe": f"{pre}bandeja/{batch}/{source}/{item}.json",
                         "title": final["recipe"]["title"], "lines": doubts})
    return archived, summary


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    if "--sin-memoria" in args:  # ask the models again instead of reusing saved answers
        args.remove("--sin-memoria")
        memoria.set_enabled(False)
    mode = modos.DEFAULT_MODE
    if "--modo" in args:  # rebuild the batch of another extraction mode (D-071)
        k = args.index("--modo")
        mode = args[k + 1] if k + 1 < len(args) else ""
        del args[k:k + 2]
    if len(args) != 1 or not BATCH_ID.match(args[0]) or mode not in modos.MODES:
        print(__doc__)
        return 2
    enter_root()
    settings = modos.mode_settings(load_settings(), mode)
    check_models(settings)
    archived, summary = rebuild(args[0], settings, retry=retry_doubt, corrections=revision.load(),
                                answers=secciones.load_answers())
    summary["model_answers"] = dict(memoria.stats)
    stamp = datetime.datetime.now().isoformat(timespec="seconds")
    with safe_open("logs/ejecuciones.log", "a") as log:
        log.write(f"{stamp} batch {args[0]} rebuilt offline; old files in {archived}; "
                  f"{json.dumps(summary, ensure_ascii=False)}\n")
    print(json.dumps({"batch": args[0], "archived": archived, "summary": summary},
                     ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
