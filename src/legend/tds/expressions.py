from __future__ import annotations

from dataclasses import dataclass
from typing import Any


class TdsExpr:
    """Base class for expression nodes that render to SQL fragments."""

    def to_sql(self) -> str:
        raise NotImplementedError

    # --- Comparison operators ---

    def __gt__(self, other: Any) -> TdsExpr:
        return BinaryOp(">", self, _wrap(other))

    def __lt__(self, other: Any) -> TdsExpr:
        return BinaryOp("<", self, _wrap(other))

    def __ge__(self, other: Any) -> TdsExpr:
        return BinaryOp(">=", self, _wrap(other))

    def __le__(self, other: Any) -> TdsExpr:
        return BinaryOp("<=", self, _wrap(other))

    def __eq__(self, other: Any) -> TdsExpr:  # type: ignore[override]
        return BinaryOp("=", self, _wrap(other))

    def __ne__(self, other: Any) -> TdsExpr:  # type: ignore[override]
        return BinaryOp("<>", self, _wrap(other))

    # --- Arithmetic ---

    def __add__(self, other: Any) -> TdsExpr:
        return BinaryOp("+", self, _wrap(other))

    def __sub__(self, other: Any) -> TdsExpr:
        return BinaryOp("-", self, _wrap(other))

    def __mul__(self, other: Any) -> TdsExpr:
        return BinaryOp("*", self, _wrap(other))

    def __truediv__(self, other: Any) -> TdsExpr:
        return BinaryOp("/", self, _wrap(other))

    # --- Boolean ---

    def __and__(self, other: Any) -> TdsExpr:
        return BinaryOp("AND", self, _wrap(other))

    def __or__(self, other: Any) -> TdsExpr:
        return BinaryOp("OR", self, _wrap(other))

    def __invert__(self) -> TdsExpr:
        return UnaryOp("NOT", self)

    # --- String operations ---

    def starts_with(self, prefix: str) -> TdsExpr:
        return BinaryOp("LIKE", self, Literal(f"{prefix}%"))

    def ends_with(self, suffix: str) -> TdsExpr:
        return BinaryOp("LIKE", self, Literal(f"%{suffix}"))

    def contains(self, substring: str) -> TdsExpr:
        return BinaryOp("LIKE", self, Literal(f"%{substring}%"))

    def upper(self) -> TdsExpr:
        return FunctionCall("UPPER", [self])

    def lower(self) -> TdsExpr:
        return FunctionCall("LOWER", [self])

    def length(self) -> TdsExpr:
        return FunctionCall("LENGTH", [self])

    # --- Null checks ---

    def is_null(self) -> TdsExpr:
        return UnaryOp("IS NULL", self, postfix=True)

    def is_not_null(self) -> TdsExpr:
        return UnaryOp("IS NOT NULL", self, postfix=True)


@dataclass(eq=False)
class ColumnRef(TdsExpr):
    """Reference to a column by name."""

    name: str
    table_alias: str | None = None

    def to_sql(self) -> str:
        if self.table_alias:
            return f'{self.table_alias}."{self.name}"'
        return f'"{self.name}"'


@dataclass(eq=False)
class Literal(TdsExpr):
    """A literal value (string, number, bool, None)."""

    value: Any

    def to_sql(self) -> str:
        if self.value is None:
            return "NULL"
        if isinstance(self.value, bool):
            return "TRUE" if self.value else "FALSE"
        if isinstance(self.value, str):
            escaped = self.value.replace("'", "''")
            return f"'{escaped}'"
        return str(self.value)


@dataclass(eq=False)
class BinaryOp(TdsExpr):
    """A binary operation: left OP right."""

    op: str
    left: TdsExpr
    right: TdsExpr

    def to_sql(self) -> str:
        left_sql = self.left.to_sql()
        right_sql = self.right.to_sql()
        # Wrap sub-expressions in parens for AND/OR to preserve precedence
        if self.op in ("AND", "OR"):
            if isinstance(self.left, BinaryOp) and self.left.op in ("AND", "OR") and self.left.op != self.op:
                left_sql = f"({left_sql})"
            if isinstance(self.right, BinaryOp) and self.right.op in ("AND", "OR") and self.right.op != self.op:
                right_sql = f"({right_sql})"
        return f"{left_sql} {self.op} {right_sql}"


@dataclass(eq=False)
class UnaryOp(TdsExpr):
    """A unary operation: OP expr (prefix) or expr OP (postfix)."""

    op: str
    operand: TdsExpr
    postfix: bool = False

    def to_sql(self) -> str:
        operand_sql = self.operand.to_sql()
        if self.postfix:
            return f"{operand_sql} {self.op}"
        return f"{self.op} {operand_sql}"


@dataclass(eq=False)
class FunctionCall(TdsExpr):
    """A SQL function call: FUNC(args...)."""

    func_name: str
    args: list[TdsExpr]

    def to_sql(self) -> str:
        args_sql = ", ".join(a.to_sql() for a in self.args)
        return f"{self.func_name}({args_sql})"


class TdsRow:
    """Proxy object that records column accesses as expression nodes.

    Used inside lambda expressions passed to filter(), extend(), join(), etc.
    Attribute access returns a ColumnRef expression.
    """

    def __init__(self, table_alias: str | None = None) -> None:
        object.__setattr__(self, "_table_alias", table_alias)

    def __getattr__(self, name: str) -> TdsExpr:
        if name.startswith("_"):
            raise AttributeError(name)
        alias = object.__getattribute__(self, "_table_alias")
        return ColumnRef(name, table_alias=alias)


def _wrap(value: Any) -> TdsExpr:
    """Wrap a raw Python value as a Literal if it isn't already an expression."""
    if isinstance(value, TdsExpr):
        return value
    return Literal(value)
