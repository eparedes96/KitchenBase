"""Reviewed answers for doubtful lines (D-057, Enrique 2026-12-09).

Doubts that neither the rules nor the local model resolve are reviewed by Claude against
the original recipe. Each answer is stored in revision/correcciones.json, which lives in the
repository (so every answer is versioned and can be checked) and is applied by build() on
every run and rebuild. A doubt without a certain answer is marked for Enrique's manual review.

One entry per line:
  {"source": "themealdb", "title": "Recipe title", "raw_text": "the line as written",
   "action": "fix" | "drop" | "manual",
   "items": [{"quantity": 2, "unit": "unidad", "name": "zanahoria", "note": null,
              "optional": false}],          # fix only; two items split a line
   "reason": "why, in Spanish"}
  - fix: the line becomes these items (parsed_by "claude").
  - drop: the line is not an ingredient (a loose fragment, a heading) and is removed.
  - manual: no certain answer; the doubt stays, marked for Enrique.
A recipe-level doubt (steps that do not match the list) has "raw_text": null and
"problem": the start of the problem text; its actions are "ok" (checked, the recipe is
fine), "manual", or "discard" (the recipe is not usable and leaves the harvest: it goes to
descartes/ with the reason, D-058).
Two additions for Enrique's own review (D-077):
  - "force": true on a line entry (fix or drop) applies it even when the line was not a doubt,
    for a line that parsed fine but that Enrique corrected in the review screen. Entries
    without "force" keep applying only to doubtful lines.
  - a recipe-level entry with action "steps" and "steps": [text, ...] replaces the recipe's
    steps with that list (renumbered). Its "problem" is only a label.
Optional "by": who decided ("claude" by default, "enrique" for his answers from the review
screen); it is kept in resolution.reviewed.by.
"""
import json

from .guard import safe_open
from .normalizar import normalize_item
from .pinche import UNITS


def key(source_id, title, raw_text):
    """Index key of an answer. Title and line go through the common clean-up (D-070), so an
    answer written before the clean-up still matches its line after it."""
    return (source_id, normalize_item(title), None if raw_text is None else normalize_item(raw_text))


def answered_lines(corrections, source_id, title):
    """The lines of one recipe that already have a reviewed answer (cleaned-up text)."""
    head = key(source_id, title, None)[:2]
    return {k[2] for k in (corrections or {}) if k[:2] == head}

PATH = "revision/correcciones.json"
LINE_ACTIONS = ("fix", "drop", "manual")
RECIPE_ACTIONS = ("ok", "manual", "discard", "steps")


def check_entry(entry):
    """Return a list of problems with one correction entry; empty means it can be used."""
    problems = []
    for key in ("source", "title", "action", "reason"):
        if not entry.get(key):
            problems.append(f"missing {key}")
    line = entry.get("raw_text") is not None
    if line and entry.get("action") not in LINE_ACTIONS:
        problems.append("bad action for a line")
    if not line and (entry.get("action") not in RECIPE_ACTIONS or not entry.get("problem")):
        problems.append("bad recipe-level entry")
    if entry.get("action") == "steps":
        steps = entry.get("steps")
        if not isinstance(steps, list) or not steps or not all(isinstance(t, str) and t.strip() for t in steps):
            problems.append("steps must be a non-empty list of texts")
    if entry.get("force") and not (line and entry.get("action") in ("fix", "drop")):
        problems.append("force only goes with a line fix or drop")
    if entry.get("action") == "fix":
        items = entry.get("items") or []
        if not items:
            problems.append("fix without items")
        for item in items:
            q, u = item.get("quantity"), item.get("unit")
            if (q is None) != (u is None):
                problems.append("quantity and unit must both be set or both empty")
            if u is not None and u not in UNITS:
                problems.append(f"unknown unit {u}")
            if q is not None and (not isinstance(q, (int, float)) or q <= 0):
                problems.append("bad quantity")
            if not (item.get("name") or "").strip():
                problems.append("missing name")
    return problems


def load():
    """Corrections indexed by (source, title, raw_text); raw_text None for recipe level."""
    try:
        with safe_open(PATH) as f:
            entries = json.load(f)
    except FileNotFoundError:
        return {}
    index = {}
    for entry in entries:
        bad = check_entry(entry)
        if bad:
            raise ValueError(f"Bad correction {entry.get('title')!r} {entry.get('raw_text')!r}: {bad}")
        index.setdefault(key(entry["source"], entry["title"], entry.get("raw_text")), []).append(entry)
    return index


def discard_reason(corrections, source_id, title):
    """The reason when a reviewed answer takes the whole recipe out of the harvest, else None."""
    for entry in (corrections or {}).get(key(source_id, title, None), []):
        if entry["action"] == "discard":
            return f"revisión ({entry.get('by', 'claude')}): {entry['reason']}"
    return None


def _recipe_entry(corrections, source_id, title, problem):
    for entry in corrections.get(key(source_id, title, None), []):
        if problem.startswith(entry["problem"]):
            return entry
    return None


def _pieces(entry, item):
    """The ingredient lines an answer produces for one line (empty list = the line is dropped)."""
    new_items = []
    for fix in entry.get("items") or []:
        new_items.append({
            **item,
            "quantity": None if fix.get("quantity") is None else float(fix["quantity"]),
            "unit": fix.get("unit"), "name": fix["name"],
            "optional": bool(fix.get("optional", False)),
            "resolution": {**item["resolution"], "status": "ok", "notes": fix.get("note"),
                           "parsed_by": "claude",
                           "reviewed": {"by": entry.get("by", "claude"),
                                        "reason": entry["reason"]}},
        })
    return new_items


def apply(final, doubts, corrections, source_id):
    """Apply reviewed answers to one built recipe. Returns (final, doubts)."""
    if not corrections:
        return final, doubts
    title = final["recipe"]["title"]
    counts = final["harvest"]["lines"]
    by_order = {i["sort_order"]: i for i in final["ingredients"]}
    replace, kept, applied = {}, [], 0
    steps_done = False
    for entry in corrections.get(key(source_id, title, None), []):
        if entry["action"] == "steps":  # Enrique's reviewed steps replace the harvested ones (D-077)
            final["steps"] = [{"step_number": n, "instruction": t.strip(), "rewritten": False}
                              for n, t in enumerate(entry["steps"], start=1)]
            steps_done = True
            break
    for doubt in doubts:
        if doubt.get("raw_text") is None:
            entry = _recipe_entry(corrections, source_id, title, doubt["problems"][0])
            if entry and entry["action"] == "ok":
                applied += 1
                continue
            if entry:
                doubt["manual_review"] = True
            kept.append(doubt)
            continue
        entries = corrections.get(key(source_id, title, doubt["raw_text"]), [])
        entry = entries[0] if entries else None
        item = by_order.get(doubt["sort_order"])
        if entry is None or item is None:
            kept.append(doubt)
            continue
        if entry["action"] == "manual":
            doubt["manual_review"] = True
            item["resolution"]["manual_review"] = True
            kept.append(doubt)
            continue
        replace[doubt["sort_order"]] = _pieces(entry, item)  # empty list = drop
        counts["dudas"] -= 1
        counts["claude"] = counts.get("claude", 0) + 1
        applied += 1
    # D-077: lines that parsed fine but that Enrique corrected ("force") are replaced too
    doubtful = {d.get("sort_order") for d in doubts if d.get("raw_text") is not None}
    for item in final["ingredients"]:
        if item["sort_order"] in doubtful:
            continue
        for entry in corrections.get(key(source_id, title, item["raw_text"]), []):
            if entry.get("force") and entry["action"] in ("fix", "drop"):
                before = item["resolution"].get("parsed_by")
                if before in counts and counts[before]:
                    counts[before] -= 1
                counts["claude"] = counts.get("claude", 0) + 1
                replace[item["sort_order"]] = _pieces(entry, item)
                applied += 1
                break
    if not applied and not steps_done:
        return final, doubts
    rebuilt, new_order = [], {}
    for item in final["ingredients"]:
        old = item["sort_order"]
        for piece in replace.get(old, [item]):
            new_order.setdefault(old, len(rebuilt) + 1)
            rebuilt.append({**piece, "sort_order": len(rebuilt) + 1})
    for doubt in kept:
        if doubt.get("sort_order") is not None:
            doubt["sort_order"] = new_order.get(doubt["sort_order"], doubt["sort_order"])
    final["ingredients"] = rebuilt
    flags = final["quality"]["flags"]
    if "reviewed_by_claude" not in flags:
        flags.append("reviewed_by_claude")
    if not kept and "has_doubts" in flags:
        flags.remove("has_doubts")
    if any(d.get("manual_review") for d in kept) and "manual_review" not in flags:
        flags.append("manual_review")
    return final, kept
