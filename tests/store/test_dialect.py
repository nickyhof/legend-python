"""Tests for SQL dialect abstraction."""

from legend.store.relational.dialect import (
    DefaultDialect,
    DuckDBDialect,
    PostgresDialect,
)


class TestDefaultDialect:
    def test_name(self) -> None:
        d = DefaultDialect()
        assert d.name == "default"

    def test_quote_identifier_simple(self) -> None:
        d = DefaultDialect()
        assert d.quote_identifier("name") == '"name"'

    def test_quote_identifier_with_quotes(self) -> None:
        d = DefaultDialect()
        assert d.quote_identifier('my"col') == '"my""col"'

    def test_limit_clause(self) -> None:
        d = DefaultDialect()
        assert d.limit_clause(10) == "LIMIT 10"

    def test_offset_clause(self) -> None:
        d = DefaultDialect()
        assert d.offset_clause(5) == "OFFSET 5"

    def test_boolean_literal_true(self) -> None:
        d = DefaultDialect()
        assert d.boolean_literal(True) == "TRUE"

    def test_boolean_literal_false(self) -> None:
        d = DefaultDialect()
        assert d.boolean_literal(False) == "FALSE"

    def test_string_concat(self) -> None:
        d = DefaultDialect()
        assert d.string_concat("a", "b", "c") == "a || b || c"

    def test_current_timestamp(self) -> None:
        d = DefaultDialect()
        assert d.current_timestamp() == "CURRENT_TIMESTAMP"


class TestPostgresDialect:
    def test_name(self) -> None:
        d = PostgresDialect()
        assert d.name == "postgres"

    def test_inherits_quote_identifier(self) -> None:
        d = PostgresDialect()
        assert d.quote_identifier("col") == '"col"'

    def test_boolean_literal(self) -> None:
        d = PostgresDialect()
        assert d.boolean_literal(True) == "TRUE"
        assert d.boolean_literal(False) == "FALSE"


class TestDuckDBDialect:
    def test_name(self) -> None:
        d = DuckDBDialect()
        assert d.name == "duckdb"

    def test_string_concat(self) -> None:
        d = DuckDBDialect()
        assert d.string_concat("a", "b") == "concat(a, b)"
