from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class TdsColumnType(Enum):
    """Supported column types in TDS."""

    STRING = "String"
    INTEGER = "Integer"
    FLOAT = "Float"
    BOOLEAN = "Boolean"
    DATE = "Date"
    DATETIME = "DateTime"
    DECIMAL = "Decimal"


@dataclass
class TdsColumn:
    """A named, typed column in a TDS frame or result."""

    name: str
    type: TdsColumnType
