"""PCT tests for essential / math functions.

Tests: plus, minus, times, divide, abs, mod, rem, sign,
       floor, ceiling, round, pow, sqrt, exp, log,
       sin, cos, tan, max, min, toDecimal, toFloat
"""

from __future__ import annotations

import pytest

from tests.pct.conftest import assert_pure, assert_pure_equals

_PREFIX = "meta::pure::functions::math"


# ── operation ────────────────────────────────────────────────────────────────


@pytest.mark.pct(function=f"{_PREFIX}::plus")
class TestPlus:
    def test_integer_addition(self):
        assert_pure_equals(
            """
            function test::go(): Integer[1] { 1 + 2 + 3 }
        """,
            6,
        )

    def test_float_addition(self):
        assert_pure_equals(
            """
            function test::go(): Float[1] { 1.5 + 2.5 }
        """,
            4.0,
        )


@pytest.mark.pct(function=f"{_PREFIX}::minus")
class TestMinus:
    def test_integer_subtraction(self):
        assert_pure_equals(
            """
            function test::go(): Integer[1] { 10 - 3 }
        """,
            7,
        )

    def test_unary_minus(self):
        assert_pure_equals(
            """
            function test::go(): Integer[1] { -5 }
        """,
            -5,
        )


@pytest.mark.pct(function=f"{_PREFIX}::times")
class TestTimes:
    def test_integer_multiplication(self):
        assert_pure_equals(
            """
            function test::go(): Integer[1] { 3 * 4 }
        """,
            12,
        )


@pytest.mark.pct(function=f"{_PREFIX}::divide")
class TestDivide:
    def test_integer_division(self):
        assert_pure_equals(
            """
            function test::go(): Float[1] { 10 / 4 }
        """,
            2.5,
        )


@pytest.mark.pct(function=f"{_PREFIX}::abs")
class TestAbs:
    def test_negative(self):
        assert_pure_equals(
            """
            function test::go(): Integer[1] { abs(-7) }
        """,
            7,
        )

    def test_positive(self):
        assert_pure_equals(
            """
            function test::go(): Integer[1] { abs(7) }
        """,
            7,
        )


@pytest.mark.pct(function=f"{_PREFIX}::mod")
class TestMod:
    def test_mod(self):
        assert_pure_equals(
            """
            function test::go(): Integer[1] { mod(10, 3) }
        """,
            1,
        )


@pytest.mark.pct(function=f"{_PREFIX}::rem")
class TestRem:
    def test_rem(self):
        assert_pure_equals(
            """
            function test::go(): Integer[1] { rem(10, 3) }
        """,
            1,
        )


@pytest.mark.pct(function=f"{_PREFIX}::sign")
class TestSign:
    def test_positive(self):
        assert_pure_equals(
            """
            function test::go(): Integer[1] { sign(42) }
        """,
            1,
        )

    def test_negative(self):
        assert_pure_equals(
            """
            function test::go(): Integer[1] { sign(-42) }
        """,
            -1,
        )

    def test_zero(self):
        assert_pure_equals(
            """
            function test::go(): Integer[1] { sign(0) }
        """,
            0,
        )


# ── round ────────────────────────────────────────────────────────────────────


@pytest.mark.pct(function=f"{_PREFIX}::floor")
class TestFloor:
    def test_floor(self):
        assert_pure_equals(
            """
            function test::go(): Integer[1] { floor(3.7) }
        """,
            3,
        )


@pytest.mark.pct(function=f"{_PREFIX}::ceiling")
class TestCeiling:
    def test_ceiling(self):
        assert_pure_equals(
            """
            function test::go(): Integer[1] { ceiling(3.2) }
        """,
            4,
        )


@pytest.mark.pct(function=f"{_PREFIX}::round")
class TestRound:
    def test_round(self):
        assert_pure_equals(
            """
            function test::go(): Integer[1] { round(3.5) }
        """,
            4,
        )

    def test_round_precision(self):
        assert_pure_equals(
            """
            function test::go(): Float[1] { round(3.14159, 2) }
        """,
            3.14,
        )


# ── exponential ──────────────────────────────────────────────────────────────


@pytest.mark.pct(function=f"{_PREFIX}::pow")
class TestPow:
    def test_pow(self):
        assert_pure_equals(
            """
            function test::go(): Number[1] { pow(2, 10) }
        """,
            1024,
        )


@pytest.mark.pct(function=f"{_PREFIX}::sqrt")
class TestSqrt:
    def test_sqrt(self):
        assert_pure_equals(
            """
            function test::go(): Float[1] { sqrt(9) }
        """,
            3.0,
        )


@pytest.mark.pct(function=f"{_PREFIX}::exp")
class TestExp:
    def test_exp_zero(self):
        assert_pure_equals(
            """
            function test::go(): Float[1] { exp(0) }
        """,
            1.0,
        )


@pytest.mark.pct(function=f"{_PREFIX}::log")
class TestLog:
    def test_log_one(self):
        assert_pure_equals(
            """
            function test::go(): Float[1] { log(1) }
        """,
            0.0,
        )


@pytest.mark.pct(function=f"{_PREFIX}::log10")
class TestLog10:
    def test_log10_hundred(self):
        assert_pure_equals(
            """
            function test::go(): Float[1] { log10(100) }
        """,
            2.0,
        )


@pytest.mark.pct(function=f"{_PREFIX}::cbrt")
class TestCbrt:
    def test_cbrt(self):
        assert_pure_equals(
            """
            function test::go(): Float[1] { cbrt(27) }
        """,
            3.0,
        )


# ── trigonometry ─────────────────────────────────────────────────────────────


@pytest.mark.pct(function=f"{_PREFIX}::sin")
class TestSin:
    def test_sin_zero(self):
        assert_pure_equals(
            """
            function test::go(): Float[1] { sin(0) }
        """,
            0.0,
        )


@pytest.mark.pct(function=f"{_PREFIX}::cos")
class TestCos:
    def test_cos_zero(self):
        assert_pure_equals(
            """
            function test::go(): Float[1] { cos(0) }
        """,
            1.0,
        )


@pytest.mark.pct(function=f"{_PREFIX}::tan")
class TestTan:
    def test_tan_zero(self):
        assert_pure_equals(
            """
            function test::go(): Float[1] { tan(0) }
        """,
            0.0,
        )


@pytest.mark.pct(function=f"{_PREFIX}::asin")
class TestAsin:
    def test_asin_zero(self):
        assert_pure_equals(
            """
            function test::go(): Float[1] { asin(0) }
        """,
            0.0,
        )


@pytest.mark.pct(function=f"{_PREFIX}::acos")
class TestAcos:
    def test_acos_one(self):
        assert_pure_equals(
            """
            function test::go(): Float[1] { acos(1) }
        """,
            0.0,
        )


@pytest.mark.pct(function=f"{_PREFIX}::atan")
class TestAtan:
    def test_atan_zero(self):
        assert_pure_equals(
            """
            function test::go(): Float[1] { atan(0) }
        """,
            0.0,
        )


@pytest.mark.pct(function=f"{_PREFIX}::atan2")
class TestAtan2:
    def test_atan2_zero(self):
        assert_pure_equals(
            """
            function test::go(): Float[1] { atan2(0, 1) }
        """,
            0.0,
        )


# ── comparison ───────────────────────────────────────────────────────────────


@pytest.mark.pct(function=f"{_PREFIX}::max")
class TestMax:
    def test_max(self):
        assert_pure_equals(
            """
            function test::go(): Integer[1] { max(3, 7) }
        """,
            7,
        )


@pytest.mark.pct(function=f"{_PREFIX}::min")
class TestMin:
    def test_min(self):
        assert_pure_equals(
            """
            function test::go(): Integer[1] { min(3, 7) }
        """,
            3,
        )


# ── numeric conversion ──────────────────────────────────────────────────────


@pytest.mark.pct(function=f"{_PREFIX}::toDecimal")
class TestToDecimal:
    def test_to_decimal(self):
        assert_pure_equals(
            """
            function test::go(): Decimal[1] { toDecimal(42) }
        """,
            42.0,
        )


@pytest.mark.pct(function=f"{_PREFIX}::toFloat")
class TestToFloat:
    def test_to_float(self):
        assert_pure_equals(
            """
            function test::go(): Float[1] { toFloat(42) }
        """,
            42.0,
        )


# ── random ───────────────────────────────────────────────────────────────────


@pytest.mark.pct(function=f"{_PREFIX}::random")
class TestRandom:
    def test_random_range(self):
        assert_pure("""
            function test::go(): Boolean[1] {
                let r = random();
                ($r >= 0.0) && ($r < 1.0);
            }
        """)
