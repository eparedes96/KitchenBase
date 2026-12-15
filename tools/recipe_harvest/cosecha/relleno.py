"""Filler sentences in recipe steps (recetasgratis, Enrique 2026-12-15).

The recetasgratis pages end many steps with sentences that are not part of the recipe: "tell
us your opinion and share a photograph of the result", "visit my blog", "watch our video".
They sit inside the last step, sometimes glued to the real text ("...pan casero.Tanto si te
ha gustado...").

Rules (Enrique's rule: nothing is deleted without notice, nothing ambiguous passes silently):
  * a sentence that clearly is filler is removed from the step, and the removed text is kept
    in the recipe (harvest.removed_filler) so it can be audited;
  * a sentence that may be filler but cannot be told with certainty stays in the step and
    goes to doubts;
  * every other sentence stays exactly as the page has it, byte for byte;
  * a step left with no text is dropped (it was only filler).

The same cleaning applies in both extraction modes (actual, jueces): it happens when the web
page is turned into a raw recipe, before any cutting stage.
"""
import re

# A sentence ends at . ! ? (or …) followed by a space, or glued to a capital or ¡ ¿
# ("casero.Tanto"). Decimals ("1.5") never split because a digit follows the dot.
BOUNDARY = re.compile(r"(?<=[.!?…])(?:\s+|(?=[A-ZÁÉÍÓÚÑÜ¡¿]))")

LONG_SENTENCE = 220  # a long promo sentence may carry a real tip: doubt, not removal

ASK = (r"cu[eé]ntan(?:os|me)|d[eé]ja(?:me|nos)\b|dejar (?:vuestro|tu|un) comentario|d[aá]nos|d[aá]me|"
       r"comparte|compartid|m[aá]nda(?:me|nos)?\b|m[aá]nden|env[ií]a(?:nos|me)\b|"
       r"escr[ií]be(?:nos|me)|no olvid\w+ (?:valorar|comentar|dejar)|ya me contar[aá]s")
FEEDBACK = r"comentari\w+|opini[oó]n|fotograf[ií]a|\bfoto\b|\bimagen\b|inquietud|resultado final"

# (rule name, pattern, applies-to-sentence test). The first rule that matches decides.
SURE = [
    ("feedback_request",
     re.compile(rf"(?=.*(?:{ASK}))(?=.*(?:{FEEDBACK}))", re.I)),
    ("hope_you_liked",
     re.compile(r"^\W*(?:espero que|si te ha gustado|tanto si te ha gustado)\b.*"
                r"(?:receta|plato|blog|opini[oó]n|comentari|gustado)", re.I)),
    ("blog_promo", re.compile(r"\bblog\b", re.I)),
    ("video_promo",
     re.compile(r"youtube|mira (?:el|este) v[ií]deo|nuestro v[ií]deo|"
                r"v[ií]deo[ -]receta|con v[ií]deo", re.I)),
    ("read_more", re.compile(r"^\W*s[ií]gue leyendo\W*$", re.I)),
    ("shop_promo",
     re.compile(r"(?:compra\w*|adquiere\w*|adquirir).{0,80}(?:que te ofrecemos|en la web|en nuestra tienda)",
                re.I)),
    ("other_recipes_promo",
     re.compile(r"no te pierdas|no dudes en visitar|visita(?:r)? nuestra receta|prueba otra receta|"
                r"puedes mirar la receta|m[aá]s recetas", re.I)),
]

# Sentences that look like filler but could be part of the text: they stay and go to doubts.
DOUBT = [
    ("mentions_video", re.compile(r"\bv[ií]deo\b", re.I)),
    ("pointer_to_other_recipes",
     re.compile(r"(?:recetas?|vinagretas?|opciones)\s*:\s*(?-i:[A-ZÁÉÍÓÚÑ])|"
                r"(?:siguiendo|revisar|ver|mira\w*) (?:estas|estos|esta otra)", re.I)),
    ("asks_for_news", re.compile(r"ya me contar[aá]s|cu[eé]ntame|me encantar[aá] ver|¿te animas\?", re.I)),
    ("other_recipe_suggestion", re.compile(r"\b(?:puedes )?prob(?:ar|a) (?:esta|otra) receta\b", re.I)),
]


def sentences(text):
    """The text cut into sentences; joined back they give the text byte for byte."""
    parts, start = [], 0
    for m in BOUNDARY.finditer(text):
        if m.end() > start and m.end() < len(text):
            parts.append(text[start:m.end()])
            start = m.end()
    parts.append(text[start:])
    return [p for p in parts if p]


def judge(sentence):
    """('filler', rule) for sure filler, ('doubt', rule) for maybe, (None, None) for text."""
    bare = sentence.strip()
    for rule, pattern in SURE:
        if pattern.search(bare):
            if len(bare) > LONG_SENTENCE and rule not in ("feedback_request", "hope_you_liked"):
                return "doubt", f"{rule}_long"
            return "filler", rule
    for rule, pattern in DOUBT:
        if pattern.search(bare):
            return "doubt", rule
    return None, None


def clean_steps(steps):
    """(steps, removed, doubts): steps without the sure filler, what was removed
    ([{"step", "text", "rule"}], step = position in the original list) and the doubtful
    sentences ([{"step", "text", "rule"}], step = position in the returned list)."""
    kept, removed, doubts = [], [], []
    for original_position, step in enumerate(steps, start=1):
        text_out, step_doubts = [], []
        for sentence in sentences(step):
            verdict, rule = judge(sentence)
            if verdict == "filler":
                removed.append({"step": original_position, "text": sentence.strip(), "rule": rule})
                continue
            if verdict == "doubt":
                step_doubts.append({"text": sentence.strip(), "rule": rule})
            text_out.append(sentence)
        text = "".join(text_out).strip()
        if not text:
            continue  # the whole step was filler
        kept.append(text)
        doubts.extend({"step": len(kept), **d} for d in step_doubts)
    return kept, removed, doubts
