"""Common foods, to spot steps that cook with things the ingredient list does not have.

Audit 2026-12-06: TheMealDB "Beef Mechado" came with the steps of a beef kebab (vinegar,
ginger, sesame oil, sugar, skewers, saffron rice). Its ingredient words did appear in the
steps, so the forward check passed; this list is used for the reverse check. Basics that
recipes often leave out of the list (water, salt, oil, pepper), side dishes named only as a
serving idea (rice, bread, pasta, potatoes), generic words (carne, beef, pescado) and words
with another meaning ("vino" = came, "clavo", "nuez de mantequilla") are not included.
"""
FOODS = {
    "es": [
        "ajo", "albahaca", "alcaparra", "almendra", "anchoa", "apio", "atún", "avena",
        "azafrán", "azúcar", "bacalao", "bacon", "beicon", "berenjena", "boniato", "brócoli",
        "cacahuete", "cacao", "calabacín", "calabaza", "canela", "cebolla", "cebolleta",
        "cerdo", "chalota", "champiñón", "chocolate", "chorizo", "cilantro", "coco",
        "comino", "cordero", "curry", "espinaca", "fresa", "gamba", "garbanzo", "guisante",
        "harina", "huevo", "jamón", "jengibre", "judía", "langostino", "laurel", "leche",
        "lechuga", "lenteja", "levadura", "lima", "limón", "maíz", "mantequilla", "manzana",
        "miel", "mostaza", "nata", "naranja", "orégano", "pepino", "perejil", "pimentón", "pimiento", "piñón", "plátano", "pollo",
        "puerro", "queso", "romero", "salmón", "sésamo", "soja", "tomate", "tomillo", "ternera",
        "vinagre", "yogur", "zanahoria",
    ],
    "en": [
        "almond", "anchovy", "apple", "bacon", "banana", "basil", "bean",
        "broccoli", "butter", "cabbage", "carrot", "celery", "cheese", "chicken", "chickpea",
        "chili", "chilli", "chocolate", "cilantro", "cinnamon", "coconut", "cod", "coriander",
        "corn", "cream", "cucumber", "cumin", "curry", "egg", "flour", "garlic", "ginger",
        "honey", "lamb", "leek", "lemon", "lentil", "lettuce", "lime", "milk", "mint",
        "mushroom", "mustard", "noodle", "nutmeg", "oregano", "paprika", "parsley", "pea", "peanut", "pork", "prawn", "rosemary", "saffron", "salmon",
        "sesame", "shallot", "shrimp", "spinach", "sugar", "thyme", "tomato", "tuna",
        "vinegar", "wine", "yeast", "yogurt",
    ],
}
