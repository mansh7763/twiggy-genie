import re

KEYS = ("peanut", "tree_nut", "dairy", "gluten", "soy", "egg", "shellfish")
_SYNONYMS = {
    "peanuts": ("peanut",), "groundnut": ("peanut",), "groundnuts": ("peanut",),
    "nut": ("tree_nut", "peanut"), "nuts": ("tree_nut", "peanut"),
    "tree nut": ("tree_nut",), "tree nuts": ("tree_nut",), "tree_nuts": ("tree_nut",),
    "almond": ("tree_nut",), "cashew": ("tree_nut",), "walnut": ("tree_nut",), "pistachio": ("tree_nut",),
    "milk": ("dairy",), "lactose": ("dairy",), "paneer": ("dairy",),
    "wheat": ("gluten",), "maida": ("gluten",), "soya": ("soy",), "eggs": ("egg",),
    "prawn": ("shellfish",), "prawns": ("shellfish",), "shrimp": ("shellfish",),
    "crab": ("shellfish",), "seafood": ("shellfish",),
}


# Foods whose name alone shows the allergen, as a safety net for incomplete data.
_NAME_WORDS = {
    "shellfish": ("prawn", "shrimp", "crab"), "peanut": ("peanut", "groundnut"), "dairy": ("paneer",),
    "tree_nut": ("almond", "cashew", "walnut", "pistachio"), "egg": ("egg",),
}


def normalize_allergen(term: str) -> tuple[str, ...]:
    """Map a user's term to dataset keys. An unknown term is returned as itself."""
    key = term.strip().lower()
    if key in KEYS:
        return (key,)
    return _SYNONYMS.get(key, (key,))


def conflicts(user_allergens: list[str], dish_allergens: list[str], dish_name: str) -> list[str]:
    """User allergens this dish violates, by dataset key or by a word in the dish name."""
    name = dish_name.lower()
    hits = []
    for term in user_allergens:
        raw = term.strip().lower()
        if not raw:
            continue
        keys = normalize_allergen(raw)
        words = {raw, raw.rstrip("s"), *(k.replace("_", " ") for k in keys)}
        words.update(w for k in keys for w in _NAME_WORDS.get(k, ()))
        in_name = any(re.search(rf"\b{re.escape(w)}s?\b", name) for w in words if w)
        if in_name or set(keys) & set(dish_allergens):
            hits.append(raw)
    return hits
