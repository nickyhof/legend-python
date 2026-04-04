"""Generate SQL from Pure ValueSpecification expression trees."""

from __future__ import annotations

from legend.core.m3.graph import PureModel
from legend.core.m3.types import Class
from legend.core.m3.values import (
    FunctionExpression,
    InstanceValue,
    LambdaFunction,
    ValueSpecification,
    VariableExpression,
)
from legend.store.relational.dialect import DefaultDialect, SqlDialect


class PureToSqlGenerator:
    """Translates a Pure getAll() -> filter() -> project() expression chain into SQL."""

    def __init__(self, model: PureModel, dialect: SqlDialect | None = None) -> None:
        self._model = model
        self._dialect: SqlDialect = dialect or DefaultDialect()

    def generate(self, expression: ValueSpecification) -> str:
        """Walk a Pure expression tree and produce SQL."""
        if isinstance(expression, FunctionExpression):
            fname = expression.function_name
            if fname == "getAll":
                return self._generate_get_all(expression)
            if fname == "filter":
                return self._generate_filter(expression)
        msg = f"Unsupported expression type: {type(expression).__name__}"
        raise ValueError(msg)

    def _generate_get_all(self, expr: FunctionExpression) -> str:
        """getAll(Class) -> SELECT * FROM table."""
        class_name = self._resolve_class_name(expr)
        quoted = self._dialect.quote_identifier(class_name)
        return f"SELECT * FROM {quoted}"

    def _generate_filter(self, expr: FunctionExpression) -> str:
        """filter(source, lambda) -> ... WHERE condition."""
        if len(expr.parameter_values) < 2:
            msg = "filter() requires a source and a lambda"
            raise ValueError(msg)
        source_expr = expr.parameter_values[0]
        lambda_expr = expr.parameter_values[1]

        base_sql = self.generate(source_expr)

        # Extract the lambda body
        condition_sql = self._extract_lambda_condition(lambda_expr)

        return f"{base_sql} WHERE {condition_sql}"

    def _extract_lambda_condition(self, expr: ValueSpecification) -> str:
        """Extract the SQL condition from a lambda expression."""
        if isinstance(expr, InstanceValue) and expr.values:
            val = expr.values[0]
            if isinstance(val, LambdaFunction):
                if val.expression_sequence:
                    return self._generate_expression(val.expression_sequence[0])
        if isinstance(expr, FunctionExpression):
            return self._generate_expression(expr)
        msg = f"Cannot extract condition from: {type(expr).__name__}"
        raise ValueError(msg)

    def _generate_expression(self, expr: ValueSpecification) -> str:
        """Convert a Pure expression to a SQL expression fragment."""
        if isinstance(expr, InstanceValue):
            return self._generate_literal(expr)
        if isinstance(expr, VariableExpression):
            return self._dialect.quote_identifier(expr.name)
        if isinstance(expr, FunctionExpression):
            return self._generate_function_expression(expr)
        msg = f"Unsupported expression: {type(expr).__name__}"
        raise ValueError(msg)

    def _generate_function_expression(self, expr: FunctionExpression) -> str:
        """Generate SQL for a function call expression."""
        fname = expr.function_name
        params = expr.parameter_values

        # Comparison operators
        if fname in ("equal", "lessThan", "greaterThan", "lessThanEqual", "greaterThanEqual"):
            return self._generate_comparison(fname, params)

        # Boolean operators
        if fname == "and":
            left = self._generate_expression(params[0])
            right = self._generate_expression(params[1])
            return f"({left} AND {right})"
        if fname == "or":
            left = self._generate_expression(params[0])
            right = self._generate_expression(params[1])
            return f"({left} OR {right})"
        if fname == "not":
            operand = self._generate_expression(params[0])
            return f"NOT ({operand})"

        # String operations
        if fname == "startsWith":
            col = self._generate_expression(params[0])
            val = self._extract_string_value(params[1])
            return f"{col} LIKE '{val}%'"
        if fname == "endsWith":
            col = self._generate_expression(params[0])
            val = self._extract_string_value(params[1])
            return f"{col} LIKE '%{val}'"
        if fname == "contains":
            col = self._generate_expression(params[0])
            val = self._extract_string_value(params[1])
            return f"{col} LIKE '%{val}%'"

        # Property access
        if fname == "property":
            return self._generate_property_access(params)

        msg = f"Unsupported function: {fname}"
        raise ValueError(msg)

    def _generate_comparison(self, fname: str, params: list[ValueSpecification]) -> str:
        """Generate a comparison expression."""
        op_map = {
            "equal": "=",
            "lessThan": "<",
            "greaterThan": ">",
            "lessThanEqual": "<=",
            "greaterThanEqual": ">=",
        }
        op = op_map[fname]
        left = self._generate_expression(params[0])
        right = self._generate_expression(params[1])
        return f"{left} {op} {right}"

    def _generate_literal(self, expr: InstanceValue) -> str:
        """Generate a SQL literal from an InstanceValue."""
        if not expr.values:
            return "NULL"
        val = expr.values[0]
        if isinstance(val, str):
            escaped = val.replace("'", "''")
            return f"'{escaped}'"
        if isinstance(val, bool):
            return self._dialect.boolean_literal(val)
        if val is None:
            return "NULL"
        return str(val)

    def _generate_property_access(self, params: list[ValueSpecification]) -> str:
        """Generate a column reference from a property access."""
        if len(params) >= 2:
            prop_name_expr = params[1]
            if isinstance(prop_name_expr, InstanceValue) and prop_name_expr.values:
                return self._dialect.quote_identifier(str(prop_name_expr.values[0]))
        msg = "Cannot resolve property access"
        raise ValueError(msg)

    def _extract_string_value(self, expr: ValueSpecification) -> str:
        """Extract a plain string value from an expression."""
        if isinstance(expr, InstanceValue) and expr.values:
            val = expr.values[0]
            if isinstance(val, str):
                return val.replace("'", "''")
        return str(expr)

    def _resolve_class_name(self, expr: FunctionExpression) -> str:
        """Resolve the class name from a getAll() expression."""
        if expr.parameter_values:
            first = expr.parameter_values[0]
            if isinstance(first, InstanceValue) and first.values:
                val = first.values[0]
                if isinstance(val, Class):
                    return val.name
                if isinstance(val, str):
                    return val
            # The generic_type of the getAll expression may reference the class
            if first.generic_type.raw_type is not None:
                return first.generic_type.raw_type.name
        # Fall back to expression's own generic_type
        if expr.generic_type.raw_type is not None:
            return expr.generic_type.raw_type.name
        msg = "Cannot resolve class name from getAll expression"
        raise ValueError(msg)
