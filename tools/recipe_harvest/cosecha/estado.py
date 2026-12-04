"""Per-source notebook: what was already downloaded, what is pending, and pauses.

estado/<source>.json keeps: done ids, pending queue, archive_complete flag, batches
counter (drives the review sample: 10 % for the first 10 batches, then 5 %), and a
pause with its reason. Only a person lifts a pause:
    python -m cosecha.estado reanudar <source>
    python -m cosecha.estado reiniciar-muestra <source>   # back to 10 % after a serious error
    python -m cosecha.estado ver <source>
"""
import datetime
import json
import os
import sys

from .guard import enter_root, safe_open, safe_path

FIRST_BATCHES_AT_10 = 10


def _path(source):
    if not source.replace("-", "").replace("_", "").isalnum():
        raise ValueError(f"Bad source id: {source}")
    return f"estado/{source}.json"


def load(source):
    if not safe_path(_path(source)).exists():
        return {"source": source, "done": [], "pending": [], "archive_complete": False,
                "batches": 0, "paused": None}
    with safe_open(_path(source)) as f:
        return json.load(f)


def save(state):
    """Write to a temporary file, then swap it in: a power cut or a OneDrive lock in the
    middle can never leave a half-written notebook."""
    final = _path(state["source"])
    with safe_open(final + ".tmp", "w") as f:
        json.dump(state, f, ensure_ascii=False, indent=1)
        f.write("\n")
        f.flush()
        os.fsync(f.fileno())
    os.replace(safe_path(final + ".tmp"), safe_path(final))


def pause(state, reason):
    state["paused"] = {"since": datetime.datetime.now().isoformat(timespec="seconds"),
                       "reason": reason}
    save(state)
    with safe_open(f"avisos/{datetime.date.today():%Y%m%d}-{state['source']}.txt", "a") as f:
        f.write(f"{state['paused']['since']} PAUSED {state['source']}: {reason}\n"
                f"Lift it with: python -m cosecha.estado reanudar {state['source']}\n")


def sample_fraction(state):
    return 0.10 if state.get("batches", 0) < FIRST_BATCHES_AT_10 else 0.05


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) != 2 or args[0] not in {"reanudar", "reiniciar-muestra", "ver"}:
        print(__doc__)
        return 2
    enter_root()
    state = load(args[1])
    if args[0] == "reanudar":
        state["paused"] = None
    elif args[0] == "reiniciar-muestra":
        state["batches"] = 0
    if args[0] != "ver":
        save(state)
    view = {k: v for k, v in state.items() if k not in {"done", "pending"}}
    view.update(done=len(state["done"]), pending=len(state["pending"]))
    print(json.dumps(view, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
