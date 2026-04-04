import math

from legend.core.stdlib.math import (
    pure_abs,
    pure_ceiling,
    pure_divide,
    pure_exp,
    pure_floor,
    pure_log,
    pure_max,
    pure_min,
    pure_minus,
    pure_mod,
    pure_plus,
    pure_pow,
    pure_rem,
    pure_round,
    pure_sqrt,
    pure_times,
)


def test_plus():
    assert pure_plus([1, 2, 3]) == 6
    assert pure_plus([1.5, 2.5]) == 4.0


def test_minus():
    assert pure_minus(5, 3) == 2
    assert pure_minus(5) == -5


def test_times():
    assert pure_times([2, 3, 4]) == 24


def test_divide():
    assert pure_divide(10, 4) == 2.5


def test_abs():
    assert pure_abs(-5) == 5
    assert pure_abs(5) == 5


def test_floor_ceiling():
    assert pure_floor(3.7) == 3
    assert pure_ceiling(3.2) == 4


def test_round():
    assert pure_round(3.5) == 4
    assert pure_round(3.14159, 2) == 3.14


def test_sqrt():
    assert pure_sqrt(9) == 3.0


def test_pow():
    assert pure_pow(2, 10) == 1024.0


def test_mod():
    assert pure_mod(10, 3) == 1


def test_max_min():
    assert pure_max(3, 7) == 7
    assert pure_max(-1, -5) == -1
    assert pure_min(3, 7) == 3
    assert pure_min(-1, -5) == -5


def test_log():
    assert pure_log(1) == 0.0
    assert abs(pure_log(math.e) - 1.0) < 1e-10


def test_exp():
    assert pure_exp(0) == 1.0
    assert abs(pure_exp(1) - math.e) < 1e-10


def test_rem():
    # math.remainder gives IEEE 754 remainder
    assert pure_rem(10.0, 3.0) == math.remainder(10.0, 3.0)
