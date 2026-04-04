"""Generate Pure expression text from ValueSpecification trees."""

from __future__ import annotations

from legend.core.m3.values import (
    FunctionExpression,
    InstanceValue,
    LambdaFunction,
    ValueSpecification,
    VariableExpression,
)

# Binary operators: function_name -> (Pure operator, precedence)
# Higher precedence binds tighter.
_BINARY_OPS: dict[str, tuple[str, int]] = {
    "or": ("||", 1),
    "and": ("&&", 2),
    "equal": ("==", 3),
    "notEqual": ("!=", 3),
    "lessThan": ("<", 4),
    "greaterThan": (">", 4),
    "lessThanEqual": ("<=", 4),
    "greaterThanEqual": (">=", 4),
    "plus": ("+", 5),
    "minus": ("-", 5),
    "times": ("*", 6),
    "divide": ("/", 6),
}

_UNARY_OPS: dict[str, str] = {
    "not": "!",
}


def generate_expression(expr: ValueSpecification, parent_precedence: int = 0) -> str:
    """Generate Pure expression text from a ValueSpecification tree.

    Args:
        expr: The expression to generate.
        parent_precedence: The precedence of the enclosing expression, used
            for parenthesization decisions.

    Returns:
        A string of valid Pure expression syntax.
    """
    if isinstance(expr, InstanceValue):
        return _generate_instance_value(expr, parent_precedence)
    if isinstance(expr, VariableExpression):
        return f"${expr.name}"
    if isinstance(expr, FunctionExpression):
        return _generate_function_expression(expr, parent_precedence)
    # Fallback
    return str(expr)


def generate_lambda(lam: LambdaFunction) -> str:
    """Generate Pure text for a lambda expression."""
    ft = lam.function_type
    if ft and ft.parameters:
        params = ", ".join(_format_lambda_param(p) for p in ft.parameters)
        body = _generate_body(lam.expression_sequence)
        return f"{{{params} | {body}}}"
    else:
        body = _generate_body(lam.expression_sequence)
        return f"|{body}"


def _format_lambda_param(p: VariableExpression) -> str:
    """Format a lambda parameter, including type if resolved."""
    from legend.codegen.pure_generator import format_multiplicity, format_type

    gt = p.generic_type
    # If the generic type is unresolved/empty, just use the name
    if gt.raw_type is None and gt.type_parameter is None:
        # Check if it's an UnresolvedGenericType with a type_path
        from legend.language.unresolved import UnresolvedGenericType

        if isinstance(gt, UnresolvedGenericType) and gt.type_path:
            return f"{p.name}: {gt.type_path}{p.multiplicity}"
        return p.name
    return f"{p.name}: {format_type(gt)}{format_multiplicity(p.multiplicity)}"


def _generate_body(exprs: list[ValueSpecification]) -> str:
    """Generate the body of a lambda or function as semicolon-separated expressions."""
    parts = [generate_expression(e) for e in exprs]
    return "; ".join(parts)


def _generate_instance_value(iv: InstanceValue, parent_precedence: int) -> str:
    """Generate Pure text for an InstanceValue."""
    if len(iv.values) == 1:
        val = iv.values[0]
        if isinstance(val, LambdaFunction):
            return generate_lambda(val)
        if isinstance(val, str):
            # Check if this is an enum reference or identifier (not a string literal)
            # by looking at the generic type
            from legend.language.unresolved import UnresolvedGenericType

            if isinstance(iv.generic_type, UnresolvedGenericType):
                tp = iv.generic_type.type_path
                # If the type path is String, it's a string literal
                if tp == "String":
                    return f"'{_escape_string(val)}'"
                # Otherwise it's an identifier/enum reference
                return val
            if iv.generic_type.raw_type is not None:
                from legend.core.m3.types import PrimitiveType

                if isinstance(iv.generic_type.raw_type, PrimitiveType) and iv.generic_type.raw_type.name == "String":
                    return f"'{_escape_string(val)}'"
            # Default: treat as identifier/reference
            return val
        if isinstance(val, bool):
            return "true" if val else "false"
        if isinstance(val, int):
            return str(val)
        if isinstance(val, float):
            return str(val)
        if isinstance(val, ValueSpecification):
            return generate_expression(val, parent_precedence)
        return str(val)
    if len(iv.values) == 0:
        return "[]"
    # Collection literal
    items = ", ".join(
        generate_expression(v) if isinstance(v, ValueSpecification) else _format_literal(v) for v in iv.values
    )
    return f"[{items}]"


def _escape_string(s: str) -> str:
    """Escape single quotes in a Pure string literal."""
    return s.replace("'", "\\'")


def _format_literal(val: object) -> str:
    """Format a Python literal as a Pure literal."""
    if isinstance(val, str):
        return f"'{_escape_string(val)}'"
    if isinstance(val, bool):
        return "true" if val else "false"
    return str(val)


def _generate_function_expression(fe: FunctionExpression, parent_precedence: int) -> str:
    """Generate Pure text for a FunctionExpression."""
    fname = fe.function_name

    # Property access: property(expr, 'propName')
    if fname == "property" and len(fe.parameter_values) == 2:
        obj = generate_expression(fe.parameter_values[0], 0)
        prop_iv = fe.parameter_values[1]
        if isinstance(prop_iv, InstanceValue) and prop_iv.values:
            prop_name = prop_iv.values[0]
        else:
            prop_name = str(prop_iv)
        return f"{obj}.{prop_name}"

    # Unary operators
    if fname in _UNARY_OPS and len(fe.parameter_values) == 1:
        op = _UNARY_OPS[fname]
        operand = generate_expression(fe.parameter_values[0], 10)
        return f"{op}{operand}"

    # Unary minus (special: minus with 1 arg)
    if fname == "minus" and len(fe.parameter_values) == 1:
        operand = generate_expression(fe.parameter_values[0], 10)
        return f"-{operand}"

    # Binary operators
    if fname in _BINARY_OPS and len(fe.parameter_values) == 2:
        op_str, prec = _BINARY_OPS[fname]
        left = generate_expression(fe.parameter_values[0], prec)
        right = generate_expression(fe.parameter_values[1], prec + 1)
        result = f"{left} {op_str} {right}"
        if prec < parent_precedence:
            return f"({result})"
        return result

    # let expression
    if fname == "letFunction" and len(fe.parameter_values) == 2:
        name_val = fe.parameter_values[0]
        if isinstance(name_val, InstanceValue) and name_val.values:
            var_name = name_val.values[0]
        else:
            var_name = str(name_val)
        value = generate_expression(fe.parameter_values[1])
        return f"let {var_name} = {value}"

    # if expression
    if fname == "if" and len(fe.parameter_values) == 3:
        cond = generate_expression(fe.parameter_values[0])
        then_expr = generate_expression(fe.parameter_values[1])
        else_expr = generate_expression(fe.parameter_values[2])
        return f"if({cond}, {then_expr}, {else_expr})"

    # Method call on first arg (dot-style): detected by checking if first arg
    # looks like a variable or property access, and the function is a simple name
    # Arrow-style collection operations (common in Pure)
    _ARROW_FUNCTIONS = {
        "filter",
        "map",
        "all",
        "exists",
        "forAll",
        "sort",
        "sortBy",
        "groupBy",
        "distinct",
        "flatten",
        "first",
        "toOne",
        "toOneMany",
        "size",
        "isEmpty",
        "isNotEmpty",
        "contains",
        "indexOf",
        "at",
        "take",
        "drop",
        "slice",
        "reverse",
        "zip",
        "fold",
        "reduce",
        "concatenate",
        "removeDuplicates",
        "project",
        "extend",
        "rename",
        "join",
        "limit",
        "restrict",
        "col",
        "asc",
        "desc",
    }
    if fname in _ARROW_FUNCTIONS and len(fe.parameter_values) >= 1:
        target = generate_expression(fe.parameter_values[0])
        args = ", ".join(generate_expression(a) for a in fe.parameter_values[1:])
        return f"{target}->{fname}({args})"

    # Regular function call (possibly with dot-method syntax for known patterns)
    # If first arg is a variable/property and it looks like a method call,
    # render as dot-method
    if (
        len(fe.parameter_values) >= 1
        and "::" not in fname
        and fname
        not in (
            "plus",
            "minus",
            "times",
            "divide",
            "equal",
            "notEqual",
            "lessThan",
            "greaterThan",
            "lessThanEqual",
            "greaterThanEqual",
            "and",
            "or",
            "not",
            "property",
            "letFunction",
            "if",
        )
    ):
        # Check if this looks like a method call (first arg is a variable or property access)
        first_arg = fe.parameter_values[0]
        if isinstance(first_arg, (VariableExpression, FunctionExpression)):
            if isinstance(first_arg, FunctionExpression) and first_arg.function_name == "property":
                # Dot method call
                target = generate_expression(first_arg)
                args = ", ".join(generate_expression(a) for a in fe.parameter_values[1:])
                return f"{target}.{fname}({args})"

    # Default: plain function call
    args = ", ".join(generate_expression(a) for a in fe.parameter_values)
    return f"{fname}({args})"
