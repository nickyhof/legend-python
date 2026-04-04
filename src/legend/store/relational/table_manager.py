"""Create and manage database tables derived from Pure Class definitions."""

from __future__ import annotations

from typing import Any

from legend.core.m3.generic_types import GenericType
from legend.core.m3.types import Class, PrimitiveType
from legend.store.relational.dialect import DefaultDialect, SqlDialect
from legend.store.store import StoreConnection

# Pure type name -> SQL type mapping
_TYPE_MAP: dict[str, str] = {
    "String": "TEXT",
    "Integer": "INTEGER",
    "Float": "REAL",
    "Decimal": "DECIMAL",
    "Boolean": "BOOLEAN",
    "Date": "DATE",
    "DateTime": "TIMESTAMP",
    "StrictDate": "DATE",
    "Number": "NUMERIC",
}


class TableManager:
    """Creates and manages database tables derived from Pure Class definitions."""

    def __init__(
        self,
        connection: StoreConnection,
        dialect: SqlDialect | None = None,
    ) -> None:
        self._connection = connection
        self._dialect: SqlDialect = dialect or DefaultDialect()

    def create_table(self, cls: Class, table_name: str | None = None) -> str:
        """Create a table from a Pure Class. Returns the table name used."""
        name = table_name or cls.name
        columns: list[str] = []
        for prop in cls.all_properties():
            sql_type = self._pure_type_to_sql_type(prop.generic_type)
            col_name = self._dialect.quote_identifier(prop.name)
            not_null = " NOT NULL" if prop.multiplicity.is_required else ""
            columns.append(f"{col_name} {sql_type}{not_null}")
        quoted_name = self._dialect.quote_identifier(name)
        ddl = f"CREATE TABLE {quoted_name} ({', '.join(columns)})"
        self._connection.execute_sql(ddl)
        return name

    def insert_instances(
        self,
        cls: Class,
        instances: list[dict[str, Any]],
        table_name: str | None = None,
    ) -> int:
        """Insert instances (as dicts) into the table. Returns row count."""
        name = table_name or cls.name
        if not instances:
            return 0
        props = cls.all_properties()
        col_names = [p.name for p in props]
        quoted_cols = ", ".join(self._dialect.quote_identifier(c) for c in col_names)
        placeholders = ", ".join("?" for _ in col_names)
        quoted_table = self._dialect.quote_identifier(name)
        sql = f"INSERT INTO {quoted_table} ({quoted_cols}) VALUES ({placeholders})"
        count = 0
        for inst in instances:
            values = [inst.get(c) for c in col_names]
            self._connection.execute_sql(sql, values)
            count += 1
        return count

    def drop_table(self, table_name: str) -> None:
        """Drop a table if it exists."""
        quoted = self._dialect.quote_identifier(table_name)
        self._connection.execute_sql(f"DROP TABLE IF EXISTS {quoted}")

    def table_exists(self, table_name: str) -> bool:
        """Check if a table exists in the database."""
        try:
            result = self._connection.execute_sql(
                "SELECT table_name FROM information_schema.tables WHERE table_name=?",
                [table_name],
            )
        except Exception:
            # Fallback for SQLite which uses sqlite_master
            result = self._connection.execute_sql(
                "SELECT name FROM sqlite_master WHERE type='table' AND name=?",
                [table_name],
            )
        return len(result.rows) > 0

    def _pure_type_to_sql_type(self, generic_type: GenericType) -> str:
        """Map Pure types to SQL column types."""
        if generic_type.raw_type is None:
            return "TEXT"
        raw = generic_type.raw_type
        if isinstance(raw, PrimitiveType):
            return _TYPE_MAP.get(raw.name, "TEXT")
        return "TEXT"
