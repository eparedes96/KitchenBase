"""TheMealDB: free API key "1" (development and personal projects). Recipe list by
first letter a-z, then one lookup per recipe, at most one request per second."""
import json
import re
import string

from .base import Adapter, clean

API = "https://www.themealdb.com/api/json/v1/1"


HEADING_WORDS = re.compile(r"\b(instructions?|method|directions?|ingredients?|notes?|tips?|"
                           r"cooking|serving|preparation)\b", re.I)
SENTENCE_END = (".", "!", "?", ")", ":")


def is_heading(line):
    """Section titles ("Cooking", "STEP 1 - STIR FRY", "Instructions for crust") are not steps.
    Short real sentences ("Set the cooked beef aside", "1 tomato, peeled and chopped") are
    (audit 2026-12-06: the old rule dropped them in 5 of 90 recipes)."""
    if not re.search(r"[A-Za-z]", line):
        return True  # bullets and boxes such as "▢"
    words = len(line.split())
    if line.endswith(":") and words <= 4 and HEADING_WORDS.search(line):
        return True  # "Pro Tips:", "Instructions:"
    if line.endswith(SENTENCE_END) or len(line) > 40 or line[0].isdigit() or ":" in line:
        return False
    letters = [c for c in line if c.isalpha()]
    if len(letters) > 3 and all(c.isupper() for c in letters):
        return True
    return words == 1 or (words <= 5 and bool(HEADING_WORDS.search(line)))


def split_instructions(text):
    """One step per paragraph. A line cut in the middle of a sentence ("...roast it in the
    oven. But then you won't get" + "the smoky flavor...") is joined to the next one."""
    lines = [clean(l) for l in re.split(r"[\r\n]+", text or "")]
    lines = [l for l in lines if l and not re.fullmatch(r"(step\s*)?\d+[.)]?", l, re.I)]
    joined, listing = [], False
    for line in lines:
        if is_heading(line):
            joined.append(line)  # kept for now so it is not glued to anything; dropped below
            listing = False
            continue
        if joined and joined[-1].endswith(":") and not is_heading(joined[-1]):
            # "Marinate the beef:" + "Stir together..." -> one step (review 2026-12-06)
            joined[-1] = f"{joined[-1]} {line}"
            listing = not line.endswith((".", "!", "?"))  # a list item may follow
            continue
        if listing and len(line) <= 60 and not line.endswith((".", "!", "?")):
            # a short list under "Place in the blender:" belongs to that step
            joined[-1] = f"{joined[-1]}; {line}"
            continue
        if (joined and not joined[-1].endswith(SENTENCE_END) and line[:1].islower()
                and not is_heading(joined[-1])):
            joined[-1] = f"{joined[-1]} {line}"
        else:
            joined.append(line)
        listing = False
    return [l for l in joined if not is_heading(l)]


class TheMealDB(Adapter):
    id = "themealdb"
    name = "TheMealDB"
    language = "en"
    pause_seconds = 1

    def discover(self, client):
        ids = []
        for letter in string.ascii_lowercase:
            data = json.loads(client.get(f"{API}/search.php?f={letter}"))
            ids.extend(str(m["idMeal"]) for m in data.get("meals") or [])
        return ids

    def fetch(self, client, item_id):
        if not str(item_id).isdigit():
            raise ValueError(f"Bad TheMealDB id: {item_id}")
        data = json.loads(client.get(f"{API}/lookup.php?i={item_id}"))
        meals = data.get("meals") or []
        if not meals:
            return data, None
        meal = {k: v for k, v in meals[0].items() if k not in {"strMealThumb", "strImageSource"}}
        original = {"meals": [meal]}
        return original, self.to_raw(original, item_id)

    def to_raw(self, original, item_id):
        """Raw recipe from what entrada/ stores, so a batch can be rebuilt offline."""
        meals = original.get("meals") or []
        if not meals:
            return None
        meal = meals[0]
        ingredients = []
        for i in range(1, 21):
            name, measure = clean(meal.get(f"strIngredient{i}")), clean(meal.get(f"strMeasure{i}"))
            if name:
                ingredients.append(f"{measure} {name}".strip() if measure else name)
        tags = [clean(t) for t in (meal.get("strTags") or "").split(",") if clean(t)]
        raw = {
            "item_id": item_id, "url": f"https://www.themealdb.com/meal/{item_id}",
            # strSource is the page the text came from (often BBC Good Food), not an author.
            "title": clean(meal.get("strMeal")), "author": None,
            "original_url": clean(meal.get("strSource")) or None,
            "language": self.language, "servings_raw": None, "time_raw": None, "difficulty_raw": None,
            "ingredients": ingredients, "steps": split_instructions(meal.get("strInstructions")),
            "cuisine": clean(meal.get("strArea")), "tags": [clean(meal.get("strCategory"))] + tags,
        }
        return raw
