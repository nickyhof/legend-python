from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from legend.tds.frame import TdsFrame


class SqlGenerator:
    """Walks a TdsFrame's operation list and builds a SQL string.

    Each operation wraps the previous SQL in a subquery for composability.
    """

    def __init__(self, dialect: str = "default") -> None:
        self.dialect = dialect

    def generate(self, frame: TdsFrame) -> str:
        """Generate a SQL string from a TdsFrame."""
        from legend.tds.frame import (
            DistinctOp,
            ExtendOp,
            FilterOp,
            GroupByOp,
            JoinOp,
            LimitOp,
            MilestoningFilterOp,
            RenameOp,
            SelectOp,
            SortOp,
        )

        # Start from the base table
        sql = self._base_sql(frame)

        for op in frame._operations:
            if isinstance(op, FilterOp):
                sql = self._apply_filter(sql, op)
            elif isinstance(op, SelectOp):
                sql = self._apply_select(sql, op)
            elif isinstance(op, SortOp):
                sql = self._apply_sort(sql, op)
            elif isinstance(op, LimitOp):
                sql = self._apply_limit(sql, op)
            elif isinstance(op, DistinctOp):
                sql = self._apply_distinct(sql, op)
            elif isinstance(op, GroupByOp):
                sql = self._apply_group_by(sql, op)
            elif isinstance(op, ExtendOp):
                sql = self._apply_extend(sql, op)
            elif isinstance(op, RenameOp):
                sql = self._apply_rename(sql, op)
            elif isinstance(op, JoinOp):
                sql = self._apply_join(sql, op)
            elif isinstance(op, MilestoningFilterOp):
                sql = self._apply_milestoning_filter(sql, op)

        return sql

    def _base_sql(self, frame: TdsFrame) -> str:
        col_list = ", ".join(f'"{c.name}"' for c in frame._base_columns)
        return f'SELECT {col_list} FROM "{frame._table_name}"'

    def _wrap(self, inner_sql: str, alias: str = "t") -> str:
        return f"({inner_sql}) AS {alias}"

    def _apply_filter(self, sql: str, op: Any) -> str:
        from legend.tds.expressions import TdsRow

        row = TdsRow()
        expr = op.predicate(row)
        return f"SELECT * FROM {self._wrap(sql)} WHERE {expr.to_sql()}"

    def _apply_select(self, sql: str, op: Any) -> str:
        col_list = ", ".join(f'"{name}"' for name in op.column_names)
        return f"SELECT {col_list} FROM {self._wrap(sql)}"

    def _apply_sort(self, sql: str, op: Any) -> str:
        direction = "ASC" if op.ascending else "DESC"
        return f'SELECT * FROM {self._wrap(sql)} ORDER BY "{op.column_name}" {direction}'

    def _apply_limit(self, sql: str, op: Any) -> str:
        return f"SELECT * FROM {self._wrap(sql)} LIMIT {op.count}"

    def _apply_distinct(self, sql: str, op: Any) -> str:
        return f"SELECT DISTINCT * FROM {self._wrap(sql)}"

    def _apply_group_by(self, sql: str, op: Any) -> str:
        parts = [f'"{k}"' for k in op.keys]
        for agg in op.aggregations:
            func = agg.function.upper()
            alias = agg.effective_alias
            if agg.column:
                parts.append(f'{func}("{agg.column}") AS "{alias}"')
            else:
                parts.append(f'{func}(*) AS "{alias}"')
        col_list = ", ".join(parts)
        key_list = ", ".join(f'"{k}"' for k in op.keys)
        return f"SELECT {col_list} FROM {self._wrap(sql)} GROUP BY {key_list}"

    def _apply_extend(self, sql: str, op: Any) -> str:
        from legend.tds.expressions import TdsRow

        row = TdsRow()
        expr = op.expr(row)
        return f'SELECT *, {expr.to_sql()} AS "{op.name}" FROM {self._wrap(sql)}'

    def _apply_rename(self, sql: str, op: Any) -> str:
        return f'SELECT *, "{op.old_name}" AS "{op.new_name}" FROM {self._wrap(sql)}'

    def _apply_join(self, sql: str, op: Any) -> str:
        from legend.tds.expressions import TdsRow

        right_sql = SqlGenerator(self.dialect).generate(op.other)
        left_row = TdsRow(table_alias="t1")
        right_row = TdsRow(table_alias="t2")
        condition = op.on(left_row, right_row)
        join_keyword = {
            "inner": "INNER JOIN",
            "left": "LEFT JOIN",
            "right": "RIGHT JOIN",
            "outer": "FULL OUTER JOIN",
        }.get(op.join_type, "INNER JOIN")
        return (
            f"SELECT * FROM {self._wrap(sql, 't1')} "
            f"{join_keyword} {self._wrap(right_sql, 't2')} "
            f"ON {condition.to_sql()}"
        )

    def _apply_milestoning_filter(self, sql: str, op: Any) -> str:
        """Apply temporal date-range filter(s) for milestoned classes."""
        from legend.core.m3.milestoning import MILESTONING_PROPERTIES

        conditions: list[str] = []
        date_literal = f"'{op.as_of_date}'"
        for from_name, thru_name in MILESTONING_PROPERTIES[op.milestoning.type]:
            conditions.append(f'"{from_name}" <= {date_literal}')
            conditions.append(f'"{thru_name}" > {date_literal}')
        where_clause = " AND ".join(conditions)
        return f"SELECT * FROM {self._wrap(sql)} WHERE {where_clause}"
