import html
import re


class Adapter:
    id = ""
    name = ""
    language = None
    pause_seconds = None  # None = settings.request_pause_seconds

    def __init__(self, source_config):
        self.config = source_config or {}

    @property
    def license(self):
        return self.config.get("license")

    def discover(self, client):
        raise NotImplementedError

    def fetch(self, client, item_id):
        raise NotImplementedError

    def still_offered(self, item_id):
        """False for an item still waiting in the notebook that must no longer be fetched."""
        return True


def clean(text):
    """Unescape HTML entities and squeeze spaces; None stays None."""
    if text is None:
        return None
    return " ".join(html.unescape(str(text)).split())


def safe_item_name(item_id):
    """File-name-safe version of an item id (letters, digits, - and _)."""
    return re.sub(r"[^A-Za-z0-9_-]+", "_", str(item_id)).strip("_")[:120] or "item"
