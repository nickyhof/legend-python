"""Tests for TDS query optimizer."""

from __future__ import annotations

import sqlite3

import pytest

from legend.tds.aggregations import agg_avg, agg_count
from legend.tds.columns import TdsColumn, TdsColumnType
from legend.tds.frame import (
    DistinctOp,
    FilterOp,
    LimitOp,
    SelectOp,
    TdsFrame,
)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

_COLUMNS = [
    TdsColumn("firstName", TdsColumnType.STRING),
    TdsColumn("lastName", TdsColumnType.STRING),
    TdsColumn("age", TdsColumnType.INTEGER),
    TdsColumn("city", TdsColumnType.STRING),
    TdsColumn("active", TdsColumnType.INTEGER),
]

_COL_NAMES = [c.name for c in _COLUMNS]


def _person_frame() -> TdsFrame:
    return TdsFrame.from_table("person", list(_COLUMNS))


@pytest.fixture
def db() -> sqlite3.Connection:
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


# ---------------------------------------------------------------------------
# Predicate pushdown
# ---------------------------------------------------------------------------


class TestPredicatePushdown:
    def test_filter_pushed_before_select(self) -> None:
        """A filter after a select should be pushed before the select
        when the filter only references columns in the select."""
        frame = _person_frame().select(["firstName", "age"]).filter(lambda r: r.age > 30)
        optimized = frame.optimize()
        ops = optimized._operations
        # Filter should now come before the select
        assert isinstance(ops[0], FilterOp)
        assert isinstance(ops[1], SelectOp)

    def test_filter_not_pushed_when_column_missing(self) -> None:
        """Filter referencing a column NOT in the preceding select stays put."""
        frame = _person_frame().select(["firstName"]).filter(lambda r: r.age > 30)
        optimized = frame.optimize()
        ops = optimized._operations
        # Order should remain: select then filter (cannot push)
        assert isinstance(ops[0], SelectOp)
        assert isinstance(ops[1], FilterOp)

    def test_pushdown_through_multiple_selects(self) -> None:
        """Filter should push through merged selects."""
        frame = (
            _person_frame()
            .select(["firstName", "age", "city"])
            .select(["firstName", "age"])
            .filter(lambda r: r.age > 30)
        )
        optimized = frame.optimize()
        # Consecutive selects get merged, then filter pushed before the merged select
        filter_indices = [i for i, op in enumerate(optimized._operations) if isinstance(op, FilterOp)]
        select_indices = [i for i, op in enumerate(optimized._operations) if isinstance(op, SelectOp)]
        assert filter_indices[0] < select_indices[0]


# ---------------------------------------------------------------------------
# Projection pruning (merge selects)
# ---------------------------------------------------------------------------


class TestProjectionMerging:
    def test_consecutive_selects_merged(self) -> None:
        """Two consecutive selects should merge to intersection."""
        frame = _person_frame().select(["firstName", "age", "city"]).select(["firstName", "city"])
        optimized = frame.optimize()
        select_ops = [op for op in optimized._operations if isinstance(op, SelectOp)]
        assert len(select_ops) == 1
        assert set(select_ops[0].column_names) == {"firstName", "city"}

    def test_select_after_group_by_pruned(self) -> None:
        """Select after group_by should only keep valid columns."""
        frame = _person_frame().group_by(["city"], [agg_count(alias="cnt")]).select(["city", "cnt", "bogus"])
        optimized = frame.optimize()
        select_ops = [op for op in optimized._operations if isinstance(op, SelectOp)]
        assert len(select_ops) == 1
        assert "bogus" not in select_ops[0].column_names
        assert set(select_ops[0].column_names) == {"city", "cnt"}


# ---------------------------------------------------------------------------
# Redundant distinct removal
# ---------------------------------------------------------------------------


class TestRedundantDistinct:
    def test_consecutive_distincts_collapsed(self) -> None:
        """Two consecutive distinct ops should collapse to one."""
        frame = _person_frame().distinct().distinct()
        optimized = frame.optimize()
        distinct_ops = [op for op in optimized._operations if isinstance(op, DistinctOp)]
        assert len(distinct_ops) == 1

    def test_triple_distinct(self) -> None:
        frame = _person_frame().distinct().distinct().distinct()
        optimized = frame.optimize()
        distinct_ops = [op for op in optimized._operations if isinstance(op, DistinctOp)]
        assert len(distinct_ops) == 1


# ---------------------------------------------------------------------------
# Consecutive limit merging
# ---------------------------------------------------------------------------


class TestLimitMerging:
    def test_consecutive_limits_keep_smaller(self) -> None:
        frame = _person_frame().limit(10).limit(5)
        optimized = frame.optimize()
        limit_ops = [op for op in optimized._operations if isinstance(op, LimitOp)]
        assert len(limit_ops) == 1
        assert limit_ops[0].count == 5

    def test_consecutive_limits_second_larger(self) -> None:
        frame = _person_frame().limit(3).limit(10)
        optimized = frame.optimize()
        limit_ops = [op for op in optimized._operations if isinstance(op, LimitOp)]
        assert len(limit_ops) == 1
        assert limit_ops[0].count == 3


# ---------------------------------------------------------------------------
# Complex chain optimization
# ---------------------------------------------------------------------------


class TestComplexChain:
    def test_complex_chain(self) -> None:
        """A complex chain exercises multiple optimizations together."""
        frame = (
            _person_frame()
            .select(["firstName", "age", "city"])
            .filter(lambda r: r.age > 25)
            .select(["firstName", "age"])
            .distinct()
            .distinct()
            .limit(20)
            .limit(10)
        )
        optimized = frame.optimize()
        ops = optimized._operations
        # Consecutive selects merged, filter pushed down, duplicate distinct removed,
        # limits merged
        distinct_count = sum(1 for op in ops if isinstance(op, DistinctOp))
        limit_count = sum(1 for op in ops if isinstance(op, LimitOp))
        select_count = sum(1 for op in ops if isinstance(op, SelectOp))
        assert distinct_count == 1
        assert limit_count == 1
        assert select_count == 1
        # Limits should have been merged to 10
        limit_op = next(op for op in ops if isinstance(op, LimitOp))
        assert limit_op.count == 10

    def test_identity_select_removed(self) -> None:
        """A select that picks all base columns (as first op) is removed."""
        frame = _person_frame().select(["firstName", "lastName", "age", "city", "active"])
        optimized = frame.optimize()
        select_ops = [op for op in optimized._operations if isinstance(op, SelectOp)]
        assert len(select_ops) == 0


# ---------------------------------------------------------------------------
# Optimized SQL equivalence (execute against SQLite)
# ---------------------------------------------------------------------------


class TestOptimizedEquivalence:
    """Run both unoptimized and optimized queries and verify same results."""

    def test_filter_select_equivalence(self, db: sqlite3.Connection) -> None:
        frame = _person_frame().select(["firstName", "age"]).filter(lambda r: r.age > 30)
        unopt = frame.execute(db)
        opt = frame.optimize().execute(db)
        assert sorted([tuple(r) for r in unopt.rows]) == sorted([tuple(r) for r in opt.rows])

    def test_chained_equivalence(self, db: sqlite3.Connection) -> None:
        frame = (
            _person_frame()
            .select(["firstName", "age", "city"])
            .filter(lambda r: r.age > 25)
            .select(["firstName", "age"])
            .sort("age")
            .limit(10)
            .limit(3)
        )
        unopt = frame.execute(db)
        opt = frame.optimize().execute(db)
        # For sorted results, order matters
        assert [tuple(r) for r in unopt.rows] == [tuple(r) for r in opt.rows]

    def test_distinct_equivalence(self, db: sqlite3.Connection) -> None:
        frame = _person_frame().select(["city"]).distinct().distinct()
        unopt = frame.execute(db)
        opt = frame.optimize().execute(db)
        assert sorted([tuple(r) for r in unopt.rows]) == sorted([tuple(r) for r in opt.rows])

    def test_group_by_select_equivalence(self, db: sqlite3.Connection) -> None:
        frame = (
            _person_frame()
            .group_by(["city"], [agg_count(alias="cnt"), agg_avg("age", alias="avg_age")])
            .select(["city", "cnt"])
        )
        unopt = frame.execute(db)
        opt = frame.optimize().execute(db)
        assert sorted([tuple(r) for r in unopt.rows]) == sorted([tuple(r) for r in opt.rows])

    def test_to_sql_optimize_flag(self, db: sqlite3.Connection) -> None:
        """The to_sql(optimize=True) flag should produce valid SQL."""
        frame = _person_frame().select(["firstName", "age"]).filter(lambda r: r.age > 30).limit(10).limit(5)
        sql_opt = frame.to_sql(optimize=True)
        cursor = db.execute(sql_opt)
        rows = cursor.fetchall()
        assert len(rows) == 2  # Charlie (35) and Eve (40)
