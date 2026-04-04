"""Relational store implementation."""

from legend.store.relational.connection import (
    PostgresConnection,
    PostgresResult,
    SqliteConnection,
    SqliteResult,
)
from legend.store.relational.dialect import (
    DefaultDialect,
    DuckDBDialect,
    PostgresDialect,
    SqlDialect,
)
from legend.store.relational.sql_generator import PureToSqlGenerator
from legend.store.relational.table_manager import TableManager

__all__ = [
    "DefaultDialect",
    "DuckDBDialect",
    "PostgresConnection",
    "PostgresDialect",
    "PostgresResult",
    "PureToSqlGenerator",
    "SqlDialect",
    "SqliteConnection",
    "SqliteResult",
    "TableManager",
]
