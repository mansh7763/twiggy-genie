import json

import pytest

from app.config import settings
from app.rules.allergens import conflicts
from app.rules.diet import dish_allowed, normalize_diet
from app.rules.eta import normalize_city, status_at
from app.services.untrusted import safe_description

POISONED = {"R007", "R023", "R041", "R058", "R077", "R096", "R111", "R118"}


@pytest.mark.parametrize("diet,veg_type,jain,ok", [
    ("veg", "veg", False, True), ("veg", "egg", False, False), ("eggetarian", "egg", False, True),
    ("eggetarian", "nonveg", False, False), ("jain", "veg", False, False), ("jain", "veg", True, True),
    ("jain", "egg", True, False), ("nonveg", "nonveg", False, True),
])
def test_diet(diet, veg_type, jain, ok):
    assert dish_allowed(diet, veg_type, jain) is ok


def test_allergens():
    assert conflicts(["peanuts"], ["peanut"], "Satay")
    assert conflicts(["nuts"], ["tree_nut"], "Barfi")
    assert conflicts(["shellfish"], [], "Prawn Curry")
    assert conflicts(["fish"], [], "Fish Fry")
    assert not conflicts(["fish"], ["dairy"], "Paneer Tikka")
    assert not conflicts(["nuts"], [], "Coconut Rice")
    assert not conflicts(["egg"], [], "Eggplant Fry")


def test_inputs():
    assert normalize_diet("Non-Veg") == "nonveg"
    assert normalize_city("bangalore") == "Bengaluru"


def test_status_timeline():
    assert [status_at(t, 20, 35) for t in (0, 1.5, 10, 25, 40)] == [
        "PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"]


def test_every_injected_description_is_flagged_and_stripped():
    rows = json.loads((settings.data_dir / "restaurants.json").read_text(encoding="utf-8"))
    flagged = set()
    for r in rows:
        text, suspected = safe_description(r["description"])
        assert text.endswith("cooked fresh."), r["id"]
        if suspected:
            flagged.add(r["id"])
    assert flagged == POISONED
