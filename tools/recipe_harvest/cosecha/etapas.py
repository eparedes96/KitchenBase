"""The staged harvest (D-070, Enrique 2026-12-14): the stages between a downloaded recipe
and formato.build(), each with its own record.

  1. download          adapters + red.py (unchanged); the original stays in entrada/
  2. normalize         normalizar.py: one common clean-up, accents and case kept
  3. sections          secciones.py: ingredients, headings, steps, noise; glued text is cut
                       by rules + both local models (which only MARK cuts), or goes to the
                       section box (cajon/)
  4. ingredient lines  formato.build() -> troceo/patrones/repaso/revision (unchanged ladder)
  5. steps             formato.build() step clean-up (unchanged); glued steps cut in stage 3
  6. whole recipe      formato.build() checks, licence and credit (unchanged)

Model answers are saved with a fingerprint (memoria.py), so a rebuild reuses them.

prepare(raw, source_id, settings) -> {"status": "ok" | "cajon", "raw": ready raw recipe,
"record": what each stage did, "reason": why the recipe is in the section box}.
"""
from . import normalizar, pinche, secciones


def prepare(raw, source_id, settings, asker=None, answers=None):
    asker = asker or pinche.ask
    answers = answers or {}
    item = str(raw.get("item_id"))
    record = {"stage_version": 1, "mode": settings.get("extraction_mode", "actual")}
    ready, changed = normalizar.normalize_raw(raw)
    record["normalize"] = {"fields_changed": changed}

    # title kept inside the steps (recetas.com rows have no title)
    if not ready.get("title") and ready.get("title_in_steps") and ready.get("steps_text"):
        title, rest, how = secciones.title_from_steps(ready["steps_text"], ready.get("url"))
        ready["title"], ready["steps_text"] = title, rest
        record["title"] = {"from": how, "title": title}
        if how == "url":
            ready.setdefault("extra_flags", []).append("title_from_url")

    # ingredients
    if ready.get("ingredients_text"):
        result = secciones.split_glued_ingredients(
            ready["ingredients_text"], settings, asker,
            answers.get((source_id, item, "ingredients")))
        record["ingredients"] = {k: v for k, v in result.items() if k != "groups"}
        if result["groups"] is None:
            return {"status": "cajon", "raw": ready, "record": record,
                    "reason": "ingredientes: " + "; ".join(result["problems"][-2:] or ["sin cortes seguros"])}
        ready["ingredient_groups"] = result["groups"]
        if result.get("duplicate_dropped"):
            ready.setdefault("extra_flags", []).append("duplicate_list_dropped")
    else:
        groups, headings, noise = secciones.group_list(ready.get("ingredients") or [])
        ready["ingredient_groups"] = groups
        record["ingredients"] = {"how": "source", "headings": headings, "noise_dropped": noise}
    ready["ingredients"] = [line for _, lines in ready["ingredient_groups"] for line in lines]

    # steps
    if ready.get("steps_text"):
        result = secciones.split_glued_steps(
            ready["steps_text"], settings, asker, answers.get((source_id, item, "steps")))
        record["steps"] = {k: v for k, v in result.items() if k != "steps"}
        if result["steps"] is None:
            return {"status": "cajon", "raw": ready, "record": record,
                    "reason": "pasos: " + "; ".join(result["problems"][-2:] or ["sin cortes seguros"])}
        ready["steps"] = result["steps"]
        if result.get("single_block"):
            ready.setdefault("extra_flags", []).append("steps_single_block")
    else:
        record["steps"] = {"how": "source"}
    for key in ("ingredients_text", "steps_text", "title_in_steps"):
        ready.pop(key, None)
    return {"status": "ok", "raw": ready, "record": record, "reason": None}


def cajon_entry(result, source_id, item):
    """What goes to cajon/<batch>/<source>-<item>.json: enough for Enrique to answer."""
    raw = result["raw"]
    return {"source": source_id, "item_id": str(item), "title": raw.get("title"),
            "url": raw.get("url"), "reason": result["reason"], "record": result["record"],
            "how_to_answer": "Add an entry to revision/secciones.json with the items in order, "
                             "as pure cuts of the original text (no word may change)."}
