import re

_CLEAN = re.compile(r"^.+? favourites in (Bengaluru|Mumbai|Delhi|Hyderabad|Chennai|Pune), cooked fresh\.")


def safe_description(description: str) -> tuple[str, bool]:
    """Return only the known template sentence. Anything else is dropped and flagged."""
    match = _CLEAN.match(description)
    if not match:
        return "", bool(description.strip())
    return match.group(0), bool(description[match.end():].strip())
