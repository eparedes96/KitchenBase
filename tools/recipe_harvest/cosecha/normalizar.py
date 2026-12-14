"""Stage 2 of the staged harvest (D-070): one common text clean-up for every source.

The stored text keeps its accents and its case: only invisible or broken characters are
put right. A separate flat() copy (no accents, lowercase, single spaces) is only for
comparing and searching, never stored as the recipe text (Enrique, 2026-12-14).

normalize(text) is idempotent: running it twice gives the same text, so lines that were
already clean do not change and reviewed answers keep matching their lines.
"""
import html
import re
import unicodedata

# cookpad rows were stored as UTF-8 read as Windows-1252 ("limÃ³n", "ajÃ\xad").
MOJIBAKE = re.compile("[ÂÃâð][\u0080-¿Œ-™]")
# zero-width characters, soft hyphen, byte-order mark: invisible, never meaningful here
INVISIBLE = re.compile("[​‌‍⁠­﻿]")
# no-break, thin, figure and other exotic spaces become a plain space
ODD_SPACE = re.compile("[  -   　\t\r\n\f\v]")
# "1⁄2" (fraction slash) is the same as "1/2"; the non-breaking hyphen and the figure dash
# are the same as "-" ("2‑3 dientes"). En and em dashes stay: prose uses them.
FRACTION_SLASH = "⁄"
HYPHENS = re.compile("[‐‑‒]")
# list marks at the start of an item: "• 2 huevos", "- 1 cebolla", "* sal"
BULLET = re.compile(r"^\s*(?:[•·▪◦●○■□➢►✓✔]|[-*](?=\s))\s*")


def fix_mojibake(text):
    """Undo UTF-8 read as Windows-1252. Text that does not decode cleanly is left as it was."""
    if not text or not MOJIBAKE.search(text):
        return text
    raw = bytearray()
    for ch in text:
        if ord(ch) < 256:
            raw.append(ord(ch))
        else:
            try:
                raw.extend(ch.encode("cp1252"))
            except UnicodeEncodeError:
                return text
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return text


def normalize(text, keep_lines=False):
    """The cleaned text, accents and case kept. None stays None.
    keep_lines=True keeps line breaks (a glued block whose lines still mean something)."""
    if text is None:
        return None
    text = str(text)
    for _ in range(2):  # "&amp;amp;" was escaped twice by some sites
        unescaped = html.unescape(text)
        if unescaped == text:
            break
        text = unescaped
    text = fix_mojibake(text)
    text = unicodedata.normalize("NFC", text)
    text = INVISIBLE.sub("", text)
    text = text.replace(FRACTION_SLASH, "/")
    text = HYPHENS.sub("-", text)
    if keep_lines:
        lines = [" ".join(ODD_SPACE.sub(" ", l).split()) for l in text.split("\n")]
        return "\n".join(l for l in lines if l)
    return " ".join(ODD_SPACE.sub(" ", text).split())


def normalize_item(text):
    """One list item (an ingredient or a step): normalize() plus no leading list mark."""
    text = normalize(text)
    return BULLET.sub("", text).strip() if text else text


def flat(text):
    """Comparison copy only: no accents, lowercase, single spaces. Never stored."""
    if text is None:
        return ""
    text = unicodedata.normalize("NFKD", normalize(text).lower())
    return " ".join("".join(c for c in text if not unicodedata.combining(c)).split())


TEXT_FIELDS = ("title", "author", "servings_raw", "time_raw", "difficulty_raw", "cuisine")
BLOCK_FIELDS = ("ingredients_text", "steps_text")


def normalize_raw(raw):
    """Return (raw copy with every text field normalized, number of fields changed)."""
    out, changed = dict(raw), 0
    for key in TEXT_FIELDS + BLOCK_FIELDS:
        if isinstance(raw.get(key), str):
            out[key] = normalize(raw[key], keep_lines=key in BLOCK_FIELDS)
            changed += out[key] != raw[key]
    for key in ("ingredients", "steps", "tags"):
        items = raw.get(key)
        if isinstance(items, list):
            new = [normalize_item(i) if isinstance(i, str) else i for i in items]
            new = [i for i in new if i]
            changed += sum(1 for a, b in zip(items, new) if a != b) + abs(len(items) - len(new))
            out[key] = new
    return out, changed
