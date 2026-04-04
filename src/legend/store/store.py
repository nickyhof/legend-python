"""Abstract store protocols for the pluggable store architecture."""

from __future__ import annotations

from typing import Any, Protocol


class StoreResult(Protocol):
    """Result from a store query."""

    @property
    def columns(self) -> list[str]: ...

    @property
    def rows(self) -> list[list[Any]]: ...


class StoreConnection(Protocol):
    """Abstract database connection."""

    def execute_sql(self, sql: str, params: list[Any] | None = None) -> StoreResult: ...

    def close(self) -> None: ...
