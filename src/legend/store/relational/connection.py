"""Concrete database connection implementations."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from typing import Any

try:
    import duckdb as _duckdb
except ImportError:  # pragma: no cover
    _duckdb = None  # type: ignore[assignment]


@dataclass
class SqliteResult:
    """Result from a SQLite query."""

    columns: list[str]
    rows: list[list[Any]]


class SqliteConnection:
    """Wraps a sqlite3.Connection for use with the store layer."""

    def __init__(self, database: str = ":memory:") -> None:
        self._conn = sqlite3.connect(database)

    def execute_sql(self, sql: str, params: list[Any] | None = None) -> SqliteResult:
        """Execute a SQL query and return results."""
        cursor = self._conn.execute(sql, params or [])
        if cursor.description is None:
            return SqliteResult(columns=[], rows=[])
        columns = [desc[0] for desc in cursor.description]
        rows = [list(row) for row in cursor.fetchall()]
        return SqliteResult(columns=columns, rows=rows)

    def execute_raw(self, sql: str) -> None:
        """Execute DDL/DML without returning results."""
        self._conn.executescript(sql)

    def close(self) -> None:
        """Close the underlying connection."""
        self._conn.close()


@dataclass
class DuckDBResult:
    """Result from a DuckDB query."""

    columns: list[str]
    rows: list[list[Any]]


class DuckDBConnection:
    """Wraps a duckdb.Connection for use with the store layer.

    Requires the ``duckdb`` package to be installed.  If it is not available
    an ``ImportError`` is raised at construction time.
    """

    def __init__(self, database: str = ":memory:") -> None:
        if _duckdb is None:
            raise ImportError(
                "The 'duckdb' package is required to use DuckDBConnection. "
                "Install it with: pip install legend-python[duckdb]"
            )
        self._conn: Any = _duckdb.connect(database)

    def execute_sql(self, sql: str, params: list[Any] | None = None) -> DuckDBResult:
        """Execute a SQL query and return results."""
        if params:
            cursor = self._conn.execute(sql, params)
        else:
            cursor = self._conn.execute(sql)
        if cursor.description is None:
            return DuckDBResult(columns=[], rows=[])
        columns = [desc[0] for desc in cursor.description]
        rows = [list(row) for row in cursor.fetchall()]
        return DuckDBResult(columns=columns, rows=rows)

    def execute_raw(self, sql: str) -> None:
        """Execute DDL/DML without returning results."""
        self._conn.execute(sql)

    def close(self) -> None:
        """Close the underlying connection."""
        self._conn.close()


# ---------------------------------------------------------------------------
# PostgreSQL (via psycopg 3)
# ---------------------------------------------------------------------------

try:
    import psycopg as _psycopg  # type: ignore[import-not-found]
except ImportError:  # pragma: no cover
    _psycopg = None


@dataclass
class PostgresResult:
    """Result from a PostgreSQL query."""

    columns: list[str]
    rows: list[list[Any]]


class PostgresConnection:
    """Wraps a psycopg connection for use with the store layer.

    Requires the ``psycopg`` package to be installed.  If it is not available
    an ``ImportError`` is raised at construction time.
    """

    def __init__(
        self,
        conninfo: str = "",
        *,
        host: str | None = None,
        port: int | None = None,
        dbname: str | None = None,
        user: str | None = None,
        password: str | None = None,
        autocommit: bool = True,
    ) -> None:
        if _psycopg is None:
            raise ImportError(
                "The 'psycopg' package is required to use PostgresConnection. "
                "Install it with: pip install legend-python[postgres]"
            )
        self._conn: Any = _psycopg.connect(
            conninfo,
            host=host,
            port=port,
            dbname=dbname,
            user=user,
            password=password,
            autocommit=autocommit,
        )

    def execute_sql(self, sql: str, params: list[Any] | None = None) -> PostgresResult:
        """Execute a SQL query and return results.

        Translates ``?`` placeholders to ``%s`` for psycopg compatibility.
        """
        # psycopg uses %s placeholders, not ?
        translated_sql = sql.replace("?", "%s")
        cursor = self._conn.execute(translated_sql, params or [])
        if cursor.description is None:
            return PostgresResult(columns=[], rows=[])
        columns = [desc[0] for desc in cursor.description]
        rows = [list(row) for row in cursor.fetchall()]
        return PostgresResult(columns=columns, rows=rows)

    def execute_raw(self, sql: str) -> None:
        """Execute DDL/DML without returning results."""
        self._conn.execute(sql)

    def close(self) -> None:
        """Close the underlying connection."""
        self._conn.close()
