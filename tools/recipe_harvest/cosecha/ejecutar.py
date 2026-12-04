"""Entry point for the weekly scheduled run.

For now it only checks the guard and writes a log line: no source is approved yet,
so nothing is downloaded. Sources are added in config/settings.json once approved.
"""
import datetime

from .guard import enter_root, load_settings, safe_open


def main():
    enter_root()
    settings = load_settings()
    stamp = datetime.datetime.now().isoformat(timespec="seconds")
    domains = settings.get("allowed_domains", [])
    with safe_open("logs/ejecuciones.log", "a") as log:
        if not domains:
            log.write(f"{stamp} run skipped: no approved sources in config/settings.json\n")
            return
        log.write(f"{stamp} run started for: {', '.join(domains)} (harvest not implemented yet)\n")


if __name__ == "__main__":
    main()
