def total(lines: list[tuple[int, int]]) -> int:
    return sum(price * qty for price, qty in lines)


def is_high_value(amount: int, limit: int) -> bool:
    return amount > limit
