"""Lambda parameter type inference for collection operations.

When a collection operation like ``filter``, ``map``, ``exists``, ``forAll``,
or ``find`` is applied to a typed collection, the lambda parameter type can be
inferred from the collection element type.  For example::

    $people->filter(p | $p.age > 25)

Here ``p`` should be inferred to have the same type as the elements of
``$people``.  Similarly, for ``map`` the *return* type of the expression can
be derived from the lambda body's result type.

This module provides :func:`infer_lambda_types`, which walks a list of
:class:`ValueSpecification` trees and fills in missing lambda parameter
(and, for ``map``, return) types.
"""

from __future__ import annotations

from legend.core.m3.generic_types import GenericType
from legend.core.m3.graph import PureModel
from legend.core.m3.values import (
    FunctionExpression,
    InstanceValue,
    LambdaFunction,
    SimpleFunctionExpression,
    ValueSpecification,
)

# Collection operations whose first argument is the collection and whose
# second argument is a single-parameter lambda operating on the element type.
_COLLECTION_OPS: frozenset[str] = frozenset(
    {
        "filter",
        "map",
        "exists",
        "forAll",
        "find",
        # Qualified names used by the Pure standard library
        "meta::pure::functions::collection::filter",
        "meta::pure::functions::collection::map",
        "meta::pure::functions::collection::exists",
        "meta::pure::functions::collection::forAll",
        "meta::pure::functions::collection::find",
    }
)

# The subset of collection operations where the overall expression result type
# should be inferred from the lambda body's result type.
_MAP_OPS: frozenset[str] = frozenset(
    {
        "map",
        "meta::pure::functions::collection::map",
    }
)

# Operations that always return Boolean (the predicate-based ones).
_PREDICATE_OPS: frozenset[str] = frozenset(
    {
        "exists",
        "forAll",
        "meta::pure::functions::collection::exists",
        "meta::pure::functions::collection::forAll",
    }
)

# Operations that return the same element type as the collection (filter, find).
_ELEMENT_RETURN_OPS: frozenset[str] = frozenset(
    {
        "filter",
        "find",
        "meta::pure::functions::collection::filter",
        "meta::pure::functions::collection::find",
    }
)


def infer_lambda_types(
    expressions: list[ValueSpecification],
    model: PureModel,
) -> None:
    """Walk *expressions* and infer lambda parameter types for collection ops.

    This mutates the AST in place: untyped lambda parameters receive the
    inferred :class:`GenericType`, and for ``map`` the enclosing
    ``FunctionExpression`` gets its ``generic_type`` updated.
    """
    for expr in expressions:
        _visit(expr, model)


def _visit(expr: ValueSpecification, model: PureModel) -> None:
    """Recursively visit a ValueSpecification tree."""
    if isinstance(expr, (FunctionExpression, SimpleFunctionExpression)):
        _visit_function_expression(expr, model)
    elif isinstance(expr, InstanceValue):
        _visit_instance_value(expr, model)


def _visit_instance_value(expr: InstanceValue, model: PureModel) -> None:
    """Visit children inside an InstanceValue (which may wrap lambdas)."""
    for v in expr.values:
        if isinstance(v, ValueSpecification):
            _visit(v, model)
        elif isinstance(v, LambdaFunction):
            _visit_lambda_body(v, model)


def _visit_lambda_body(lf: LambdaFunction, model: PureModel) -> None:
    """Visit the expression sequence inside a lambda."""
    for body_expr in lf.expression_sequence:
        _visit(body_expr, model)


def _visit_function_expression(expr: FunctionExpression, model: PureModel) -> None:
    """Process a function call, inferring lambda types for collection ops."""
    fname = expr.function_name

    # First, recurse into all parameter values so nested expressions are
    # processed bottom-up (inner lambdas before outer ones).
    for pv in expr.parameter_values:
        _visit(pv, model)

    if fname not in _COLLECTION_OPS:
        return

    # Collection ops have the shape: func(collection, lambda)
    if len(expr.parameter_values) < 2:
        return

    collection_expr = expr.parameter_values[0]
    lambda_expr = expr.parameter_values[1]

    # Determine the element type of the collection.
    element_type = _extract_element_type(collection_expr, model)
    if element_type is None:
        return

    # Extract the LambdaFunction from the second argument (typically an
    # InstanceValue wrapping a LambdaFunction).
    lf = _extract_lambda(lambda_expr)
    if lf is None:
        return

    # Infer parameter type if missing.
    _infer_lambda_param_type(lf, element_type)

    # Now recurse into the lambda body *again* so that the newly-typed
    # parameter can propagate into nested collection ops.
    _visit_lambda_body(lf, model)

    # Infer the return/expression type for the FunctionExpression.
    _infer_expression_return_type(expr, fname, lf, element_type, model)


def _extract_element_type(
    collection_expr: ValueSpecification,
    model: PureModel,
) -> GenericType | None:
    """Try to determine the element type of a collection expression.

    For a ``VariableExpression`` or ``FunctionExpression`` we look at the
    ``generic_type`` of the expression.  If the collection's multiplicity
    is ``[*]`` (many), the generic_type *is* the element type (Pure does
    not wrap collections in ``List<T>``).
    """
    gt = collection_expr.generic_type
    if gt is None:
        return None

    # If the generic_type has a raw_type, it represents the element type
    # of the collection (Pure convention: collections are just values with
    # multiplicity [*]).
    if gt.raw_type is not None:
        return gt

    # If the generic_type has type_arguments (e.g. List<Person>), use the
    # first type argument.
    if gt.type_arguments:
        return gt.type_arguments[0]

    return None


def _extract_lambda(expr: ValueSpecification) -> LambdaFunction | None:
    """Extract a LambdaFunction from an expression (typically InstanceValue)."""
    if isinstance(expr, InstanceValue):
        for v in expr.values:
            if isinstance(v, LambdaFunction):
                return v
    return None


def _infer_lambda_param_type(lf: LambdaFunction, element_type: GenericType) -> None:
    """Set the lambda parameter's generic_type if it is currently unresolved."""
    if lf.function_type is None:
        return
    if not lf.function_type.parameters:
        return

    param = lf.function_type.parameters[0]

    # Only infer if the parameter has no explicit type annotation.
    if _is_untyped(param.generic_type):
        param.generic_type = element_type


def _is_untyped(gt: GenericType) -> bool:
    """Return True if a GenericType is effectively empty/unresolved."""
    return gt.raw_type is None and gt.type_parameter is None and not gt.type_arguments


def _infer_expression_return_type(
    expr: FunctionExpression,
    fname: str,
    lf: LambdaFunction,
    element_type: GenericType,
    model: PureModel,
) -> None:
    """Infer the return type of the FunctionExpression based on the operation.

    - ``filter`` / ``find``: return type is the element type
    - ``map``: return type is the lambda body's result type
    - ``exists`` / ``forAll``: return type is Boolean
    """
    if fname in _ELEMENT_RETURN_OPS:
        expr.generic_type = element_type

    elif fname in _MAP_OPS:
        body_type = _infer_lambda_body_type(lf, model)
        if body_type is not None:
            expr.generic_type = body_type
            # Also set the lambda's return type
            if lf.function_type is not None:
                lf.function_type.return_type = body_type

    elif fname in _PREDICATE_OPS:
        try:
            expr.generic_type = model.boolean_type()
        except KeyError:
            pass


def _infer_lambda_body_type(
    lf: LambdaFunction,
    model: PureModel,
) -> GenericType | None:
    """Infer the result type of a lambda from its last expression."""
    if not lf.expression_sequence:
        return None

    last_expr = lf.expression_sequence[-1]
    return _infer_expr_type(last_expr, model)


def _infer_expr_type(
    expr: ValueSpecification,
    model: PureModel,
) -> GenericType | None:
    """Try to determine the type of an expression from its generic_type."""
    gt = expr.generic_type
    if gt is not None and (gt.raw_type is not None or gt.type_parameter is not None):
        return gt

    # For property access (FunctionExpression with function_name="property"),
    # the type comes from the property definition.
    if isinstance(expr, (FunctionExpression, SimpleFunctionExpression)):
        if expr.function_name == "property" and len(expr.parameter_values) >= 2:
            return _infer_property_access_type(expr, model)

    return None


def _infer_property_access_type(
    expr: FunctionExpression,
    model: PureModel,
) -> GenericType | None:
    """Infer the type of a property access expression like $p.age."""
    if len(expr.parameter_values) < 2:
        return None

    obj_expr = expr.parameter_values[0]
    prop_name_expr = expr.parameter_values[1]

    # Get the property name
    prop_name: str | None = None
    if isinstance(prop_name_expr, InstanceValue) and prop_name_expr.values:
        v = prop_name_expr.values[0]
        if isinstance(v, str):
            prop_name = v

    if prop_name is None:
        return None

    # Get the object type
    obj_type = obj_expr.generic_type
    if obj_type is None or obj_type.raw_type is None:
        return None

    from legend.core.m3.types import Class

    raw = obj_type.raw_type
    if not isinstance(raw, Class):
        return None

    prop = raw.get_property(prop_name)
    if prop is None:
        return None

    return prop.generic_type
