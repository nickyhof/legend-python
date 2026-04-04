"""Tests for dialect-specific SQL generation.

These tests verify that the SQL generator produces correct SQL for each
dialect without requiring a real database connection.
"""

from __future__ import annotations

from legend.store.relational.dialect import (
    DefaultDialect,
    DuckDBDialect,
    PostgresDialect,
)
from legend.tds.columns import TdsColumn, TdsColumnType
from legend.tds.frame import TdsFrame

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _person_frame() -> TdsFrame:
    return TdsFrame.from_table(
        "person",
        [
            TdsColumn("firstName", TdsColumnType.STRING),
            TdsColumn("lastName", TdsColumnType.STRING),
            TdsColumn("age", TdsColumnType.INTEGER),
            TdsColumn("city", TdsColumnType.STRING),
        ],
    )


# ---------------------------------------------------------------------------
# Default dialect SQL output
# ---------------------------------------------------------------------------


class TestDefaultDialectSqlGeneration:
    """Verify SQL generated for the default (ANSI/SQLite) dialect."""

    def test_base_select(self) -> None:
        sql = _person_frame().to_sql("default")
        assert sql == 'SELECT "firstName", "lastName", "age", "city" FROM "person"'

    def test_filter(self) -> None:
        sql = _person_frame().filter(lambda r: r.age > 30).to_sql("default")
        assert "WHERE" in sql
        assert '"age" > 30' in sql

    def test_select_columns(self) -> None:
        sql = _person_frame().select(["firstName", "city"]).to_sql("default")
        assert '"firstName"' in sql
        assert '"city"' in sql
        # The inner select should still have all columns
        assert "FROM" in sql

    def test_sort(self) -> None:
        sql = _person_frame().sort("age").to_sql("default")
        assert 'ORDER BY "age" ASC' in sql

    def test_sort_descending(self) -> None:
        sql = _person_frame().sort("age", ascending=False).to_sql("default")
        assert 'ORDER BY "age" DESC' in sql

    def test_limit(self) -> None:
        sql = _person_frame().limit(10).to_sql("default")
        assert "LIMIT 10" in sql

    def test_distinct(self) -> None:
        sql = _person_frame().distinct().to_sql("default")
        assert "SELECT DISTINCT *" in sql

    def test_chained_operations(self) -> None:
        sql = _person_frame().filter(lambda r: r.age > 25).sort("age").limit(5).to_sql("default")
        assert "WHERE" in sql
        assert "ORDER BY" in sql
        assert "LIMIT 5" in sql

    def test_dialect_quote_identifier(self) -> None:
        d = DefaultDialect()
        assert d.quote_identifier("col") == '"col"'
        assert d.quote_identifier('my"col') == '"my""col"'

    def test_dialect_limit_clause(self) -> None:
        d = DefaultDialect()
        assert d.limit_clause(10) == "LIMIT 10"

    def test_dialect_offset_clause(self) -> None:
        d = DefaultDialect()
        assert d.offset_clause(5) == "OFFSET 5"

    def test_dialect_boolean_literal(self) -> None:
        d = DefaultDialect()
        assert d.boolean_literal(True) == "TRUE"
        assert d.boolean_literal(False) == "FALSE"

    def test_dialect_string_concat(self) -> None:
        d = DefaultDialect()
        assert d.string_concat("a", "b", "c") == "a || b || c"

    def test_dialect_current_timestamp(self) -> None:
        d = DefaultDialect()
        assert d.current_timestamp() == "CURRENT_TIMESTAMP"


# ---------------------------------------------------------------------------
# PostgreSQL dialect SQL output
# ---------------------------------------------------------------------------


class TestPostgresDialectSqlGeneration:
    """Verify Postgres-specific SQL generation.

    PostgresDialect currently inherits most behavior from DefaultDialect,
    which is correct because Postgres supports standard SQL LIMIT/OFFSET
    and double-quoted identifiers. These tests document that.
    """

    def test_base_select_same_as_default(self) -> None:
        """Postgres uses the same base SELECT as default."""
        sql_default = _person_frame().to_sql("default")
        sql_pg = _person_frame().to_sql("postgres")
        # Currently SqlGenerator doesn't dispatch on dialect for SQL structure,
        # so these should be identical.
        assert sql_default == sql_pg

    def test_limit_uses_standard_syntax(self) -> None:
        """Postgres supports standard LIMIT syntax."""
        sql = _person_frame().limit(10).to_sql("postgres")
        assert "LIMIT 10" in sql

    def test_dialect_properties(self) -> None:
        d = PostgresDialect()
        assert d.name == "postgres"

    def test_inherits_quote_identifier(self) -> None:
        d = PostgresDialect()
        assert d.quote_identifier("col") == '"col"'

    def test_boolean_literal(self) -> None:
        d = PostgresDialect()
        assert d.boolean_literal(True) == "TRUE"
        assert d.boolean_literal(False) == "FALSE"

    def test_string_concat_uses_pipe(self) -> None:
        """Postgres uses || for string concatenation (inherited from default)."""
        d = PostgresDialect()
        assert d.string_concat("a", "b") == "a || b"

    def test_current_timestamp(self) -> None:
        d = PostgresDialect()
        assert d.current_timestamp() == "CURRENT_TIMESTAMP"

    def test_offset_clause(self) -> None:
        d = PostgresDialect()
        assert d.offset_clause(20) == "OFFSET 20"


# ---------------------------------------------------------------------------
# DuckDB dialect SQL output
# ---------------------------------------------------------------------------


class TestDuckDBDialectSqlGeneration:
    """Verify DuckDB-specific SQL generation differences."""

    def test_dialect_properties(self) -> None:
        d = DuckDBDialect()
        assert d.name == "duckdb"

    def test_string_concat_uses_function(self) -> None:
        """DuckDB uses concat() function instead of ||."""
        d = DuckDBDialect()
        assert d.string_concat("a", "b") == "concat(a, b)"
        assert d.string_concat("x", "y", "z") == "concat(x, y, z)"

    def test_string_concat_differs_from_default(self) -> None:
        """Confirm DuckDB concat differs from default || approach."""
        default = DefaultDialect()
        duckdb = DuckDBDialect()
        assert default.string_concat("a", "b") != duckdb.string_concat("a", "b")

    def test_inherits_limit_clause(self) -> None:
        d = DuckDBDialect()
        assert d.limit_clause(10) == "LIMIT 10"

    def test_inherits_quote_identifier(self) -> None:
        d = DuckDBDialect()
        assert d.quote_identifier("col") == '"col"'

    def test_inherits_boolean_literal(self) -> None:
        d = DuckDBDialect()
        assert d.boolean_literal(True) == "TRUE"
        assert d.boolean_literal(False) == "FALSE"

    def test_base_select_same_as_default(self) -> None:
        """DuckDB generates the same base SQL structure as default."""
        sql_default = _person_frame().to_sql("default")
        sql_duck = _person_frame().to_sql("duckdb")
        assert sql_default == sql_duck

    def test_limit_sql(self) -> None:
        sql = _person_frame().limit(5).to_sql("duckdb")
        assert "LIMIT 5" in sql

    def test_filter_sql(self) -> None:
        sql = _person_frame().filter(lambda r: r.age > 30).to_sql("duckdb")
        assert "WHERE" in sql
        assert '"age" > 30' in sql
