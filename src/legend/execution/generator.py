"""Execution plan generator.

Translates a TdsFrame (logical query) into a structured ExecutionPlan
(physical plan), analogous to Legend Engine's plan generation phase.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from legend.execution.plan import (
    ExecutionPlan,
    ResultColumn,
    SQLExecutionNode,
)
from legend.tds.type_bridge import tds_type_to_sql_type

if TYPE_CHECKING:
    from legend.tds.frame import TdsFrame


class PlanGenerator:
    """Generates an ExecutionPlan from a TdsFrame.

    The generator analyses the frame's operations, generates SQL for the
    relational parts, and wraps the result in structured plan nodes with
    metadata (result columns, connection info).
    """

    def generate(
        self,
        frame: TdsFrame,
        dialect: str = "default",
        connection_info: str = "",
        optimize: bool = False,
    ) -> ExecutionPlan:
        """Generate an execution plan from a TDS frame.

        Parameters
        ----------
        frame:
            The logical query to plan.
        dialect:
            SQL dialect name passed to the SQL generator.
        connection_info:
            Optional label for the database connection (e.g. a JDBC URL).
        optimize:
            If True, run the optimizer before generating SQL.
        """
        target = frame.optimize() if optimize else frame

        sql = target.to_sql(dialect=dialect)
        result_columns = self._infer_result_columns(target)

        sql_node = SQLExecutionNode(
            node_type="sql",
            sql_query=sql,
            connection_info=connection_info or dialect,
            result_columns=result_columns,
        )

        return ExecutionPlan(root_node=sql_node)

    # ------------------------------------------------------------------
    # Column inference
    # ------------------------------------------------------------------

    def _infer_result_columns(self, frame: TdsFrame) -> list[ResultColumn]:
        """Infer the result columns by walking the operation chain.

        Starts from the base columns and applies each operation's effect
        on the column set.
        """
        from legend.tds.frame import (
            ExtendOp,
            GroupByOp,
            JoinOp,
            RenameOp,
            SelectOp,
        )

        # Start with base columns as (name, sql_type) pairs
        columns: list[ResultColumn] = [
            ResultColumn(name=c.name, type=tds_type_to_sql_type(c.type)) for c in frame._base_columns
        ]

        for op in frame._operations:
            if isinstance(op, SelectOp):
                selected = set(op.column_names)
                columns = [c for c in columns if c.name in selected]
                # Preserve order from select
                col_map = {c.name: c for c in columns}
                columns = [col_map[n] for n in op.column_names if n in col_map]
            elif isinstance(op, ExtendOp):
                # Computed columns default to VARCHAR
                columns.append(ResultColumn(name=op.name, type="VARCHAR"))
            elif isinstance(op, RenameOp):
                columns = [
                    ResultColumn(name=op.new_name if c.name == op.old_name else c.name, type=c.type) for c in columns
                ]
            elif isinstance(op, GroupByOp):
                col_map = {c.name: c for c in columns}
                new_cols: list[ResultColumn] = []
                for key in op.keys:
                    if key in col_map:
                        new_cols.append(col_map[key])
                for agg in op.aggregations:
                    alias = agg.effective_alias
                    # Aggregation results are typically numeric
                    if agg.function.upper() == "COUNT":
                        new_cols.append(ResultColumn(name=alias, type="INTEGER"))
                    elif agg.column and agg.column in col_map:
                        new_cols.append(ResultColumn(name=alias, type=col_map[agg.column].type))
                    else:
                        new_cols.append(ResultColumn(name=alias, type="DOUBLE"))
                columns = new_cols
            elif isinstance(op, JoinOp):
                # Add right-side columns
                right_cols = [
                    ResultColumn(name=c.name, type=tds_type_to_sql_type(c.type)) for c in op.other._base_columns
                ]
                columns = columns + right_cols
            # Filter, Sort, Limit, Distinct don't change columns

        return columns
