import math

CITY_CENTRES = {
    "Bengaluru": (12.9716, 77.5946), "Mumbai": (19.0760, 72.8777), "Delhi": (28.6139, 77.2090),
    "Hyderabad": (17.3850, 78.4867), "Chennai": (13.0827, 80.2707), "Pune": (18.5204, 73.8567),
}
_CITY_ALIASES = {"bangalore": "Bengaluru", "bombay": "Mumbai", "new delhi": "Delhi",
                 "madras": "Chennai", "poona": "Pune"}


def normalize_city(value: str) -> str:
    key = value.strip().lower()
    for city in CITY_CENTRES:
        if city.lower() == key:
            return city
    if key in _CITY_ALIASES:
        return _CITY_ALIASES[key]
    raise ValueError(f"unknown city: {value}")


def haversine_km(a: tuple[float, float], b: tuple[float, float]) -> float:
    lat1, lng1, lat2, lng2 = map(math.radians, (*a, *b))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lng2 - lng1) / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(h))


def eta_minutes(prep: int, distance_km: float, speed_kmh: float, handoff: int) -> int:
    return math.ceil(prep + distance_km / speed_kmh * 60 + handoff)


def status_at(elapsed_min: float, prep: int, eta: int) -> str:
    if elapsed_min < 1:
        return "PLACED"
    if elapsed_min < 2:
        return "ACCEPTED"
    if elapsed_min < prep:
        return "PREPARING"
    if elapsed_min < eta:
        return "OUT_FOR_DELIVERY"
    return "DELIVERED"
