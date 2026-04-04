"""Tests for PostgreSQL connection implementation."""
# ruff: noqa: E402

from __future__ import annotations

import pytest

psycopg = pytest.importorskip("psycopg")

from legend.core.m3.generic_types import GenericType
from legend.core.m3.multiplicity import PURE_ONE, ZERO_ONE
from legend.core.m3.properties import Property
from legend.core.m3.types import Class, PrimitiveType
from legend.store.relational.connection import PostgresConnection
from legend.store.relational.table_manager import TableManager
from legend.tds.columns import TdsColumn, TdsColumnType
from legend.tds.frame import TdsFrame

# ---------------------------------------------------------------------------
# Connection fixture - skip if no Postgres is available
# ---------------------------------------------------------------------------

_PG_HOST = "localhost"
_PG_PORT = 5432
_PG_USER = "postgres"
_PG_PASSWORD = "postgres"
_PG_DBNAME = "postgres"


def _pg_is_available() -> bool:
    """Check if a PostgreSQL server is reachable with test credentials."""
    try:
        conn = psycopg.connect(
            host=_PG_HOST,
            port=_PG_PORT,
            user=_PG_USER,
            password=_PG_PASSWORD,
            dbname=_PG_DBNAME,
            autocommit=True,
        )
        conn.close()
        return True
    except Exception:
        return False


requires_postgres = pytest.mark.skipif(
    not _pg_is_available(),
    reason="PostgreSQL not available at localhost:5432 with test credentials",
)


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


def _new_pg_connection() -> PostgresConnection:
    return PostgresConnection(
        host=_PG_HOST,
        port=_PG_PORT,
        user=_PG_USER,
        password=_PG_PASSWORD,
        dbname=_PG_DBNAME,
    )


# ---------------------------------------------------------------------------
# PostgresConnection basic tests
# ---------------------------------------------------------------------------


@requires_postgres
class TestPostgresConnection:
    def test_creates_connection(self) -> None:
        conn = _new_pg_connection()
        result = conn.execute_sql("SELECT 1 AS val")
        assert result.columns == ["val"]
        assert result.rows == [[1]]
        conn.close()

    def test_execute_ddl_create_table(self) -> None:
        conn = _new_pg_connection()
        conn.execute_sql("DROP TABLE IF EXISTS test_pg_table")
        conn.execute_sql("CREATE TABLE test_pg_table (id INTEGER PRIMARY KEY, name TEXT)")
        result = conn.execute_sql(
            "SELECT table_name FROM information_schema.tables WHERE table_name=%s AND table_schema='public'",
            ["test_pg_table"],
        )
        assert result.rows == [["test_pg_table"]]
        conn.execute_sql("DROP TABLE test_pg_table")
        conn.close()

    def test_execute_insert_and_select(self) -> None:
        conn = _new_pg_connection()
        conn.execute_sql("DROP TABLE IF EXISTS pg_items")
        conn.execute_sql("CREATE TABLE pg_items (id INTEGER, label TEXT)")
        conn.execute_sql("INSERT INTO pg_items (id, label) VALUES (%s, %s)", [1, "alpha"])
        conn.execute_sql("INSERT INTO pg_items (id, label) VALUES (%s, %s)", [2, "beta"])
        result = conn.execute_sql("SELECT id, label FROM pg_items ORDER BY id")
        assert result.columns == ["id", "label"]
        assert result.rows == [[1, "alpha"], [2, "beta"]]
        conn.execute_sql("DROP TABLE pg_items")
        conn.close()

    def test_placeholder_translation(self) -> None:
        """The ?-style placeholders are translated to %s for psycopg."""
        conn = _new_pg_connection()
        result = conn.execute_sql("SELECT ? AS val", [42])
        assert result.rows == [[42]]
        conn.close()

    def test_result_columns_and_rows(self) -> None:
        conn = _new_pg_connection()
        conn.execute_sql("DROP TABLE IF EXISTS pg_people")
        conn.execute_sql("CREATE TABLE pg_people (name TEXT, age INTEGER)")
        conn.execute_sql("INSERT INTO pg_people VALUES (?, ?)", ["Alice", 30])
        conn.execute_sql("INSERT INTO pg_people VALUES (?, ?)", ["Bob", 25])
        result = conn.execute_sql("SELECT name, age FROM pg_people ORDER BY age")
        assert result.columns == ["name", "age"]
        assert len(result.rows) == 2
        assert result.rows[0] == ["Bob", 25]
        assert result.rows[1] == ["Alice", 30]
        conn.execute_sql("DROP TABLE pg_people")
        conn.close()

    def test_execute_raw(self) -> None:
        conn = _new_pg_connection()
        conn.execute_raw("DROP TABLE IF EXISTS pg_raw_test")
        conn.execute_raw("CREATE TABLE pg_raw_test (x INTEGER)")
        conn.execute_raw("INSERT INTO pg_raw_test VALUES (42)")
        result = conn.execute_sql("SELECT x FROM pg_raw_test")
        assert result.rows == [[42]]
        conn.execute_raw("DROP TABLE pg_raw_test")
        conn.close()


# ---------------------------------------------------------------------------
# TableManager with PostgresConnection
# ---------------------------------------------------------------------------


@requires_postgres
class TestTableManagerPostgres:
    def test_create_table_from_class(self) -> None:
        conn = _new_pg_connection()
        conn.execute_sql('DROP TABLE IF EXISTS "Person"')
        mgr = TableManager(conn)
        cls = _make_person_class()
        table_name = mgr.create_table(cls)
        assert table_name == "Person"
        assert mgr.table_exists("Person")
        mgr.drop_table("Person")
        conn.close()

    def test_insert_and_query_instances(self) -> None:
        conn = _new_pg_connection()
        conn.execute_sql('DROP TABLE IF EXISTS "Person"')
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
        mgr.drop_table("Person")
        conn.close()

    def test_drop_table(self) -> None:
        conn = _new_pg_connection()
        conn.execute_sql('DROP TABLE IF EXISTS "Person"')
        mgr = TableManager(conn)
        cls = _make_person_class()
        mgr.create_table(cls)
        assert mgr.table_exists("Person")
        mgr.drop_table("Person")
        assert not mgr.table_exists("Person")
        conn.close()


# ---------------------------------------------------------------------------
# TdsFrame.execute with PostgreSQL
# ---------------------------------------------------------------------------


@requires_postgres
class TestTdsFramePostgres:
    @pytest.fixture(autouse=True)
    def pg_conn(self) -> psycopg.Connection:  # type: ignore[type-arg]
        """Create a raw psycopg connection with test data."""
        conn = psycopg.connect(
            host=_PG_HOST,
            port=_PG_PORT,
            user=_PG_USER,
            password=_PG_PASSWORD,
            dbname=_PG_DBNAME,
            autocommit=True,
        )
        conn.execute("DROP TABLE IF EXISTS person")
        conn.execute(
            """
            CREATE TABLE person (
                "firstName" TEXT,
                "lastName" TEXT,
                age INTEGER,
                city TEXT,
                active INTEGER
            )
            """
        )
        conn.executemany(
            "INSERT INTO person VALUES (%s, %s, %s, %s, %s)",
            [
                ("Alice", "Smith", 30, "NYC", 1),
                ("Bob", "Jones", 25, "LA", 1),
                ("Charlie", "Brown", 35, "NYC", 0),
                ("Diana", "Prince", 28, "LA", 1),
                ("Eve", "Davis", 40, "NYC", 0),
            ],
        )
        self._conn = conn
        yield conn
        conn.execute("DROP TABLE IF EXISTS person")
        conn.close()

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

    def test_select_all(self, pg_conn: psycopg.Connection) -> None:  # type: ignore[type-arg]
        result = self._person_frame().execute(pg_conn)
        assert len(result.rows) == 5
        assert len(result.columns) == 5

    def test_filter(self, pg_conn: psycopg.Connection) -> None:  # type: ignore[type-arg]
        frame = self._person_frame().filter(lambda r: r.age > 30)
        result = frame.execute(pg_conn)
        assert len(result.rows) == 2
        ages = [row[2] for row in result.rows]
        assert all(a > 30 for a in ages)

    def test_sort_and_limit(self, pg_conn: psycopg.Connection) -> None:  # type: ignore[type-arg]
        frame = self._person_frame().sort("age").limit(3)
        result = frame.execute(pg_conn)
        assert len(result.rows) == 3
        ages = [row[2] for row in result.rows]
        assert ages == sorted(ages)

    def test_distinct(self, pg_conn: psycopg.Connection) -> None:  # type: ignore[type-arg]
        frame = self._person_frame().select(["city"]).distinct()
        result = frame.execute(pg_conn)
        cities = [row[0] for row in result.rows]
        assert len(cities) == len(set(cities))
