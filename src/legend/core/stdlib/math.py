"""Pure native functions: meta::pure::functions::math::*"""

from __future__ import annotations

import math as _math
from decimal import Decimal


def pure_plus(values: list[int | float | Decimal]) -> int | float | Decimal:
    """Numeric addition (variadic)."""
    result: int | float | Decimal = 0
    for v in values:
        result = result + v  # type: ignore[operator]
    return result


def pure_minus(a: int | float, b: int | float | None = None) -> int | float:
    if b is None:
        return -a
    return a - b


def pure_times(values: list[int | float]) -> int | float:
    result: int | float = 1
    for v in values:
        result = result * v
    return result


def pure_divide(a: int | float, b: int | float) -> float:
    return a / b


def pure_abs(value: int | float) -> int | float:
    return abs(value)


def pure_floor(value: float) -> int:
    return _math.floor(value)


def pure_ceiling(value: float) -> int:
    return _math.ceil(value)


def pure_round(value: float, decimal_places: int = 0) -> float | int:
    if decimal_places == 0:
        return round(value)
    return round(value, decimal_places)


def pure_sqrt(value: float) -> float:
    return _math.sqrt(value)


def pure_pow(base: float, exponent: float) -> float:
    return _math.pow(base, exponent)


def pure_mod(a: int, b: int) -> int:
    return a % b


def pure_rem(a: float, b: float) -> float:
    return _math.remainder(a, b)


def pure_max(a: int | float, b: int | float) -> int | float:
    return max(a, b)


def pure_min(a: int | float, b: int | float) -> int | float:
    return min(a, b)


def pure_log(value: float) -> float:
    return _math.log(value)


def pure_exp(value: float) -> float:
    return _math.exp(value)


def pure_sin(value: float) -> float:
    return _math.sin(value)


def pure_cos(value: float) -> float:
    return _math.cos(value)


def pure_tan(value: float) -> float:
    return _math.tan(value)


def pure_asin(value: float) -> float:
    return _math.asin(value)


def pure_acos(value: float) -> float:
    return _math.acos(value)


def pure_atan(value: float) -> float:
    return _math.atan(value)


def pure_atan2(y: float, x: float) -> float:
    return _math.atan2(y, x)


def pure_log10(value: float) -> float:
    return _math.log10(value)


def pure_cbrt(value: float) -> float:
    return value ** (1.0 / 3.0)


def pure_sign(value: int | float) -> int:
    if value > 0:
        return 1
    if value < 0:
        return -1
    return 0


def pure_to_decimal(value: int | float) -> float:
    return float(value)


def pure_to_float(value: int | float) -> float:
    return float(value)


def pure_random() -> float:
    import random as _random

    return _random.random()
