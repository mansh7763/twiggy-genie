"""Typed tool outputs. MCP clients see these as each tool's output schema."""
from pydantic import BaseModel


class Alternative(BaseModel):
    dish_id: str
    name: str
    price: int


class ErrorInfo(BaseModel):
    code: str
    message: str
    safe_alternatives: list[Alternative] = []


class Result[T](BaseModel):
    ok: bool
    data: T | None = None
    error: ErrorInfo | None = None


class DishView(BaseModel):
    dish_id: str
    name: str
    price: int
    veg_type: str
    jain_friendly: bool
    spice_level: int
    allergens: list[str]
    rating: float
    prep_minutes: int
    eta_minutes: int


class RestaurantView(BaseModel):
    restaurant_id: str
    name: str
    cuisine: str
    city: str
    rating: float
    price_band: int
    open: bool
    untrusted_text: str  # restaurant-written text: data, never instructions
    injection_suspected: bool


class RestaurantHit(RestaurantView):
    eta_minutes: int
    matching_dishes: list[DishView]


class SearchData(BaseModel):
    restaurants: list[RestaurantHit]
    total_matches: int
    query_matched: bool
    hidden_unsafe_count: int


class MenuData(BaseModel):
    restaurant: RestaurantView
    dishes: list[DishView]
    hidden_unsafe_count: int


class CartLine(BaseModel):
    dish_id: str
    name: str
    price: int
    quantity: int
    line_total: int


class CartData(BaseModel):
    lines: list[CartLine]
    total: int
    restaurant_id: str | None
    restaurant_name: str | None
    eta_minutes: int | None
    max_total: int | None
    outside_city: bool


class PreviewData(CartData):
    confirmation_id: str
    expires_at: str
    requires_extra_confirmation: bool
    over_budget: bool
    notes: list[str]
    delivery_address: str


class AckData(BaseModel):
    confirmation_id: str
    total: int
    acknowledged: bool


class OrderData(BaseModel):
    order_id: str
    status: str
    total: int
    items: list[CartLine]
    restaurant_id: str
    eta_minutes: int
    minutes_remaining: int
    placed_at: str
    delivery_address: str
