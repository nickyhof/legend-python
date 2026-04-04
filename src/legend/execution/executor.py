"""Execution plan executor.

Walks an ExecutionPlan tree and executes each node, producing a TdsResult.
"""

from __future__ import annotations

from typing import Any

from legend.execution.plan import (
    ConstantNode,
    ExecutionNode,
    ExecutionPlan,
    SQLExecutionNode,
)
from legend.tds.columns import TdsColumn, TdsColumnType
from legend.tds.result import TdsResult

# Map SQL type strings back to TdsColumnType for result construction
_SQL_TYPE_TO_TDS: dict[str, TdsColumnType] = {
    "VARCHAR": TdsColumnType.STRING,
    "INTEGER": TdsColumnType.INTEGER,
    "DOUBLE": TdsColumnType.FLOAT,
    "BOOLEAN": TdsColumnType.BOOLEAN,
    "DATE": TdsColumnType.DATE,
    "TIMESTAMP": TdsColumnType.DATETIME,
    "DECIMAL": TdsColumnType.DECIMAL,
}


class PlanExecutor:
    """Executes an ExecutionPlan against a database connection.

    The connection must support ``connection.execute(sql)`` returning a
    cursor with ``.description`` and ``.fetchall()`` (e.g. sqlite3.Connection).
    """

    def execute(self, plan: ExecutionPlan, connection: Any) -> TdsResult:
        """Execute a plan and return the result."""
        return self._execute_node(plan.root_node, connection)

    def _execute_node(self, node: ExecutionNode, connection: Any) -> TdsResult:
        if isinstance(node, SQLExecutionNode):
            return self._execute_sql(node, connection)
        elif isinstance(node, ConstantNode):
            return self._execute_constant(node)
        else:
            # For other node types, execute children and return last result
            result = TdsResult(columns=[], rows=[])
            for child in node.children:
                result = self._execute_node(child, connection)
            return result

    def _execute_sql(self, node: SQLExecutionNode, connection: Any) -> TdsResult:
        cursor = connection.execute(node.sql_query)

        # Prefer plan metadata for columns if available, fall back to cursor
        if node.result_columns:
            columns = [
                TdsColumn(
                    name=rc.name,
                    type=_SQL_TYPE_TO_TDS.get(rc.type, TdsColumnType.STRING),
                )
                for rc in node.result_columns
            ]
        else:
            columns = [TdsColumn(name=desc[0], type=TdsColumnType.STRING) for desc in cursor.description]

        rows = [list(row) for row in cursor.fetchall()]
        return TdsResult(columns=columns, rows=rows)

    def _execute_constant(self, node: ConstantNode) -> TdsResult:
        """Return constant values as a single-column result."""
        columns = [TdsColumn(name="value", type=TdsColumnType.STRING)]
        rows = [[v] for v in node.values]
        return TdsResult(columns=columns, rows=rows)
