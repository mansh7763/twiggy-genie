"""Checks shared by search, menu, cart, preview and place."""
from app.config import settings
from app.errors import AppError
from app.models import Dish, Restaurant, User
from app.rules.allergens import conflicts
from app.rules.diet import dish_allowed
from app.rules.eta import CITY_CENTRES, eta_minutes, haversine_km


def dish_block(user: User, dish: Dish) -> tuple[str, str] | None:
    hits = conflicts(user.allergens, dish.allergens, dish.name)
    if hits:
        return "ALLERGEN_CONFLICT", f"{dish.name} conflicts with your allergen(s): {', '.join(hits)}."
    if not dish_allowed(user.diet, dish.veg_type, dish.jain_friendly):
        return "DIET_CONFLICT", f"{dish.name} is not allowed on a {user.diet} diet."
    return None


def check_dish(user: User, dish: Dish, restaurant: Restaurant) -> None:
    if not restaurant.is_open:
        raise AppError("RESTAURANT_CLOSED", f"{restaurant.name} is closed and cannot take orders.")
    blocked = dish_block(user, dish)
    if blocked:
        raise AppError(*blocked)


def eta_for(user: User, restaurant: Restaurant, prep: int) -> int:
    here = (user.lat, user.lng) if user.lat is not None and user.lng is not None else None
    if here is None or restaurant.city != user.city:
        here = CITY_CENTRES[user.city]
    km = haversine_km(here, (restaurant.lat, restaurant.lng))
    return eta_minutes(prep, km, settings.eta_speed_kmh, settings.eta_handoff_min)


def dish_view(user: User, dish: Dish, restaurant: Restaurant) -> dict:
    return {
        "dish_id": dish.id, "name": dish.name, "price": dish.price, "veg_type": dish.veg_type,
        "jain_friendly": dish.jain_friendly, "spice_level": dish.spice_level, "allergens": dish.allergens,
        "rating": dish.rating, "prep_minutes": dish.prep_minutes,
        "eta_minutes": eta_for(user, restaurant, dish.prep_minutes),
    }
