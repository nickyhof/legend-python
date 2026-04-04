"""TDS (Tabular Data Set) — lazy query builder with SQL generation."""

from legend.tds.aggregations import Aggregation, agg_avg, agg_count, agg_max, agg_min, agg_sum
from legend.tds.columns import TdsColumn, TdsColumnType
from legend.tds.expressions import (
    BinaryOp,
    ColumnRef,
    FunctionCall,
    Literal,
    TdsExpr,
    TdsRow,
    UnaryOp,
)
from legend.tds.frame import TdsFrame
from legend.tds.mapped_frame import MappedTdsFrame
from legend.tds.optimizer import TdsOptimizer
from legend.tds.result import TdsResult
from legend.tds.sql_generator import SqlGenerator
from legend.tds.type_bridge import class_to_tds_columns, pure_type_to_tds_type, tds_type_to_sql_type

__all__ = [
    "Aggregation",
    "BinaryOp",
    "ColumnRef",
    "FunctionCall",
    "Literal",
    "SqlGenerator",
    "TdsColumn",
    "TdsColumnType",
    "TdsExpr",
    "TdsFrame",
    "MappedTdsFrame",
    "TdsOptimizer",
    "TdsResult",
    "TdsRow",
    "UnaryOp",
    "agg_avg",
    "agg_count",
    "agg_max",
    "agg_min",
    "agg_sum",
    "class_to_tds_columns",
    "pure_type_to_tds_type",
    "tds_type_to_sql_type",
]
