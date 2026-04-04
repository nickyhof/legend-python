"""Query optimizer for TDS operation chains.

Rewrites a list of operations to produce equivalent but more efficient SQL.
"""

from __future__ import annotations

from collections.abc import Sequence

from legend.tds.expressions import (
    BinaryOp,
    ColumnRef,
    FunctionCall,
    TdsExpr,
    TdsRow,
    UnaryOp,
)


def _collect_column_refs(expr: TdsExpr) -> set[str]:
    """Walk an expression tree and return all referenced column names."""
    refs: set[str] = set()
    _walk_expr(expr, refs)
    return refs


def _walk_expr(expr: TdsExpr, refs: set[str]) -> None:
    if isinstance(expr, ColumnRef):
        refs.add(expr.name)
    elif isinstance(expr, BinaryOp):
        _walk_expr(expr.left, refs)
        _walk_expr(expr.right, refs)
    elif isinstance(expr, UnaryOp):
        _walk_expr(expr.operand, refs)
    elif isinstance(expr, FunctionCall):
        for arg in expr.args:
            _walk_expr(arg, refs)


def _filter_columns(op: object) -> set[str]:
    """Return the set of column names referenced by a FilterOp's predicate."""
    from legend.tds.frame import FilterOp

    assert isinstance(op, FilterOp)
    row = TdsRow()
    expr = op.predicate(row)
    return _collect_column_refs(expr)


class TdsOptimizer:
    """Rewrites a TDS operation list to produce equivalent but more efficient queries.

    Optimizations:
    - Predicate pushdown: push filters before selects when safe
    - Projection pruning: merge consecutive selects; trim select after group_by
    - Limit merging: consecutive limits collapse to the smaller value
    - Redundant operation elimination: duplicate distincts, identity selects
    """

    def optimize(self, operations: Sequence[object], base_column_names: list[str]) -> list[object]:
        """Return an optimized copy of *operations*.

        Runs all passes in a loop until the operation list stabilises,
        so that e.g. pushdown can expose new merge opportunities.
        """
        ops = list(operations)
        for _ in range(10):  # bounded fixed-point
            prev = list(ops)
            ops = self._eliminate_redundant(ops, base_column_names)
            ops = self._merge_consecutive_limits(ops)
            ops = self._merge_consecutive_selects(ops)
            ops = self._prune_select_after_group_by(ops)
            ops = self._pushdown_predicates(ops)
            if self._ops_equal(ops, prev):
                break
        return ops

    @staticmethod
    def _ops_equal(a: list[object], b: list[object]) -> bool:
        """Cheap structural equality check for operation lists."""
        if len(a) != len(b):
            return False
        return all(x is y for x, y in zip(a, b))

    # ------------------------------------------------------------------
    # Predicate pushdown
    # ------------------------------------------------------------------

    def _pushdown_predicates(self, ops: list[object]) -> list[object]:
        from legend.tds.frame import (
            FilterOp,
            SelectOp,
        )

        changed = True
        while changed:
            changed = False
            for i in range(1, len(ops)):
                if not isinstance(ops[i], FilterOp):
                    continue
                prev = ops[i - 1]
                # Push filter before a select if the filter only uses
                # columns present in the select (the select doesn't remove
                # any column the filter needs).
                if isinstance(prev, SelectOp):
                    needed = _filter_columns(ops[i])
                    if needed <= set(prev.column_names):
                        ops[i - 1], ops[i] = ops[i], prev
                        changed = True
                        break
                # Do NOT push past extend, group_by, or join — those change
                # available columns. But we can push past another filter.
                if isinstance(prev, FilterOp):
                    # Already adjacent filters — no benefit, but allow
                    # continued pushdown through earlier ops.
                    ops[i - 1], ops[i] = ops[i], prev
                    changed = True
                    break
        return ops

    # ------------------------------------------------------------------
    # Projection pruning
    # ------------------------------------------------------------------

    def _merge_consecutive_selects(self, ops: list[object]) -> list[object]:
        """Merge consecutive SelectOp: keep only columns in both."""
        from legend.tds.frame import SelectOp

        result: list[object] = []
        for op in ops:
            if isinstance(op, SelectOp) and result and isinstance(result[-1], SelectOp):
                # Intersection, preserving order of the second select
                first_set = set(result[-1].column_names)
                merged = [c for c in op.column_names if c in first_set]
                result[-1] = SelectOp(merged)
            else:
                result.append(op)
        return result

    def _prune_select_after_group_by(self, ops: list[object]) -> list[object]:
        """If a SelectOp immediately follows a GroupByOp, restrict to valid columns."""
        from legend.tds.frame import GroupByOp, SelectOp

        result: list[object] = []
        for op in ops:
            if isinstance(op, SelectOp) and result and isinstance(result[-1], GroupByOp):
                gb = result[-1]
                assert isinstance(gb, GroupByOp)
                valid = set(gb.keys) | {a.effective_alias for a in gb.aggregations}
                pruned = [c for c in op.column_names if c in valid]
                result.append(SelectOp(pruned))
            else:
                result.append(op)
        return result

    # ------------------------------------------------------------------
    # Limit merging
    # ------------------------------------------------------------------

    def _merge_consecutive_limits(self, ops: list[object]) -> list[object]:
        """Consecutive LimitOps collapse to the smaller count."""
        from legend.tds.frame import LimitOp

        result: list[object] = []
        for op in ops:
            if isinstance(op, LimitOp) and result and isinstance(result[-1], LimitOp):
                prev = result[-1]
                assert isinstance(prev, LimitOp)
                result[-1] = LimitOp(min(prev.count, op.count))
            else:
                result.append(op)
        return result

    # ------------------------------------------------------------------
    # Redundant operation elimination
    # ------------------------------------------------------------------

    def _eliminate_redundant(self, ops: list[object], base_column_names: list[str]) -> list[object]:
        from legend.tds.frame import DistinctOp, SelectOp

        result: list[object] = []
        for op in ops:
            # Remove consecutive duplicate DistinctOp
            if isinstance(op, DistinctOp) and result and isinstance(result[-1], DistinctOp):
                continue
            # Remove SelectOp that selects all base columns (identity select)
            # Only valid if no prior operation has changed the column set.
            if isinstance(op, SelectOp) and not result:
                if set(op.column_names) == set(base_column_names) and len(op.column_names) == len(base_column_names):
                    continue
            result.append(op)
        return result
