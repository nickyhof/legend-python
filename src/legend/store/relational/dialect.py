"""SQL dialect abstraction for vendor-specific SQL generation."""

from __future__ import annotations

from typing import Protocol


class SqlDialect(Protocol):
    """SQL dialect for vendor-specific SQL generation."""

    @property
    def name(self) -> str: ...

    def quote_identifier(self, name: str) -> str: ...

    def limit_clause(self, count: int) -> str: ...

    def offset_clause(self, offset: int) -> str: ...

    def boolean_literal(self, value: bool) -> str: ...

    def string_concat(self, *parts: str) -> str: ...

    def current_timestamp(self) -> str: ...


class DefaultDialect:
    """Standard SQL dialect (works for SQLite, PostgreSQL)."""

    @property
    def name(self) -> str:
        return "default"

    def quote_identifier(self, name: str) -> str:
        escaped = name.replace('"', '""')
        return f'"{escaped}"'

    def limit_clause(self, count: int) -> str:
        return f"LIMIT {count}"

    def offset_clause(self, offset: int) -> str:
        return f"OFFSET {offset}"

    def boolean_literal(self, value: bool) -> str:
        return "TRUE" if value else "FALSE"

    def string_concat(self, *parts: str) -> str:
        return " || ".join(parts)

    def current_timestamp(self) -> str:
        return "CURRENT_TIMESTAMP"


class PostgresDialect(DefaultDialect):
    """PostgreSQL-specific SQL dialect."""

    @property
    def name(self) -> str:
        return "postgres"

    def boolean_literal(self, value: bool) -> str:
        return "TRUE" if value else "FALSE"


class DuckDBDialect(DefaultDialect):
    """DuckDB-specific SQL dialect."""

    @property
    def name(self) -> str:
        return "duckdb"

    def string_concat(self, *parts: str) -> str:
        return f"concat({', '.join(parts)})"
