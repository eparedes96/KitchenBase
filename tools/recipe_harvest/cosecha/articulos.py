"""Spot pages that are articles, not recipes ("9 trucos para...", "en qué se diferencian").

Some sites attach a minimal recipe card to articles. Enrique (2026-12-04): only recipes
are wanted, so these are set aside in descartes/ (never deleted, for review) and not
turned into recipes.
"""
import re
import unicodedata

ARTICLE_TITLE = re.compile(
    r"\b\d+\s+(trucos|recetas|ideas|claves|consejos|errores|platos|formas|maneras|tips|recipes|ways)\b"
    r"|\ben que se diferencia|\btrucos\b|\bconsejos\b|\bguia\b|\bcomo elegir\b|\bdiferencias\b",
    re.I)


def _plain(text):
    text = unicodedata.normalize("NFKD", (text or "").lower())
    return "".join(c for c in text if not unicodedata.combining(c))


def article_reason(raw):
    """Return why this item is set aside (str), or None when it is a recipe to keep: an
    article, or a copy of a recipe that another source of ours harvests directly."""
    if raw.get("copy_of"):
        return f"copy of a {raw['copy_of']} recipe: harvested from that source instead"
    ingredients = raw.get("ingredients") or []
    steps = raw.get("steps") or []
    if len(ingredients) < 2:
        return f"only {len(ingredients)} ingredient(s)"
    if ARTICLE_TITLE.search(_plain(raw.get("title"))) and (len(ingredients) < 6 or len(steps) <= 1):
        return "article-like title with a minimal recipe card"
    return None
