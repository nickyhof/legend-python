"""PCT tests for essential / string functions.

Tests: contains, startsWith, endsWith, matches, indexOf, lastIndexOf,
       length, parseInteger, parseFloat, parseBoolean, parseDate, parseDecimal,
       substring, split, chunk, toString, toRepresentation, format,
       plus, toLower, toUpper, trim, ltrim, rtrim, replace,
       repeatString, reverseString, lpad, rpad, isAlphaNumeric, isDigit
"""

from __future__ import annotations

import pytest

from tests.pct.conftest import assert_pure, assert_pure_equals

_PREFIX = "meta::pure::functions::string"


# ── boolean ──────────────────────────────────────────────────────────────────


@pytest.mark.pct(function=f"{_PREFIX}::contains")
class TestStringContains:
    def test_contains_true(self):
        assert_pure("""
            function test::go(): Boolean[1] { 'hello world'->contains('world') }
        """)

    def test_contains_false(self):
        assert_pure("""
            function test::go(): Boolean[1] { 'hello world'->contains('xyz') == false }
        """)


@pytest.mark.pct(function=f"{_PREFIX}::startsWith")
class TestStartsWith:
    def test_starts_with(self):
        assert_pure("""
            function test::go(): Boolean[1] { 'hello'->startsWith('hel') }
        """)


@pytest.mark.pct(function=f"{_PREFIX}::endsWith")
class TestEndsWith:
    def test_ends_with(self):
        assert_pure("""
            function test::go(): Boolean[1] { 'hello'->endsWith('llo') }
        """)


@pytest.mark.pct(function=f"{_PREFIX}::matches")
class TestMatches:
    def test_matches(self):
        assert_pure("""
            function test::go(): Boolean[1] { 'abc123'->matches('[a-z]+[0-9]+') }
        """)


@pytest.mark.pct(function=f"{_PREFIX}::isAlphaNumeric")
class TestIsAlphaNumeric:
    def test_alphanumeric(self):
        assert_pure("""
            function test::go(): Boolean[1] { isAlphaNumeric('abc123') }
        """)


@pytest.mark.pct(function=f"{_PREFIX}::isDigit")
class TestIsDigit:
    def test_digit(self):
        assert_pure("""
            function test::go(): Boolean[1] { isDigit('12345') }
        """)


# ── index ────────────────────────────────────────────────────────────────────


@pytest.mark.pct(function=f"{_PREFIX}::indexOf")
class TestStringIndexOf:
    def test_index_of(self):
        assert_pure_equals(
            """
            function test::go(): Integer[1] { 'hello'->indexOf('ll') }
        """,
            2,
        )


@pytest.mark.pct(function=f"{_PREFIX}::lastIndexOf")
class TestLastIndexOf:
    def test_last_index_of(self):
        assert_pure_equals(
            """
            function test::go(): Integer[1] { 'hello world hello'->lastIndexOf('hello') }
        """,
            12,
        )


# ── length ───────────────────────────────────────────────────────────────────


@pytest.mark.pct(function=f"{_PREFIX}::length")
class TestLength:
    def test_length(self):
        assert_pure_equals(
            """
            function test::go(): Integer[1] { 'hello'->length() }
        """,
            5,
        )

    def test_empty(self):
        assert_pure_equals(
            """
            function test::go(): Integer[1] { ''->length() }
        """,
            0,
        )


# ── parse ────────────────────────────────────────────────────────────────────


@pytest.mark.pct(function=f"{_PREFIX}::parseInteger")
class TestParseInteger:
    def test_parse_integer(self):
        assert_pure_equals(
            """
            function test::go(): Integer[1] { parseInteger('42') }
        """,
            42,
        )


@pytest.mark.pct(function=f"{_PREFIX}::parseFloat")
class TestParseFloat:
    def test_parse_float(self):
        assert_pure_equals(
            """
            function test::go(): Float[1] { parseFloat('3.14') }
        """,
            3.14,
        )


@pytest.mark.pct(function=f"{_PREFIX}::parseBoolean")
class TestParseBoolean:
    def test_parse_boolean(self):
        assert_pure("""
            function test::go(): Boolean[1] { parseBoolean('true') }
        """)


@pytest.mark.pct(function=f"{_PREFIX}::parseDecimal")
class TestParseDecimal:
    def test_parse_decimal(self):
        assert_pure_equals(
            """
            function test::go(): Decimal[1] { parseDecimal('3.14') }
        """,
            3.14,
        )


@pytest.mark.pct(function=f"{_PREFIX}::parseDate")
class TestParseDate:
    def test_parse_date(self):
        assert_pure("""
            function test::go(): Boolean[1] { parseDate('2024-01-15') == %2024-01-15 }
        """)


# ── slice ────────────────────────────────────────────────────────────────────


@pytest.mark.pct(function=f"{_PREFIX}::substring")
class TestSubstring:
    def test_substring(self):
        assert_pure_equals(
            """
            function test::go(): String[1] { 'hello world'->substring(0, 5) }
        """,
            "hello",
        )


# ── split ────────────────────────────────────────────────────────────────────


@pytest.mark.pct(function=f"{_PREFIX}::split")
class TestSplit:
    def test_split(self):
        assert_pure_equals(
            """
            function test::go(): Integer[1] { 'a,b,c'->split(',')->size() }
        """,
            3,
        )


@pytest.mark.pct(function=f"{_PREFIX}::chunk")
class TestChunk:
    def test_chunk(self):
        assert_pure_equals(
            """
            function test::go(): Integer[1] { 'abcdef'->chunk(2)->size() }
        """,
            3,
        )


# ── toString ─────────────────────────────────────────────────────────────────


@pytest.mark.pct(function=f"{_PREFIX}::toString")
class TestToString:
    def test_integer_to_string(self):
        assert_pure_equals(
            """
            function test::go(): String[1] { 42->toString() }
        """,
            "42",
        )


@pytest.mark.pct(function=f"{_PREFIX}::toRepresentation")
class TestToRepresentation:
    def test_string_repr(self):
        assert_pure_equals(
            """
            function test::go(): String[1] { 'hello'->toRepresentation() }
        """,
            "'hello'",
        )


@pytest.mark.pct(function=f"{_PREFIX}::format")
class TestFormat:
    def test_format(self):
        assert_pure_equals(
            """
            function test::go(): String[1] { format('Hello %s, you are %d', ['World', 42]) }
        """,
            "Hello World, you are 42",
        )


# ── transformation ───────────────────────────────────────────────────────────


@pytest.mark.pct(function=f"{_PREFIX}::plus")
class TestStringPlus:
    def test_concatenation(self):
        assert_pure_equals(
            """
            function test::go(): String[1] { 'hello' + ' ' + 'world' }
        """,
            "hello world",
        )


@pytest.mark.pct(function=f"{_PREFIX}::toLower")
class TestToLower:
    def test_to_lower(self):
        assert_pure_equals(
            """
            function test::go(): String[1] { 'HELLO'->toLower() }
        """,
            "hello",
        )


@pytest.mark.pct(function=f"{_PREFIX}::toUpper")
class TestToUpper:
    def test_to_upper(self):
        assert_pure_equals(
            """
            function test::go(): String[1] { 'hello'->toUpper() }
        """,
            "HELLO",
        )


@pytest.mark.pct(function=f"{_PREFIX}::trim")
class TestTrim:
    def test_trim(self):
        assert_pure_equals(
            """
            function test::go(): String[1] { '  hello  '->trim() }
        """,
            "hello",
        )


@pytest.mark.pct(function=f"{_PREFIX}::ltrim")
class TestLtrim:
    def test_ltrim(self):
        assert_pure_equals(
            """
            function test::go(): String[1] { '  hello  '->ltrim() }
        """,
            "hello  ",
        )


@pytest.mark.pct(function=f"{_PREFIX}::rtrim")
class TestRtrim:
    def test_rtrim(self):
        assert_pure_equals(
            """
            function test::go(): String[1] { '  hello  '->rtrim() }
        """,
            "  hello",
        )


@pytest.mark.pct(function=f"{_PREFIX}::replace")
class TestReplace:
    def test_replace(self):
        assert_pure_equals(
            """
            function test::go(): String[1] { 'hello world'->replace('world', 'there') }
        """,
            "hello there",
        )


@pytest.mark.pct(function=f"{_PREFIX}::repeatString")
class TestRepeatString:
    def test_repeat(self):
        assert_pure_equals(
            """
            function test::go(): String[1] { repeatString('ab', 3) }
        """,
            "ababab",
        )


@pytest.mark.pct(function=f"{_PREFIX}::reverseString")
class TestReverseString:
    def test_reverse(self):
        assert_pure_equals(
            """
            function test::go(): String[1] { reverseString('hello') }
        """,
            "olleh",
        )


@pytest.mark.pct(function=f"{_PREFIX}::lpad")
class TestLpad:
    def test_lpad(self):
        assert_pure_equals(
            """
            function test::go(): String[1] { lpad('hi', 5, ' ') }
        """,
            "   hi",
        )


@pytest.mark.pct(function=f"{_PREFIX}::rpad")
class TestRpad:
    def test_rpad(self):
        assert_pure_equals(
            """
            function test::go(): String[1] { rpad('hi', 5, ' ') }
        """,
            "hi   ",
        )
