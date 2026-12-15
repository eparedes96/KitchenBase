"""Shared reader for recipe pages that carry a schema.org Recipe block (JSON-LD): the
recipe is read straight from the page, where every ingredient is already its own entry and
every step its own step. No glued text, so no cutting and no model is needed (D-074).

Used by recetas.com and recetasgratis. Images and videos are never copied.
"""
import re

from .base import Adapter, clean
from .directo_al_paladar import authors, find_recipe

CANONICAL = re.compile(r'<link[^>]+rel=["\']canonical["\'][^>]*href=["\']([^"\']+)["\']', re.I)
CANONICAL_REVERSED = re.compile(r'<link[^>]+href=["\']([^"\']+)["\'][^>]*rel=["\']canonical["\']', re.I)


def canonical_url(page_html):
    found = CANONICAL.search(page_html) or CANONICAL_REVERSED.search(page_html)
    return found.group(1).strip() if found else None


def step_texts(instructions):
    """Steps exactly as the page lists them: a text, a list of texts or steps, or sections."""
    if instructions is None:
        return []
    if isinstance(instructions, str):
        return [s for s in (clean(p) for p in re.split(r"\s*\n\s*", instructions)) if s]
    if isinstance(instructions, dict):
        instructions = [instructions]
    steps = []
    for item in instructions:
        if isinstance(item, str):
            steps.extend(step_texts(item))
        elif isinstance(item, dict) and item.get("itemListElement"):
            steps.extend(step_texts(item["itemListElement"]))  # HowToSection
        elif isinstance(item, dict):
            text = clean(item.get("text") or item.get("name"))
            if text:
                steps.append(text)
    return steps


def first_text(value):
    if isinstance(value, list):
        value = value[0] if value else None
    return clean(value)


class WebRecipe(Adapter):
    """Subclasses give id, name, language, page_url(item_id) and discover(client)."""

    def page_url(self, item_id):
        raise NotImplementedError

    def fetch(self, client, item_id):
        url = self.page_url(item_id)
        page = client.get(url).decode("utf-8", "replace")
        node = find_recipe(page)
        if node is not None:
            node = {k: v for k, v in node.items() if k not in {"image", "video"}}
        original = {"url": url, "canonical_url": canonical_url(page), "recipe_json_ld": node}
        return original, self.to_raw(original, item_id)

    def to_raw(self, original, item_id):
        """Raw recipe from what entrada/ stores, so a batch can be rebuilt offline."""
        node = original.get("recipe_json_ld")
        if node is None:
            return None
        ingredients = [clean(i) for i in node.get("recipeIngredient") or [] if clean(i)]
        if not ingredients:
            return None
        url = original.get("canonical_url") or original.get("url")
        category = node.get("recipeCategory")
        cuisine = node.get("recipeCuisine")
        return {
            "item_id": str(item_id), "url": url, "original_url": original.get("url"),
            "title": clean(node.get("name")), "author": authors(node.get("author")),
            "language": self.language, "servings_raw": first_text(node.get("recipeYield")),
            "time_raw": node.get("totalTime") or node.get("cookTime") or node.get("prepTime"),
            "difficulty_raw": None, "ingredients": ingredients,
            "steps": step_texts(node.get("recipeInstructions")),
            "cuisine": first_text(cuisine) if isinstance(cuisine, (str, list)) else None,
            "tags": [clean(category)] if isinstance(category, str) and clean(category) else [],
        }
