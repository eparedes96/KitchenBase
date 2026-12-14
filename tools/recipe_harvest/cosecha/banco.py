"""Example bank for the cut-marking models (D-072, D-073): glued texts made on purpose.

Only two sites arrive glued and need a model: recetas.com and recetasgratis.net. Their texts are
imitated from recipes that already came well separated from other sources, so the right cuts
are known in advance. Nothing here trains anything.

How each site is imitated (from what the code and the dataset report already document; the
`fidelidad` command compares the imitation with the real glued texts on the PC before anyone
trusts it):
  recetas.com     items stuck together with no space ("caldoSal", "latte4 rodajas", "huevossal"),
                  sometimes separated by ".-", sometimes preceded by the spaced copy of the
                  list that lost words, and the label "Ingredientes". Steps numbered.
  recetasgratis   items separated by a single space; items with no amount are capitalised
                  ("1 kg. de tomate Aceite Sal"); some are left lowercase. Steps "1 ... 2 ...".

Every example keeps its licence and its origin (the licence of the recipe it was made from).
Fabricated examples never go in the exam.
"""
import hashlib
import json
import random
import re

from . import cortes

SITES = ("recetas.com", "recetasgratis")
DIGIT = re.compile(r"^[\d½¼¾⅓⅔⅛]")
NUMBERED = ("{n} ", "{n}. ", "{n}) ")


def _has_amount(item):
    return bool(DIGIT.match(item.strip()))


def _lower_first(item):
    return item[:1].lower() + item[1:]


def _upper_first(item):
    return item[:1].upper() + item[1:]


def glue_ingredients(site, items, rng):
    """(text, pieces) of an ingredient list glued the way the site does. pieces are the items as
    they appear inside the text (the right cuts)."""
    items = [i.strip().rstrip(".") for i in items if i and i.strip()]
    if site == "recetas.com":
        items = [i if _has_amount(i) or rng.random() < 0.5 else _lower_first(i) for i in items]
        style = rng.choices(["pegado", "punto-guion", "copia"], weights=[5, 2, 3])[0]
        if style == "punto-guion":
            pieces = [i + "." for i in items]
            sep = "-" if rng.random() < 0.5 else "- "
            text = sep.join(pieces)
        else:
            pieces = list(items)
            text = "".join(pieces)
            if style == "copia" and len(items) > 1:
                spaced = [items[0]] + [" ".join(i.split()[:-2]) if rng.random() < 0.25 and len(i.split()) > 3
                                       else i for i in items[1:]]
                text = " ".join(spaced) + text
        if rng.random() < 0.3:
            text = "Ingredientes " + text
        return text, pieces
    items = [i if _has_amount(i) else (_lower_first(i) if rng.random() < 0.3 else _upper_first(i))
             for i in items]
    return " ".join(items), items


def glue_steps(site, steps, rng):
    """(text, pieces): steps as one block. Numbered steps ("1 Mezclar. 2 Hornear.") or, sometimes,
    plain prose that stays a single piece."""
    steps = [s.strip() for s in steps if s and s.strip()]
    # Enrique, 2026-12-14: recetas.com steps stay ONE block (real texts come unnumbered).
    if site == "recetas.com":
        # Enrique, 2026-12-14 (corrected): recetas.com steps are split by sentence, as the exam does
        text = " ".join(steps)
        return text, cortes.sentence_pieces(text)
    if len(steps) < 2 or rng.random() < 0.2:
        text = " ".join(steps)
        return text, [text]
    fmt = rng.choice(NUMBERED)
    pieces = [fmt.format(n=n) + s for n, s in enumerate(steps, start=1)]
    return " ".join(pieces), [s for s in steps]


# Hard cases written by hand (the last three are the commonest fault of the trials: two lowercase
# ingredients in the same line): where rules and models have failed in the trials. Each is
# (site, part, pieces joined as the site would print them). Licence: own text (written here).
HARD_CASES = [
    ("recetasgratis", "ingredients", ["2 huevos", "1 kg. de tomate", "Aceite", "Sal"]),
    ("recetasgratis", "ingredients", ["500 g de harina", "For frying Oil", "1 pizca de sal"]),
    ("recetasgratis", "ingredients", ["2 Bolillos de pan o Marraquetas", "Sal", "Pimienta"]),
    ("recetasgratis", "ingredients", ["zumo de 2 limones", "2 o 3 tomates", "orégano", "perejil"]),
    ("recetasgratis", "ingredients", ["1 cebolla", "ajo", "sal", "pimienta negra", "aceite de oliva"]),
    ("recetas.com", "ingredients", ["800 gr. cordero (sin hueso)", "3 zanahorias", "250 ml. caldo", "Sal"]),
    ("recetas.com", "ingredients", ["2 cdas. de pan rallado seco", "sal", "1 cdta. de albahaca"]),
    ("recetasgratis", "ingredients", ["3 huevos", "200 grs. de azúcar", "limón rallado"]),
    ("recetasgratis", "ingredients", ["pan rallado", "aceite", "harina", "pimienta"]),
    ("recetasgratis", "ingredients", ["1 taza de leche", "canela al gusto", "sal"]),
]


def _example_id(parts):
    return hashlib.sha1("|".join(map(str, parts)).encode("utf-8")).hexdigest()[:12]


def _glue_hard(site, items, rng):
    if site == "recetas.com":
        return "".join(items), list(items)
    return " ".join(items), list(items)


def hard_examples():
    out = []
    for n, (site, part, items) in enumerate(HARD_CASES, start=1):
        text, pieces = _glue_hard(site, items, random.Random(n))
        ex = cortes.example(text, pieces, part, ident=f"fab-dificil-{n:02d}", source=site,
                            origin="fabricada", license="texto propio (escrito a mano)",
                            derived_from="caso-dificil", extra={"estilo": "dificil"})
        if ex:
            out.append(ex)
    return out


def recipe_pieces(recipe):
    """(ingredient lines, steps, licence, url, id) of a final-format recipe, or None when it is not
    clean enough to be an answer key (doubts, no lines)."""
    flags = (recipe.get("quality") or {}).get("flags") or []
    ingredients = [i.get("raw_text") for i in recipe.get("ingredients") or [] if i.get("raw_text")]
    steps = [s.get("instruction") for s in recipe.get("steps") or [] if s.get("instruction")]
    if "has_doubts" in flags or len(ingredients) < 3 or not steps:
        return None
    source = recipe.get("source") or {}
    harvest = recipe.get("harvest") or {}
    return {
        "ingredients": ingredients, "steps": steps,
        "license": source.get("license") or "desconocida",
        "license_class": source.get("license_class") or "unknown",
        "url": source.get("original_url") or source.get("url"),
        "id": f"{harvest.get('source_id')}/{harvest.get('item_id')}",
    }


def fabricate(recipe, seed, sites=SITES, per_site=1):
    """Examples (both parts) imitating each site from one clean recipe. Returns (examples,
    discarded): discarded are texts whose right cut falls inside a word (not expressible in words)."""
    examples, discarded = [], []
    for site in sites:
        for k in range(per_site):
            rng = random.Random(f"{seed}-{recipe['id']}-{site}-{k}")
            for part, glue, items in (("ingredients", glue_ingredients, recipe["ingredients"]),
                                      ("steps", glue_steps, recipe["steps"])):
                text, pieces = glue(site, items, rng)
                ident = "fab-" + _example_id([seed, recipe["id"], site, part, k])
                ex = cortes.example(
                    text, pieces, part, ident=ident, source=site, origin="fabricada",
                    license=recipe["license"], derived_from=recipe["id"],
                    source_url=recipe["url"], extra={"licencia_clase": recipe["license_class"]})
                (examples if ex else discarded).append(ex or {"id": ident, "fuente": site, "parte": part})
    return examples, discarded


def build_bank(recipes, seed, per_site=1, hard=True):
    """The whole bank from a list of final-format recipes. Returns (examples, report)."""
    examples, discarded, used = [], [], 0
    for recipe in recipes:
        pieces = recipe_pieces(recipe)
        if not pieces:
            continue
        used += 1
        ok, bad = fabricate(pieces, seed, per_site=per_site)
        examples += ok
        discarded += bad
    if hard:
        examples += hard_examples()
    report = {
        "recipes_used": used, "examples": len(examples), "discarded_inside_word": len(discarded),
        "by_site_part": {},
    }
    for ex in examples:
        key = f"{ex['fuente']}/{ex['parte']}"
        report["by_site_part"][key] = report["by_site_part"].get(key, 0) + 1
    total = len(examples) + len(discarded)
    report["discarded_share"] = round(len(discarded) / total, 3) if total else 0.0
    return examples, report


# --- does the imitation look like the real thing? --------------------------------------------

def style_stats(texts):
    """Simple measures of the glued ingredient texts of one site (no cuts needed, so they work on
    the real pasted texts): how the words are stuck, the share of ".-", of the label, of
    capitalised words, of a spaced copy."""
    from . import secciones
    words = glued = soft = dash = label = digits = caps = copies = 0
    for text in texts:
        raw = text or ""
        label += 1 if re.match(r"\s*ingredientes\b", raw, re.I) else 0
        dash += raw.count(".-")
        work, dropped = secciones.drop_duplicate_copy(secciones.strip_label(raw))
        copies += 1 if dropped else 0
        for word, g in secciones.tokenize(work):
            words += 1
            glued += g is True
            soft += g == "soft"
            digits += bool(DIGIT.match(word))
            caps += word[:1].isupper()
    n = max(1, len(texts))
    w = max(1, words)
    return {
        "texts": len(texts), "words_per_text": round(words / n, 1),
        "glued_points_per_100_words": round(100 * glued / w, 1),
        "soft_points_per_100_words": round(100 * soft / w, 1),
        "dash_marks_per_text": round(dash / n, 2), "share_with_label": round(label / n, 2),
        "share_with_spaced_copy": round(copies / n, 2),
        "digit_words_per_100": round(100 * digits / w, 1), "capital_words_per_100": round(100 * caps / w, 1),
    }


def compare_styles(fake, real, tolerance=0.35):
    """Per measure: the two values and whether the fake is within `tolerance` (relative) of the
    real one. A measure of 0 in the real texts needs the fake to be 0 too."""
    out = {}
    for key, value in real.items():
        if key == "texts":
            continue
        other = fake.get(key, 0)
        close = other == 0 if value == 0 else abs(other - value) / abs(value) <= tolerance
        out[key] = {"real": value, "fabricada": other, "parecida": close}
    return out


def write_jsonl(path_open, rows):
    with path_open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
