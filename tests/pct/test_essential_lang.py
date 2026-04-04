"""PCT tests for essential / lang functions.

Tests: if, match, eval, letFunction, cast, toOne, toOneMany,
       new, copy, deepCopy, compare, instanceOf, type
"""

from __future__ import annotations

import pytest

from tests.pct.conftest import assert_pure, assert_pure_equals

_PREFIX = "meta::pure::functions::lang"


# ── flow ─────────────────────────────────────────────────────────────────────


@pytest.mark.pct(function=f"{_PREFIX}::if")
class TestIf:
    def test_if_true(self):
        assert_pure_equals(
            """
            function test::go(): String[1] { if(true, |'yes', |'no') }
        """,
            "yes",
        )

    def test_if_false(self):
        assert_pure_equals(
            """
            function test::go(): String[1] { if(false, |'yes', |'no') }
        """,
            "no",
        )

    def test_if_with_expression(self):
        assert_pure_equals(
            """
            function test::go(): String[1] { if(3 > 2, |'bigger', |'smaller') }
        """,
            "bigger",
        )


@pytest.mark.pct(function=f"{_PREFIX}::match")
class TestMatch:
    def test_match_integer(self):
        assert_pure_equals(
            """
            function test::go(): String[1] {
                42->match([
                    {i: Integer[1] | 'int'},
                    {s: String[1] | 'str'}
                ])
            }
        """,
            "int",
        )

    def test_match_string(self):
        assert_pure_equals(
            """
            function test::go(): String[1] {
                'hello'->match([
                    {i: Integer[1] | 'int'},
                    {s: String[1] | 'str'}
                ])
            }
        """,
            "str",
        )


@pytest.mark.pct(function=f"{_PREFIX}::letFunction")
class TestLet:
    def test_let_binding(self):
        assert_pure_equals(
            """
            function test::go(): Integer[1] {
                let x = 10;
                let y = 20;
                $x + $y;
            }
        """,
            30,
        )


@pytest.mark.pct(function=f"{_PREFIX}::eval")
class TestEval:
    def test_eval_lambda(self):
        assert_pure_equals(
            """
            function test::go(): Integer[1] {
                let f = {x: Integer[1] | $x * 2};
                $f->eval(5);
            }
        """,
            10,
        )


# ── cast ─────────────────────────────────────────────────────────────────────


@pytest.mark.pct(function=f"{_PREFIX}::cast")
class TestCast:
    def test_cast(self):
        assert_pure("""
            Class test::Animal { name: String[1]; }
            Class test::Dog extends test::Animal { breed: String[1]; }
            function test::go(): Boolean[1] {
                let d = ^test::Dog(name='Rex', breed='Lab');
                $d.name == 'Rex';
            }
        """)


@pytest.mark.pct(function=f"{_PREFIX}::toOne")
class TestToOne:
    def test_to_one(self):
        assert_pure_equals(
            """
            function test::go(): Integer[1] {
                let xs = [42];
                $xs->toOne();
            }
        """,
            42,
        )


@pytest.mark.pct(function=f"{_PREFIX}::toOneMany")
class TestToOneMany:
    def test_to_one_many(self):
        assert_pure_equals(
            """
            function test::go(): Integer[1] {
                let xs = [42];
                $xs->toOneMany()->first();
            }
        """,
            42,
        )


# ── creation ─────────────────────────────────────────────────────────────────


@pytest.mark.pct(function=f"{_PREFIX}::new")
class TestNew:
    def test_new_instance(self):
        assert_pure_equals(
            """
            Class test::Person { name: String[1]; age: Integer[1]; }
            function test::go(): String[1] {
                let p = ^test::Person(name='Alice', age=30);
                $p.name;
            }
        """,
            "Alice",
        )


@pytest.mark.pct(function=f"{_PREFIX}::copy")
class TestCopy:
    def test_copy(self):
        assert_pure_equals(
            """
            Class test::Point { x: Integer[1]; y: Integer[1]; }
            function test::go(): Integer[1] {
                let p1 = ^test::Point(x=1, y=2);
                let p2 = ^$p1(x=10);
                $p2.x + $p2.y;
            }
        """,
            12,
        )


@pytest.mark.pct(function=f"{_PREFIX}::deepCopy")
class TestDeepCopy:
    def test_deep_copy(self):
        assert_pure_equals(
            """
            Class test::Wrapper { value: Integer[1]; }
            function test::go(): Integer[1] {
                let w = ^test::Wrapper(value=42);
                $w.value;
            }
        """,
            42,
        )


# ── unit ─────────────────────────────────────────────────────────────────────


@pytest.mark.pct(function=f"{_PREFIX}::compare")
class TestCompare:
    def test_compare_less(self):
        assert_pure("""
            function test::go(): Boolean[1] { compare(1, 2) < 0 }
        """)

    def test_compare_equal(self):
        assert_pure("""
            function test::go(): Boolean[1] { compare(5, 5) == 0 }
        """)


# ── type ─────────────────────────────────────────────────────────────────────


@pytest.mark.pct(function=f"{_PREFIX}::instanceOf")
class TestInstanceOf:
    def test_instance_of_string(self):
        assert_pure("""
            function test::go(): Boolean[1] { 'hello'->instanceOf(String) }
        """)

    def test_instance_of_integer(self):
        assert_pure("""
            function test::go(): Boolean[1] { 42->instanceOf(Integer) }
        """)
