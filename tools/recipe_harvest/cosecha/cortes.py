"""Cuts of glued text as data (D-072, D-073): the common language of the example bank, the exam and
the review screen.

A model that "marks cuts" never writes text. For a glued text, the words come from
secciones.tokenize (ingredients) or secciones.tokenize_spaces (steps); the model answers, for
each word, "a new item starts here" or not. So an example is: the words + the set of word
numbers where an item starts. Everything here is plain functions without files or models, so it
can be tested without the PC.

Rule to join pieces back (the same one the review screen applies): whitespace and "-" are
ignored; for steps a bare step number ("1", "2.") at the start of a piece may be missing. Any
other difference means the pieces are not pure cuts of the text.
"""
import re

from . import secciones

PARTS = ("ingredients", "steps")
NUMBER_WORD = re.compile(r"^\d{1,2}[.)-]?$")
IGNORED = re.compile(r"[\s\-]+")


def squeeze(text):
    """Text without whitespace and list dashes: what has to match letter by letter."""
    return IGNORED.sub("", text or "")


def work_text(text, part):
    """The text exactly as the cutter sees it: for ingredients without the "Ingredientes"
    label and without recetas.com's spaced duplicate copy."""
    if part == "ingredients":
        return secciones.drop_duplicate_copy(secciones.strip_label(text))[0].strip()
    return (text or "").strip()


def words_of(text, part):
    """[(word, glued)] of the work text; glued is False, True or "soft" (see secciones)."""
    return secciones.tokenize(text) if part == "ingredients" else secciones.tokenize_spaces(text)


def starts_from_pieces(tokens, items, part):
    """Word numbers where each piece starts, or None when the pieces are not pure cuts of the
    words (something added, lost or changed). Steps may drop a bare step number."""
    starts, pos = [], 0
    for item in items:
        want = squeeze(item)
        if not want:
            return None
        begin, got = pos, ""
        if part == "steps" and pos < len(tokens) and NUMBER_WORD.match(tokens[pos][0]) \
                and not want.startswith(squeeze(tokens[pos][0])):
            pos += 1  # the step number is left out of the piece
        while pos < len(tokens) and len(got) < len(want):
            got += squeeze(tokens[pos][0])
            pos += 1
        if got != want:
            return None
        starts.append(begin)
    if pos != len(tokens):
        return None
    return starts


def joins_back(text, items, part):
    return starts_from_pieces(words_of(work_text(text, part), part), items, part) is not None


SENTENCE_END = re.compile(r"(?<=[.!?])\s+(?=[¿¡A-ZÁÉÍÓÚÑ0-9])")


def sentence_pieces(text):
    """One piece per sentence: a cut after ., ! or ? followed by a capital (or a digit). Used for
    recetas.com steps, which arrive unnumbered (Enrique, 2026-12-14: "hay que dividir los pasos").
    Only spaces are cut, so the pieces still join back to the text."""
    return [p for p in SENTENCE_END.split((text or "").strip()) if p]


def pieces_from_starts(tokens, starts):
    return secciones.pieces(tokens, starts)


def example(text, items, part, *, ident, source, origin, license, source_url=None, derived_from=None,
            exam=False, extra=None):
    """A labelled example: words, glue marks and the cuts. None when the items do not join back."""
    work = work_text(text, part)
    tokens = words_of(work, part)
    starts = starts_from_pieces(tokens, items, part)
    if starts is None:
        return None
    out = {
        "id": ident, "fuente": source, "parte": part, "origen": origin, "licencia": license,
        "fuente_url": source_url, "derivada_de": derived_from, "examen": exam,
        "texto": work,
        "palabras": [w for w, _ in tokens],
        "pegado": [g for _, g in tokens],
        "cortes": starts,
    }
    if extra:
        out.update(extra)
    return out


# --- scoring ---------------------------------------------------------------------------------

def score(predicted, gold, doubts=()):
    """Compare predicted cut word numbers with the confirmed ones.
    - wrong_cut: a cut where there should be none (breaks an item in two)
    - missed_cut: a cut that is missing (two items stay glued)
    Both are serious when the model did NOT flag the place as doubtful: a mistake in silence.
    doubts: word numbers the model itself marked as doubtful."""
    predicted, gold, doubts = set(predicted) | {0}, set(gold) | {0}, set(doubts)
    wrong, missed = sorted(predicted - gold), sorted(gold - predicted)
    return {
        "wrong_cuts": wrong, "missed_cuts": missed,
        "silent_wrong": [i for i in wrong if i not in doubts],
        "silent_missed": [i for i in missed if i not in doubts],
        "exact": not wrong and not missed,
        "cuts": len(gold) - 1,
    }


def summarise(results):
    """Totals over many scored recipes (a list of score() dicts, one per text)."""
    total = {"texts": len(results), "cuts": 0, "wrong_cuts": 0, "missed_cuts": 0,
             "silent_errors": 0, "texts_exact": 0, "texts_with_silent_error": 0}
    for r in results:
        total["cuts"] += r["cuts"]
        total["wrong_cuts"] += len(r["wrong_cuts"])
        total["missed_cuts"] += len(r["missed_cuts"])
        silent = len(r["silent_wrong"]) + len(r["silent_missed"])
        total["silent_errors"] += silent
        total["texts_exact"] += 1 if r["exact"] else 0
        total["texts_with_silent_error"] += 1 if silent else 0
    return total
