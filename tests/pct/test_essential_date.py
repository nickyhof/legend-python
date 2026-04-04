"""PCT tests for essential / date functions.

Tests: date, today, now, year, monthNumber, dayOfMonth, dayOfWeek,
       dayOfYear, hour, minute, second, weekOfYear,
       adjust, dateDiff, datePart, firstDayOfMonth, firstDayOfQuarter,
       firstDayOfWeek, firstDayOfYear, firstHourOfDay, firstMinuteOfHour,
       firstSecondOfMinute, firstMillisecondOfSecond,
       mostRecentDayOfWeek, previousDayOfWeek,
       hasYear, hasMonth, hasDay, hasHour, hasMinute, hasSecond, hasSubsecond
"""

from __future__ import annotations

import pytest

from tests.pct.conftest import assert_pure, assert_pure_equals

_PREFIX = "meta::pure::functions::date"


# ── creation ─────────────────────────────────────────────────────────────────


@pytest.mark.pct(function=f"{_PREFIX}::date")
class TestDate:
    def test_date_creation(self):
        assert_pure("""
            function test::go(): Boolean[1] { %2024-01-15 == %2024-01-15 }
        """)

    def test_datetime_creation(self):
        assert_pure("""
            function test::go(): Boolean[1] { %2024-01-15T10:30:00 == %2024-01-15T10:30:00 }
        """)


@pytest.mark.pct(function=f"{_PREFIX}::today")
class TestToday:
    def test_today_not_empty(self):
        assert_pure("""
            function test::go(): Boolean[1] { today()->hasYear() }
        """)


@pytest.mark.pct(function=f"{_PREFIX}::now")
class TestNow:
    def test_now_not_empty(self):
        assert_pure("""
            function test::go(): Boolean[1] { now()->hasYear() }
        """)


# ── extract ──────────────────────────────────────────────────────────────────


@pytest.mark.pct(function=f"{_PREFIX}::year")
class TestYear:
    def test_year(self):
        assert_pure_equals(
            """
            function test::go(): Integer[1] { %2024-06-15->year() }
        """,
            2024,
        )


@pytest.mark.pct(function=f"{_PREFIX}::monthNumber")
class TestMonthNumber:
    def test_month(self):
        assert_pure_equals(
            """
            function test::go(): Integer[1] { %2024-06-15->monthNumber() }
        """,
            6,
        )


@pytest.mark.pct(function=f"{_PREFIX}::dayOfMonth")
class TestDayOfMonth:
    def test_day(self):
        assert_pure_equals(
            """
            function test::go(): Integer[1] { %2024-06-15->dayOfMonth() }
        """,
            15,
        )


@pytest.mark.pct(function=f"{_PREFIX}::dayOfWeek")
class TestDayOfWeek:
    def test_day_of_week(self):
        assert_pure_equals(
            """
            function test::go(): String[1] { %2024-06-15->dayOfWeek() }
        """,
            "Saturday",
        )


@pytest.mark.pct(function=f"{_PREFIX}::dayOfYear")
class TestDayOfYear:
    def test_day_of_year(self):
        assert_pure_equals(
            """
            function test::go(): Integer[1] { %2024-01-15->dayOfYear() }
        """,
            15,
        )


@pytest.mark.pct(function=f"{_PREFIX}::hour")
class TestHour:
    def test_hour(self):
        assert_pure_equals(
            """
            function test::go(): Integer[1] { %2024-06-15T14:30:45->hour() }
        """,
            14,
        )


@pytest.mark.pct(function=f"{_PREFIX}::minute")
class TestMinute:
    def test_minute(self):
        assert_pure_equals(
            """
            function test::go(): Integer[1] { %2024-06-15T14:30:45->minute() }
        """,
            30,
        )


@pytest.mark.pct(function=f"{_PREFIX}::second")
class TestSecond:
    def test_second(self):
        assert_pure_equals(
            """
            function test::go(): Integer[1] { %2024-06-15T14:30:45->second() }
        """,
            45,
        )


@pytest.mark.pct(function=f"{_PREFIX}::weekOfYear")
class TestWeekOfYear:
    def test_week_of_year(self):
        assert_pure("""
            function test::go(): Boolean[1] { %2024-06-15->weekOfYear() > 0 }
        """)


# ── operation ────────────────────────────────────────────────────────────────


@pytest.mark.pct(function=f"{_PREFIX}::adjust")
class TestAdjust:
    def test_adjust_days(self):
        assert_pure("""
            function test::go(): Boolean[1] { adjust(%2024-01-15, 5, 'DAYS') == %2024-01-20 }
        """)

    def test_adjust_months(self):
        assert_pure("""
            function test::go(): Boolean[1] { adjust(%2024-01-15, 1, 'MONTHS') == %2024-02-15 }
        """)


@pytest.mark.pct(function=f"{_PREFIX}::dateDiff")
class TestDateDiff:
    def test_date_diff_days(self):
        assert_pure_equals(
            """
            function test::go(): Integer[1] { dateDiff(%2024-01-20, %2024-01-15, 'DAYS') }
        """,
            5,
        )


@pytest.mark.pct(function=f"{_PREFIX}::datePart")
class TestDatePart:
    def test_date_part(self):
        assert_pure("""
            function test::go(): Boolean[1] { datePart(%2024-06-15T14:30:00) == %2024-06-15 }
        """)


@pytest.mark.pct(function=f"{_PREFIX}::firstDayOfMonth")
class TestFirstDayOfMonth:
    def test_first_day_of_month(self):
        assert_pure("""
            function test::go(): Boolean[1] { firstDayOfMonth(%2024-06-15) == %2024-06-01 }
        """)


@pytest.mark.pct(function=f"{_PREFIX}::firstDayOfQuarter")
class TestFirstDayOfQuarter:
    def test_q2(self):
        assert_pure("""
            function test::go(): Boolean[1] { firstDayOfQuarter(%2024-06-15) == %2024-04-01 }
        """)


@pytest.mark.pct(function=f"{_PREFIX}::firstDayOfWeek")
class TestFirstDayOfWeek:
    def test_first_day_of_week(self):
        assert_pure("""
            function test::go(): Boolean[1] { firstDayOfWeek(%2024-06-15)->dayOfMonth() >= 1 }
        """)


@pytest.mark.pct(function=f"{_PREFIX}::firstDayOfYear")
class TestFirstDayOfYear:
    def test_first_day_of_year(self):
        assert_pure("""
            function test::go(): Boolean[1] { firstDayOfYear(%2024-06-15) == %2024-01-01 }
        """)


@pytest.mark.pct(function=f"{_PREFIX}::firstHourOfDay")
class TestFirstHourOfDay:
    def test_first_hour(self):
        assert_pure("""
            function test::go(): Boolean[1] { firstHourOfDay(%2024-06-15T14:30:00)->hour() == 0 }
        """)


@pytest.mark.pct(function=f"{_PREFIX}::firstMinuteOfHour")
class TestFirstMinuteOfHour:
    def test_first_minute(self):
        assert_pure("""
            function test::go(): Boolean[1] { firstMinuteOfHour(%2024-06-15T14:30:00)->minute() == 0 }
        """)


@pytest.mark.pct(function=f"{_PREFIX}::firstSecondOfMinute")
class TestFirstSecondOfMinute:
    def test_first_second(self):
        assert_pure("""
            function test::go(): Boolean[1] { firstSecondOfMinute(%2024-06-15T14:30:45)->second() == 0 }
        """)


@pytest.mark.pct(function=f"{_PREFIX}::firstMillisecondOfSecond")
class TestFirstMillisecondOfSecond:
    def test_first_millisecond(self):
        assert_pure("""
            function test::go(): Boolean[1] { firstMillisecondOfSecond(%2024-06-15T14:30:45)->second() == 45 }
        """)


@pytest.mark.pct(function=f"{_PREFIX}::mostRecentDayOfWeek")
class TestMostRecentDayOfWeek:
    def test_most_recent(self):
        assert_pure("""
            function test::go(): Boolean[1] { mostRecentDayOfWeek(%2024-06-15, 'Monday')->dayOfMonth() <= 15 }
        """)


@pytest.mark.pct(function=f"{_PREFIX}::previousDayOfWeek")
class TestPreviousDayOfWeek:
    def test_previous(self):
        assert_pure("""
            function test::go(): Boolean[1] { previousDayOfWeek(%2024-06-15, 'Monday')->dayOfMonth() < 15 }
        """)


# ── has ──────────────────────────────────────────────────────────────────────


@pytest.mark.pct(function=f"{_PREFIX}::hasYear")
class TestHasYear:
    def test_has_year(self):
        assert_pure("""
            function test::go(): Boolean[1] { %2024-06-15->hasYear() }
        """)


@pytest.mark.pct(function=f"{_PREFIX}::hasMonth")
class TestHasMonth:
    def test_has_month_true(self):
        assert_pure("""
            function test::go(): Boolean[1] { %2024-06-15->hasMonth() }
        """)


@pytest.mark.pct(function=f"{_PREFIX}::hasDay")
class TestHasDay:
    def test_has_day(self):
        assert_pure("""
            function test::go(): Boolean[1] { %2024-06-15->hasDay() }
        """)


@pytest.mark.pct(function=f"{_PREFIX}::hasHour")
class TestHasHour:
    def test_has_hour(self):
        assert_pure("""
            function test::go(): Boolean[1] { %2024-06-15T14:30:00->hasHour() }
        """)


@pytest.mark.pct(function=f"{_PREFIX}::hasMinute")
class TestHasMinute:
    def test_has_minute(self):
        assert_pure("""
            function test::go(): Boolean[1] { %2024-06-15T14:30:00->hasMinute() }
        """)


@pytest.mark.pct(function=f"{_PREFIX}::hasSecond")
class TestHasSecond:
    def test_has_second(self):
        assert_pure("""
            function test::go(): Boolean[1] { %2024-06-15T14:30:45->hasSecond() }
        """)


@pytest.mark.pct(function=f"{_PREFIX}::hasSubsecond")
class TestHasSubsecond:
    def test_has_subsecond(self):
        assert_pure("""
            function test::go(): Boolean[1] { %2024-06-15T14:30:45.123000->hasSubsecond() }
        """)
