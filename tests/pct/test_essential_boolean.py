"""PCT tests for essential / boolean functions.

Tests: and, or, not, eq, equal, greaterThan, greaterThanEqual,
       lessThan, lessThanEqual, is
"""

from __future__ import annotations

import pytest

from tests.pct.conftest import assert_pure

_PREFIX = "meta::pure::functions::boolean"


# ── and ──────────────────────────────────────────────────────────────────────


@pytest.mark.pct(function=f"{_PREFIX}::and")
class TestAnd:
    def test_true_and_true(self):
        assert_pure("""
            function test::go(): Boolean[1] { true && true }
        """)

    def test_true_and_false(self):
        assert_pure("""
            function test::go(): Boolean[1] { (true && false) == false }
        """)

    def test_false_and_false(self):
        assert_pure("""
            function test::go(): Boolean[1] { (false && false) == false }
        """)


# ── or ───────────────────────────────────────────────────────────────────────


@pytest.mark.pct(function=f"{_PREFIX}::or")
class TestOr:
    def test_true_or_false(self):
        assert_pure("""
            function test::go(): Boolean[1] { true || false }
        """)

    def test_false_or_false(self):
        assert_pure("""
            function test::go(): Boolean[1] { (false || false) == false }
        """)


# ── not ──────────────────────────────────────────────────────────────────────


@pytest.mark.pct(function=f"{_PREFIX}::not")
class TestNot:
    def test_not_true(self):
        assert_pure("""
            function test::go(): Boolean[1] { !true == false }
        """)

    def test_not_false(self):
        assert_pure("""
            function test::go(): Boolean[1] { !false }
        """)


# ── equal ────────────────────────────────────────────────────────────────────


@pytest.mark.pct(function=f"{_PREFIX}::equal")
class TestEqual:
    def test_integer_equal(self):
        assert_pure("""
            function test::go(): Boolean[1] { 1 == 1 }
        """)

    def test_integer_not_equal(self):
        assert_pure("""
            function test::go(): Boolean[1] { (1 == 2) == false }
        """)

    def test_string_equal(self):
        assert_pure("""
            function test::go(): Boolean[1] { 'hello' == 'hello' }
        """)

    def test_boolean_equal(self):
        assert_pure("""
            function test::go(): Boolean[1] { true == true }
        """)


# ── greaterThan ──────────────────────────────────────────────────────────────


@pytest.mark.pct(function=f"{_PREFIX}::greaterThan")
class TestGreaterThan:
    def test_integer(self):
        assert_pure("""
            function test::go(): Boolean[1] { 5 > 3 }
        """)

    def test_integer_not(self):
        assert_pure("""
            function test::go(): Boolean[1] { (3 > 5) == false }
        """)

    def test_float(self):
        assert_pure("""
            function test::go(): Boolean[1] { 5.5 > 3.3 }
        """)


# ── greaterThanEqual ─────────────────────────────────────────────────────────


@pytest.mark.pct(function=f"{_PREFIX}::greaterThanEqual")
class TestGreaterThanEqual:
    def test_greater(self):
        assert_pure("""
            function test::go(): Boolean[1] { 5 >= 3 }
        """)

    def test_equal(self):
        assert_pure("""
            function test::go(): Boolean[1] { 5 >= 5 }
        """)


# ── lessThan ─────────────────────────────────────────────────────────────────


@pytest.mark.pct(function=f"{_PREFIX}::lessThan")
class TestLessThan:
    def test_integer(self):
        assert_pure("""
            function test::go(): Boolean[1] { 3 < 5 }
        """)

    def test_float(self):
        assert_pure("""
            function test::go(): Boolean[1] { 1.1 < 2.2 }
        """)


# ── lessThanEqual ────────────────────────────────────────────────────────────


@pytest.mark.pct(function=f"{_PREFIX}::lessThanEqual")
class TestLessThanEqual:
    def test_less(self):
        assert_pure("""
            function test::go(): Boolean[1] { 3 <= 5 }
        """)

    def test_equal(self):
        assert_pure("""
            function test::go(): Boolean[1] { 5 <= 5 }
        """)
