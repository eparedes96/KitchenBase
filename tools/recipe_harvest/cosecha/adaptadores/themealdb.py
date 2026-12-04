"""TheMealDB: free API key "1" (development and personal projects). Recipe list by
first letter a-z, then one lookup per recipe, at most one request per second."""
import json
import re
import string

from .base import Adapter, clean

API = "https://www.themealdb.com/api/json/v1/1"


def is_heading(line):
    """Short section titles ("Cooking", "Pro Tips:", "Instructions for crust") are not steps."""
    return len(line) <= 40 and (line.endswith(":") or not line.endswith((".", "!", "?", ")")))


def split_instructions(text):
    lines = [clean(l) for l in re.split(r"[\r\n]+", text or "")]
    return [l for l in lines
            if l and not re.fullmatch(r"(step\s*)?\d+[.)]?", l, re.I) and not is_heading(l)]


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
