"""Tests for DuckDB connection implementation."""
# ruff: noqa: E402

from __future__ import annotations

import pytest

duckdb = pytest.importorskip("duckdb")

from legend.core.m3.generic_types import GenericType
from legend.core.m3.multiplicity import PURE_ONE, ZERO_ONE
from legend.core.m3.properties import Property
from legend.core.m3.types import Class, PrimitiveType
from legend.store.relational.connection import DuckDBConnection
from legend.store.relational.table_manager import TableManager
from legend.tds.columns import TdsColumn, TdsColumnType
from legend.tds.frame import TdsFrame

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_primitive(name: str) -> PrimitiveType:
    return PrimitiveType(name=name)


def _make_generic(prim: PrimitiveType) -> GenericType:
    return GenericType(raw_type=prim)


def _make_person_class() -> Class:
    string_type = _make_primitive("String")
    int_type = _make_primitive("Integer")
    bool_type = _make_primitive("Boolean")

    cls = Class(name="Person")
    cls.properties = [
        Property(name="name", generic_type=_make_generic(string_type), multiplicity=PURE_ONE),
        Property(name="age", generic_type=_make_generic(int_type), multiplicity=PURE_ONE),
        Property(name="active", generic_type=_make_generic(bool_type), multiplicity=ZERO_ONE),
    ]
    return cls


# ---------------------------------------------------------------------------
# DuckDBConnection basic tests
# ---------------------------------------------------------------------------


class TestDuckDBConnection:
    def test_creates_in_memory_database(self) -> None:
        conn = DuckDBConnection()
        result = conn.execute_sql("SELECT 1 AS val")
        assert result.columns == ["val"]
        assert result.rows == [[1]]
        conn.close()

    def test_execute_ddl_create_table(self) -> None:
        conn = DuckDBConnection()
        conn.execute_sql("CREATE TABLE test_table (id INTEGER PRIMARY KEY, name TEXT)")
        result = conn.execute_sql("SELECT table_name FROM information_schema.tables WHERE table_name='test_table'")
        assert result.rows == [["test_table"]]
        conn.close()

    def test_execute_insert_and_select(self) -> None:
        conn = DuckDBConnection()
        conn.execute_sql("CREATE TABLE items (id INTEGER, label TEXT)")
        conn.execute_sql("INSERT INTO items (id, label) VALUES (?, ?)", [1, "alpha"])
        conn.execute_sql("INSERT INTO items (id, label) VALUES (?, ?)", [2, "beta"])
        result = conn.execute_sql("SELECT id, label FROM items ORDER BY id")
        assert result.columns == ["id", "label"]
        assert result.rows == [[1, "alpha"], [2, "beta"]]
        conn.close()

    def test_result_columns_and_rows(self) -> None:
        conn = DuckDBConnection()
        conn.execute_sql("CREATE TABLE people (name TEXT, age INTEGER)")
        conn.execute_sql("INSERT INTO people VALUES (?, ?)", ["Alice", 30])
        conn.execute_sql("INSERT INTO people VALUES (?, ?)", ["Bob", 25])
        result = conn.execute_sql("SELECT name, age FROM people ORDER BY age")
        assert result.columns == ["name", "age"]
        assert len(result.rows) == 2
        assert result.rows[0] == ["Bob", 25]
        assert result.rows[1] == ["Alice", 30]
        conn.close()

    def test_execute_raw(self) -> None:
        conn = DuckDBConnection()
        conn.execute_raw("CREATE TABLE raw_test (x INTEGER)")
        conn.execute_raw("INSERT INTO raw_test VALUES (42)")
        result = conn.execute_sql("SELECT x FROM raw_test")
        assert result.rows == [[42]]
        conn.close()


# ---------------------------------------------------------------------------
# TableManager with DuckDBConnection
# ---------------------------------------------------------------------------


class TestTableManagerDuckDB:
    def test_create_table_from_class(self) -> None:
        conn = DuckDBConnection()
        mgr = TableManager(conn)
        cls = _make_person_class()
        table_name = mgr.create_table(cls)
        assert table_name == "Person"
        assert mgr.table_exists("Person")
        conn.close()

    def test_insert_and_query_instances(self) -> None:
        conn = DuckDBConnection()
        mgr = TableManager(conn)
        cls = _make_person_class()
        mgr.create_table(cls)
        count = mgr.insert_instances(
            cls,
            [
                {"name": "Alice", "age": 30, "active": True},
                {"name": "Bob", "age": 25, "active": False},
            ],
        )
        assert count == 2
        result = conn.execute_sql('SELECT * FROM "Person" ORDER BY "age"')
        assert result.columns == ["name", "age", "active"]
        assert result.rows[0][0] == "Bob"
        assert result.rows[1][0] == "Alice"
        conn.close()

    def test_drop_table(self) -> None:
        conn = DuckDBConnection()
        mgr = TableManager(conn)
        cls = _make_person_class()
        mgr.create_table(cls)
        assert mgr.table_exists("Person")
        mgr.drop_table("Person")
        assert not mgr.table_exists("Person")
        conn.close()


# ---------------------------------------------------------------------------
# TdsFrame.execute with DuckDB
# ---------------------------------------------------------------------------


class TestTdsFrameDuckDB:
    @pytest.fixture
    def duckdb_conn(self) -> duckdb.DuckDBPyConnection:
        """Create a raw duckdb connection with test data (for TdsFrame.execute)."""
        conn = duckdb.connect(":memory:")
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
        return conn

    def _person_frame(self) -> TdsFrame:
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

    def test_select_all(self, duckdb_conn: duckdb.DuckDBPyConnection) -> None:
        result = self._person_frame().execute(duckdb_conn)
        assert len(result.rows) == 5
        assert len(result.columns) == 5

    def test_filter(self, duckdb_conn: duckdb.DuckDBPyConnection) -> None:
        frame = self._person_frame().filter(lambda r: r.age > 30)
        result = frame.execute(duckdb_conn)
        assert len(result.rows) == 2
        ages = [row[2] for row in result.rows]
        assert all(a > 30 for a in ages)

    def test_sort_and_limit(self, duckdb_conn: duckdb.DuckDBPyConnection) -> None:
        frame = self._person_frame().sort("age").limit(3)
        result = frame.execute(duckdb_conn)
        assert len(result.rows) == 3
        ages = [row[2] for row in result.rows]
        assert ages == sorted(ages)

    def test_distinct(self, duckdb_conn: duckdb.DuckDBPyConnection) -> None:
        frame = self._person_frame().select(["city"]).distinct()
        result = frame.execute(duckdb_conn)
        cities = [row[0] for row in result.rows]
        assert len(cities) == len(set(cities))
