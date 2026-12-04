"""On-demand harvest run (no automatic schedule).

Usage, from the harvest folder:  python -m cosecha.ejecutar [--max N]
N is capped by config/settings.json -> max_recipes_per_run (30).

Steps of a run: guard + settings -> check Ollama and pinned models (stop if not OK)
-> download and parse up to N recipes from approved sources -> write the batch to
bandeja/<batch>/, doubts to dudas/<batch>/, and a 10 % sample list to logs/.
Downloading is not implemented yet and the source list is empty, so today a run only
checks everything and logs that it was skipped.
"""
import argparse
import datetime

from .guard import enter_root, load_settings, safe_open
from .modelos import ModelCheckError, check_models


def requested_size(asked, settings):
    cap = int(settings.get("max_recipes_per_run", 30))
    return cap if asked is None else max(0, min(int(asked), cap))


def main(argv=None):
    parser = argparse.ArgumentParser(description="KitchenBase on-demand harvest")
    parser.add_argument("--max", type=int, default=None, help="recipes in this batch")
    args = parser.parse_args(argv)
    enter_root()
    settings = load_settings()
    now = datetime.datetime.now()
    batch = now.strftime("%Y%m%d-%H%M%S")
    size = requested_size(args.max, settings)
    with safe_open("logs/ejecuciones.log", "a") as log:
        stamp = now.isoformat(timespec="seconds")
        domains = settings.get("allowed_domains", [])
        if not domains:
            log.write(f"{stamp} batch {batch} skipped: no approved sources in config/settings.json\n")
            return 0
        try:
            check_models(settings)
        except ModelCheckError as exc:
            log.write(f"{stamp} batch {batch} stopped: {exc}\n")
            print(f"Stopped: {exc}")
            return 1
        log.write(f"{stamp} batch {batch} started: up to {size} recipes from {', '.join(domains)} "
                  f"(download not implemented yet)\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
