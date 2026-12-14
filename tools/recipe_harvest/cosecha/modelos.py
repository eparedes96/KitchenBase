"""Check that Ollama is awake and that the models are the exact pinned versions.

A run must stop (not guess) when Ollama is down or a model changed under the same name:
a new version needs the exam again before it is trusted.

Pin the current versions after a passing exam:
    python -m cosecha.modelos --fijar
"""
import json
import sys
import urllib.request

from .guard import check_url, enter_root, load_settings, safe_open


class ModelCheckError(RuntimeError):
    """Ollama is unreachable, a model is missing, or its version is not the pinned one."""


def installed_digests(settings):
    url = check_url(settings["ollama_url"].rstrip("/") + "/api/tags", settings)
    try:
        with urllib.request.urlopen(url, timeout=10) as resp:
            data = json.loads(resp.read())
    except Exception as exc:
        raise ModelCheckError(f"Ollama is not answering at {settings['ollama_url']}: {exc}")
    return {m["name"]: m.get("digest") for m in data.get("models", [])}


def required_models(settings):
    return [m for m in (settings.get("model"), settings.get("second_model"),
                        settings.get("judge_model")) if m]


def check_models(settings=None):
    settings = settings or load_settings()
    installed = installed_digests(settings)
    pinned = settings.get("model_digests", {})
    for name in required_models(settings):
        if name not in installed:
            raise ModelCheckError(f"Model not installed: {name}")
        if name not in pinned:
            raise ModelCheckError(f"Model not pinned yet: {name} (run the exam, then --fijar)")
        if installed[name] != pinned[name]:
            raise ModelCheckError(f"Model {name} changed since it was pinned: run the exam again")
    return True


def pin_models():
    enter_root()
    settings = load_settings()
    installed = installed_digests(settings)
    settings["model_digests"] = {n: installed[n] for n in required_models(settings) if n in installed}
    with safe_open("config/settings.json", "w") as f:
        json.dump(settings, f, indent=2, ensure_ascii=False)
        f.write("\n")
    print("Pinned:", settings["model_digests"])


if __name__ == "__main__":
    if "--fijar" in sys.argv:
        pin_models()
    else:
        enter_root()
        check_models()
        print("OK: Ollama answers and the models match the pinned versions.")
