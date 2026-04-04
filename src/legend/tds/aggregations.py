from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Aggregation:
    """An aggregation to apply during group_by."""

    column: str | None
    function: str  # "sum", "avg", "count", "min", "max"
    alias: str | None = None

    @property
    def effective_alias(self) -> str:
        if self.alias:
            return self.alias
        if self.column:
            return f"{self.function}_{self.column}"
        return self.function


def agg_sum(column: str, alias: str | None = None) -> Aggregation:
    return Aggregation(column=column, function="sum", alias=alias)


def agg_avg(column: str, alias: str | None = None) -> Aggregation:
    return Aggregation(column=column, function="avg", alias=alias)


def agg_count(column: str | None = None, alias: str | None = None) -> Aggregation:
    return Aggregation(column=column, function="count", alias=alias)


def agg_min(column: str, alias: str | None = None) -> Aggregation:
    return Aggregation(column=column, function="min", alias=alias)


def agg_max(column: str, alias: str | None = None) -> Aggregation:
    return Aggregation(column=column, function="max", alias=alias)
