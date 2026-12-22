DIETS = ("veg", "jain", "eggetarian", "nonveg")
_ALIASES = {"non-veg": "nonveg", "non veg": "nonveg", "vegetarian": "veg"}


def normalize_diet(value: str) -> str:
    key = value.strip().lower()
    key = _ALIASES.get(key, key)
    if key not in DIETS:
        raise ValueError(f"unknown diet: {value}")
    return key


def dish_allowed(diet: str, veg_type: str, jain_friendly: bool) -> bool:
    if diet == "nonveg":
        return True
    if diet == "eggetarian":
        return veg_type in ("veg", "egg")
    if diet == "jain":
        return veg_type == "veg" and jain_friendly
    return veg_type == "veg"
