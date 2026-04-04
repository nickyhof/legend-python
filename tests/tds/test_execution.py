"""Tests for TDS execution against an in-memory SQLite database."""

from __future__ import annotations

import sqlite3

import pytest

from legend.tds.aggregations import agg_avg, agg_count, agg_max, agg_min, agg_sum
from legend.tds.columns import TdsColumn, TdsColumnType
from legend.tds.frame import TdsFrame


@pytest.fixture
def db() -> sqlite3.Connection:
    """Create an in-memory SQLite database with test data."""
    conn = sqlite3.connect(":memory:")
    conn.execute(
        """
        CREATE TABLE person (
            firstName TEXT,
            lastName TEXT,
            age INTEGER,
            city TEXT,
            active INTEGER
        )
        """
    )
    conn.executemany(
        "INSERT INTO person VALUES (?, ?, ?, ?, ?)",
        [
            ("Alice", "Smith", 30, "NYC", 1),
            ("Bob", "Jones", 25, "LA", 1),
            ("Charlie", "Brown", 35, "NYC", 0),
            ("Diana", "Prince", 28, "LA", 1),
            ("Eve", "Davis", 40, "NYC", 0),
        ],
    )
    conn.commit()
    return conn


def _person_frame() -> TdsFrame:
    return TdsFrame.from_table(
        "person",
        [
            TdsColumn("firstName", TdsColumnType.STRING),
            TdsColumn("lastName", TdsColumnType.STRING),
            TdsColumn("age", TdsColumnType.INTEGER),
            TdsColumn("city", TdsColumnType.STRING),
            TdsColumn("active", TdsColumnType.INTEGER),
        ],
    )


class TestExecution:
    def test_select_all(self, db: sqlite3.Connection) -> None:
        frame = _person_frame()
        result = frame.execute(db)
        assert len(result.rows) == 5
        assert len(result.columns) == 5

    def test_filter(self, db: sqlite3.Connection) -> None:
        frame = _person_frame().filter(lambda r: r.age > 30)
        result = frame.execute(db)
        assert len(result.rows) == 2
        ages = [row[2] for row in result.rows]
        assert all(a > 30 for a in ages)

    def test_select_columns(self, db: sqlite3.Connection) -> None:
        frame = _person_frame().select(["firstName", "age"])
        result = frame.execute(db)
        assert len(result.columns) == 2
        assert result.columns[0].name == "firstName"
        assert result.columns[1].name == "age"

    def test_sort(self, db: sqlite3.Connection) -> None:
        frame = _person_frame().sort("age")
        result = frame.execute(db)
        ages = [row[2] for row in result.rows]
        assert ages == sorted(ages)

    def test_sort_desc(self, db: sqlite3.Connection) -> None:
        frame = _person_frame().sort("age", ascending=False)
        result = frame.execute(db)
        ages = [row[2] for row in result.rows]
        assert ages == sorted(ages, reverse=True)

    def test_limit(self, db: sqlite3.Connection) -> None:
        frame = _person_frame().limit(3)
        result = frame.execute(db)
        assert len(result.rows) == 3

    def test_distinct(self, db: sqlite3.Connection) -> None:
        frame = _person_frame().select(["city"]).distinct()
        result = frame.execute(db)
        cities = [row[0] for row in result.rows]
        assert len(cities) == len(set(cities))

    def test_group_by_count(self, db: sqlite3.Connection) -> None:
        frame = _person_frame().group_by(["city"], [agg_count(alias="cnt")])
        result = frame.execute(db)
        dicts = result.to_dicts()
        city_counts = {d["city"]: d["cnt"] for d in dicts}
        assert city_counts["NYC"] == 3
        assert city_counts["LA"] == 2

    def test_group_by_avg(self, db: sqlite3.Connection) -> None:
        frame = _person_frame().group_by(["city"], [agg_avg("age", alias="avg_age")])
        result = frame.execute(db)
        dicts = result.to_dicts()
        nyc = next(d for d in dicts if d["city"] == "NYC")
        assert nyc["avg_age"] == 35.0  # (30 + 35 + 40) / 3

    def test_group_by_sum(self, db: sqlite3.Connection) -> None:
        frame = _person_frame().group_by(["city"], [agg_sum("age", alias="total")])
        result = frame.execute(db)
        dicts = result.to_dicts()
        nyc = next(d for d in dicts if d["city"] == "NYC")
        assert nyc["total"] == 105  # 30 + 35 + 40

    def test_group_by_min_max(self, db: sqlite3.Connection) -> None:
        frame = _person_frame().group_by(
            ["city"],
            [agg_min("age", alias="youngest"), agg_max("age", alias="oldest")],
        )
        result = frame.execute(db)
        dicts = result.to_dicts()
        nyc = next(d for d in dicts if d["city"] == "NYC")
        assert nyc["youngest"] == 30
        assert nyc["oldest"] == 40

    def test_chained_filter_sort_limit(self, db: sqlite3.Connection) -> None:
        frame = _person_frame().filter(lambda r: r.active == 1).sort("age").limit(2)
        result = frame.execute(db)
        assert len(result.rows) == 2
        # Should be the two youngest active people: Bob (25) and Diana (28)
        ages = [row[2] for row in result.rows]
        assert ages == [25, 28]

    def test_to_dicts(self, db: sqlite3.Connection) -> None:
        frame = _person_frame().select(["firstName", "age"]).limit(1)
        result = frame.execute(db)
        dicts = result.to_dicts()
        assert len(dicts) == 1
        assert "firstName" in dicts[0]
        assert "age" in dicts[0]

    def test_to_csv(self, db: sqlite3.Connection) -> None:
        frame = _person_frame().select(["firstName"]).limit(2)
        result = frame.execute(db)
        csv_str = result.to_csv()
        lines = csv_str.strip().splitlines()
        assert lines[0].strip() == "firstName"
        assert len(lines) == 3  # header + 2 rows

    def test_column_values(self, db: sqlite3.Connection) -> None:
        frame = _person_frame().sort("age").limit(3)
        result = frame.execute(db)
        ages = result.column_values("age")
        assert ages == [25, 28, 30]

    def test_extend(self, db: sqlite3.Connection) -> None:
        frame = _person_frame().extend("nameUpper", lambda r: r.firstName.upper())
        result = frame.execute(db)
        # Find the nameUpper column
        names_upper = result.column_values("nameUpper")
        assert "ALICE" in names_upper
        assert "BOB" in names_upper

    def test_filter_with_string_ops(self, db: sqlite3.Connection) -> None:
        frame = _person_frame().filter(lambda r: r.firstName.starts_with("A"))
        result = frame.execute(db)
        assert len(result.rows) == 1
        assert result.rows[0][0] == "Alice"

    def test_join(self, db: sqlite3.Connection) -> None:
        # Create a second table
        db.execute("CREATE TABLE city (name TEXT, state TEXT)")
        db.executemany(
            "INSERT INTO city VALUES (?, ?)",
            [("NYC", "NY"), ("LA", "CA")],
        )
        db.commit()

        left = _person_frame().select(["firstName", "city"])
        right = TdsFrame.from_table(
            "city",
            [TdsColumn("name", TdsColumnType.STRING), TdsColumn("state", TdsColumnType.STRING)],
        )
        frame = left.join(right, lambda lft, r: lft.city == r.name)
        result = frame.execute(db)
        assert len(result.rows) == 5
