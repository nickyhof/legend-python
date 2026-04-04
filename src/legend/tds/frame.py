from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from legend.tds.aggregations import Aggregation
from legend.tds.columns import TdsColumn
from legend.tds.expressions import TdsExpr, TdsRow
from legend.tds.result import TdsResult
from legend.tds.sql_generator import SqlGenerator

if TYPE_CHECKING:
    from legend.core.m3.graph import PureModel
    from legend.core.m3.milestoning import MilestoningSpecification
    from legend.core.m3.types import Class
    from legend.execution.plan import ExecutionPlan


# --- Operation types ---


@dataclass
class FilterOp:
    predicate: Callable[[TdsRow], TdsExpr]


@dataclass
class SelectOp:
    column_names: list[str]


@dataclass
class SortOp:
    column_name: str
    ascending: bool = True


@dataclass
class LimitOp:
    count: int


@dataclass
class DistinctOp:
    pass


@dataclass
class GroupByOp:
    keys: list[str]
    aggregations: list[Aggregation]


@dataclass
class ExtendOp:
    name: str
    expr: Callable[[TdsRow], TdsExpr]


@dataclass
class RenameOp:
    old_name: str
    new_name: str


@dataclass
class JoinOp:
    other: TdsFrame
    on: Callable[[TdsRow, TdsRow], TdsExpr]
    join_type: str = "inner"


@dataclass
class MilestoningFilterOp:
    """Auto-generated temporal filter for milestoned classes."""

    as_of_date: str  # ISO date string, e.g. '2025-01-15'
    milestoning: MilestoningSpecification


# Type alias for any operation
_Op = (
    FilterOp | SelectOp | SortOp | LimitOp | DistinctOp | GroupByOp | ExtendOp | RenameOp | JoinOp | MilestoningFilterOp
)


class TdsFrame:
    """Lazy tabular data query builder.

    Accumulates operations and renders to SQL on demand.
    All transformation methods return a new TdsFrame (immutable builder pattern).
    """

    def __init__(
        self,
        table_name: str,
        base_columns: list[TdsColumn],
        operations: list[_Op] | None = None,
        milestoning: MilestoningSpecification | None = None,
    ) -> None:
        self._table_name = table_name
        self._base_columns = list(base_columns)
        self._operations: list[_Op] = list(operations) if operations else []
        self._milestoning: MilestoningSpecification | None = milestoning

    def _derive(self, extra_op: _Op) -> TdsFrame:
        """Return a new frame with an additional operation appended."""
        return TdsFrame(
            table_name=self._table_name,
            base_columns=self._base_columns,
            operations=self._operations + [extra_op],
            milestoning=self._milestoning,
        )

    # --- Constructors ---

    @staticmethod
    def from_class(cls: Class, model: PureModel, table_name: str | None = None) -> TdsFrame:
        """Create a TDS frame backed by a Pure Class.

        Derives columns from the class's properties using the type bridge.
        """
        from legend.tds.type_bridge import class_to_tds_columns

        columns = class_to_tds_columns(cls)
        name = table_name if table_name is not None else cls.name
        milestoning = cls.milestoning if hasattr(cls, "milestoning") else None
        return TdsFrame(table_name=name, base_columns=columns, milestoning=milestoning)

    @staticmethod
    def from_table(table_name: str, columns: list[TdsColumn]) -> TdsFrame:
        """Create a TDS frame from an explicit table name and columns."""
        return TdsFrame(table_name=table_name, base_columns=columns)

    # --- Transformation methods ---

    def filter(self, predicate: Callable[[TdsRow], TdsExpr]) -> TdsFrame:
        """Filter rows. The predicate receives a TdsRow proxy for building expressions."""
        return self._derive(FilterOp(predicate))

    def select(self, column_names: list[str]) -> TdsFrame:
        """Select specific columns."""
        return self._derive(SelectOp(column_names))

    def extend(self, name: str, expr: Callable[[TdsRow], TdsExpr]) -> TdsFrame:
        """Add a computed column."""
        return self._derive(ExtendOp(name, expr))

    def rename(self, old_name: str, new_name: str) -> TdsFrame:
        """Rename a column."""
        return self._derive(RenameOp(old_name, new_name))

    def sort(self, column_name: str, ascending: bool = True) -> TdsFrame:
        """Sort by a column."""
        return self._derive(SortOp(column_name, ascending))

    def limit(self, count: int) -> TdsFrame:
        """Limit to first N rows."""
        return self._derive(LimitOp(count))

    def distinct(self) -> TdsFrame:
        """Remove duplicate rows."""
        return self._derive(DistinctOp())

    def group_by(self, keys: list[str], aggregations: list[Aggregation]) -> TdsFrame:
        """Group and aggregate."""
        return self._derive(GroupByOp(keys, aggregations))

    def join(
        self,
        other: TdsFrame,
        on: Callable[[TdsRow, TdsRow], TdsExpr],
        join_type: str = "inner",
    ) -> TdsFrame:
        """Join with another frame."""
        return self._derive(JoinOp(other, on, join_type))

    def as_of(self, date: str | None = None) -> TdsFrame:
        """Apply temporal filtering for milestoned classes.

        Args:
            date: ISO date string (e.g. '2025-01-15'). If None, uses today's date.

        Returns:
            A new frame with a milestoning filter prepended.

        Raises:
            ValueError: If the frame is not backed by a milestoned class.
        """
        if self._milestoning is None or not self._milestoning.is_temporal:
            raise ValueError("as_of() can only be used on frames backed by milestoned classes")
        if date is None:
            from datetime import date as dt_date

            date = dt_date.today().isoformat()
        op = MilestoningFilterOp(as_of_date=date, milestoning=self._milestoning)
        return self._derive(op)

    # --- Optimization ---

    def optimize(self) -> TdsFrame:
        """Return a new frame with optimized operations."""
        from typing import cast

        from legend.tds.optimizer import TdsOptimizer

        optimizer = TdsOptimizer()
        base_col_names = [c.name for c in self._base_columns]
        optimized_ops = optimizer.optimize(self._operations, base_col_names)
        return TdsFrame(
            table_name=self._table_name,
            base_columns=self._base_columns,
            operations=cast(list[_Op], optimized_ops),
            milestoning=self._milestoning,
        )

    # --- Output ---

    @property
    def columns(self) -> list[TdsColumn]:
        """Return the base columns of this frame."""
        return list(self._base_columns)

    def to_plan(
        self,
        dialect: str = "default",
        connection_info: str = "",
        optimize: bool = False,
    ) -> ExecutionPlan:
        """Generate a structured execution plan from this frame.

        Returns an ExecutionPlan that can be inspected, serialized, or
        executed separately.
        """
        from legend.execution.generator import PlanGenerator

        generator = PlanGenerator()
        return generator.generate(self, dialect=dialect, connection_info=connection_info, optimize=optimize)

    def to_sql(self, dialect: str = "default", optimize: bool = False) -> str:
        """Render the accumulated operations to a SQL string.

        If *optimize* is True, the operation chain is optimized before
        generating SQL.
        """
        frame = self.optimize() if optimize else self
        gen = SqlGenerator(dialect)
        return gen.generate(frame)

    def execute(self, connection: Any) -> TdsResult:
        """Execute the SQL against a database connection and return results.

        The connection must support .execute(sql) returning a cursor with
        .description and .fetchall() (e.g., sqlite3.Connection).
        """
        sql = self.to_sql()
        cursor = connection.execute(sql)
        # Build column metadata from cursor description
        columns = [TdsColumn(name=desc[0], type=_guess_column_type(desc)) for desc in cursor.description]
        rows = [list(row) for row in cursor.fetchall()]
        return TdsResult(columns=columns, rows=rows)


def _guess_column_type(desc: Any) -> Any:
    """Best-effort column type from cursor description.

    SQLite doesn't provide rich type info in cursor.description,
    so we default to STRING.
    """
    from legend.tds.columns import TdsColumnType

    return TdsColumnType.STRING
