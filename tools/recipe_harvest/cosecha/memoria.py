"""Saved model answers (D-070, Enrique 2026-12-14: "guardar cada etapa, con una huella").

The local models do not always repeat themselves, even at temperature 0: a rebuild could
push a line that was read well back into doubts. So every model answer is saved under a
fingerprint of exactly what produced it:

    model name + the model's pinned version (digest) + the full question (prompt)
    + the answer form (schema) + the options

If any of those change, the fingerprint changes and the model is asked again. If none
change, the saved answer is reused, so a rebuild after a rule change gives the same model
readings as before and only the cheap rule stages run again. Rules are not saved: they
are exact and take milliseconds.

Files: memoria/modelo/<first two letters>/<fingerprint>.json. Failed calls are never saved.
Delete the memoria/ folder (or run with --sin-memoria) to ask every question again.
"""
import hashlib
import json

from .guard import safe_open, safe_path

FOLDER = "memoria/modelo"
_enabled = True
stats = {"reused": 0, "asked": 0}


def set_enabled(value):
    global _enabled
    _enabled = bool(value)


def enabled():
    return _enabled


def fingerprint(body, settings):
    model = body.get("model")
    digest = (settings or {}).get("model_digests", {}).get(model)
    key = {"model": model, "digest": digest, "messages": body.get("messages"),
           "format": body.get("format"), "options": body.get("options"), "think": body.get("think")}
    text = json.dumps(key, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _path(key):
    return f"{FOLDER}/{key[:2]}/{key}.json"


def recall(key):
    """The saved answer, or None."""
    if not _enabled:
        return None
    path = _path(key)
    if not safe_path(path).exists():
        return None
    try:
        with safe_open(path, encoding="utf-8") as f:
            return json.load(f)["answer"]
    except (OSError, ValueError, KeyError):
        return None  # a damaged file is ignored and the model is asked again


def keep(key, body, answer):
    if not _enabled:
        return
    record = {"model": body.get("model"), "question": body["messages"][-1]["content"][-2000:],
              "answer": answer}
    path = _path(key)
    tmp = path + ".part"
    with safe_open(tmp, "w", encoding="utf-8") as f:
        json.dump(record, f, ensure_ascii=False)
    safe_path(tmp).replace(safe_path(path))  # atomic: a cut never leaves half a file
