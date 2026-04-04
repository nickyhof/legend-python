from __future__ import annotations

from typing import TYPE_CHECKING

from legend.tds.columns import TdsColumn, TdsColumnType

if TYPE_CHECKING:
    from legend.core.m3.generic_types import GenericType
    from legend.core.m3.types import Class

_PURE_NAME_TO_TDS: dict[str, TdsColumnType] = {
    "String": TdsColumnType.STRING,
    "Integer": TdsColumnType.INTEGER,
    "Float": TdsColumnType.FLOAT,
    "Decimal": TdsColumnType.DECIMAL,
    "Boolean": TdsColumnType.BOOLEAN,
    "Date": TdsColumnType.DATE,
    "StrictDate": TdsColumnType.DATE,
    "DateTime": TdsColumnType.DATETIME,
    "Number": TdsColumnType.FLOAT,
}

_TDS_TO_SQL: dict[TdsColumnType, str] = {
    TdsColumnType.STRING: "VARCHAR",
    TdsColumnType.INTEGER: "INTEGER",
    TdsColumnType.FLOAT: "DOUBLE",
    TdsColumnType.BOOLEAN: "BOOLEAN",
    TdsColumnType.DATE: "DATE",
    TdsColumnType.DATETIME: "TIMESTAMP",
    TdsColumnType.DECIMAL: "DECIMAL",
}


def pure_type_to_tds_type(generic_type: GenericType) -> TdsColumnType:
    """Map a Pure GenericType to a TDS column type."""
    if generic_type.raw_type is None:
        return TdsColumnType.STRING  # fallback
    name = generic_type.raw_type.name
    tds_type = _PURE_NAME_TO_TDS.get(name)
    if tds_type is None:
        return TdsColumnType.STRING  # fallback for unknown types
    return tds_type


def tds_type_to_sql_type(tds_type: TdsColumnType) -> str:
    """Map a TDS column type to a SQL type string."""
    return _TDS_TO_SQL[tds_type]


def class_to_tds_columns(cls: Class) -> list[TdsColumn]:
    """Derive TDS columns from a Pure Class's properties.

    Only non-collection (multiplicity upper bound <= 1) primitive-typed
    properties are included.
    """
    columns: list[TdsColumn] = []
    for prop in cls.all_properties():
        if prop.multiplicity.is_many:
            continue
        tds_type = pure_type_to_tds_type(prop.generic_type)
        columns.append(TdsColumn(name=prop.name, type=tds_type))
    return columns
