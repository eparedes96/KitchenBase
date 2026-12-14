"""Extraction modes (D-071, Enrique 2026-12-14).

Two ways to cut a glued recipe, chosen per source or per run:

  actual   rules + the two local Qwen models; any point where they do not agree goes to the
           section box (cajon/). No judge, no code evaluator.
  jueces   the same proposals, plus the code as evaluator (two controls: an item cannot end
           in "de", and cannot hold a second amount) and a judge model of another family
           (settings "judge_model", for example gemma4:12b) on the disputed points only.

Models never rewrite text in either mode; they only mark cuts. A third mode with a trained
model will be added here later.

The results of each mode are kept apart: "actual" writes where the harvest always wrote
(bandeja/, dudas/, descartes/, cajon/, etapas/, estado/); every other mode writes under
modos/<mode>/ with the same folder names and its own source notebooks. Each stored recipe
records the mode that made it in harvest.extraction_mode.

Which mode a source uses, first match wins:
  1. the run asks for it:  python -m cosecha.ejecutar --modo jueces
  2. config/settings.json  "extraction_modes": {"recetas-cocina": "jueces"}
  3. config/settings.json  "default_mode"
  4. "actual"
"""
import copy

MODES = ("actual", "jueces")
DEFAULT_MODE = "actual"


class ModeError(ValueError):
    """Unknown mode, or a mode whose model is not configured."""


def check_mode(mode):
    if mode not in MODES:
        raise ModeError(f"Unknown extraction mode {mode!r}; use one of {', '.join(MODES)}")
    return mode


def mode_for(source_id, settings, override=None):
    if override:
        return check_mode(override)
    chosen = (settings.get("extraction_modes") or {}).get(source_id) or settings.get("default_mode")
    return check_mode(chosen or DEFAULT_MODE)


def mode_settings(settings, mode):
    """The settings a mode works with: a copy, never the original."""
    check_mode(mode)
    out = copy.deepcopy(settings)
    out["extraction_mode"] = mode
    if mode == "actual":
        out.pop("judge_model", None)
        out["cut_evaluator"] = False
    else:
        if not out.get("judge_model"):
            raise ModeError("Mode 'jueces' needs \"judge_model\" in config/settings.json "
                            "(install it with Ollama, then run python -m cosecha.modelos --fijar)")
        out["cut_evaluator"] = True
    return out


def prefix(mode):
    """Folder prefix of a mode: '' for the original mode, 'modos/<mode>/' for the others."""
    return "" if check_mode(mode) == DEFAULT_MODE else f"modos/{mode}/"


def state_id(mode, source_id):
    """Name of the source notebook (estado/<name>.json)."""
    return source_id if check_mode(mode) == DEFAULT_MODE else f"{mode}__{source_id}"
