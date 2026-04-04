"""Tests for the Pure tree-walking interpreter (Phase 4)."""

from __future__ import annotations

from typing import Any

import pytest

from legend.core.m3.functions import (
    ConcreteFunctionDefinition,
    FunctionType,
)
from legend.core.m3.generic_types import GenericType
from legend.core.m3.graph import PureModel
from legend.core.m3.multiplicity import PURE_ONE, ZERO_MANY
from legend.core.m3.properties import Property
from legend.core.m3.types import Class
from legend.core.m3.values import (
    InstanceValue,
    LambdaFunction,
    SimpleFunctionExpression,
    ValueSpecification,
    VariableExpression,
)
from legend.core.m4.core_instance import DynamicCoreInstance
from legend.interpreter.interpreter import PureInterpreter
from legend.interpreter.variable_context import VariableContext

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


@pytest.fixture()
def model() -> PureModel:
    return PureModel()


@pytest.fixture()
def interp(model: PureModel) -> PureInterpreter:
    return PureInterpreter(model)


def make_string(value: str, model: PureModel) -> InstanceValue:
    return InstanceValue(generic_type=model.string_type(), multiplicity=PURE_ONE, values=[value])


def make_int(value: int, model: PureModel) -> InstanceValue:
    return InstanceValue(generic_type=model.integer_type(), multiplicity=PURE_ONE, values=[value])


def make_float(value: float, model: PureModel) -> InstanceValue:
    return InstanceValue(generic_type=model.float_type(), multiplicity=PURE_ONE, values=[value])


def make_bool(value: bool, model: PureModel) -> InstanceValue:
    return InstanceValue(generic_type=model.boolean_type(), multiplicity=PURE_ONE, values=[value])


def make_collection(values: list[Any], model: PureModel) -> InstanceValue:
    return InstanceValue(generic_type=model.integer_type(), multiplicity=ZERO_MANY, values=values)


def make_var(name: str, model: PureModel) -> VariableExpression:
    return VariableExpression(generic_type=GenericType(), multiplicity=PURE_ONE, name=name)


def make_func_expr(
    function_name: str,
    params: list[ValueSpecification],
    model: PureModel,
    *,
    generic_type: GenericType | None = None,
) -> SimpleFunctionExpression:
    gt = generic_type if generic_type is not None else GenericType()
    return SimpleFunctionExpression(
        generic_type=gt,
        multiplicity=PURE_ONE,
        function_name=function_name,
        parameter_values=params,
    )


# ---------------------------------------------------------------------------
# 1. Evaluate literal InstanceValues
# ---------------------------------------------------------------------------


class TestLiterals:
    def test_string_literal(self, interp: PureInterpreter, model: PureModel) -> None:
        expr = make_string("hello", model)
        assert interp.evaluate_expression(expr) == "hello"

    def test_int_literal(self, interp: PureInterpreter, model: PureModel) -> None:
        expr = make_int(42, model)
        assert interp.evaluate_expression(expr) == 42

    def test_float_literal(self, interp: PureInterpreter, model: PureModel) -> None:
        expr = make_float(3.14, model)
        assert interp.evaluate_expression(expr) == pytest.approx(3.14)

    def test_bool_literal(self, interp: PureInterpreter, model: PureModel) -> None:
        expr = make_bool(True, model)
        assert interp.evaluate_expression(expr) is True

    def test_empty_instance_value(self, interp: PureInterpreter, model: PureModel) -> None:
        expr = InstanceValue(generic_type=GenericType(), multiplicity=PURE_ONE, values=[])
        assert interp.evaluate_expression(expr) is None

    def test_multi_value_instance(self, interp: PureInterpreter, model: PureModel) -> None:
        expr = InstanceValue(
            generic_type=model.integer_type(),
            multiplicity=ZERO_MANY,
            values=[1, 2, 3],
        )
        assert interp.evaluate_expression(expr) == [1, 2, 3]


# ---------------------------------------------------------------------------
# 2. Evaluate variable references
# ---------------------------------------------------------------------------


class TestVariables:
    def test_variable_lookup(self, interp: PureInterpreter, model: PureModel) -> None:
        var = make_var("x", model)
        ctx = VariableContext(bindings={"x": 99})
        assert interp.evaluate_expression(var, ctx) == 99

    def test_variable_not_found(self, interp: PureInterpreter, model: PureModel) -> None:
        var = make_var("missing", model)
        with pytest.raises(KeyError, match="missing"):
            interp.evaluate_expression(var)

    def test_nested_scope(self, interp: PureInterpreter, model: PureModel) -> None:
        parent = VariableContext(bindings={"a": 1})
        child = parent.with_binding("b", 2)
        var_a = make_var("a", model)
        var_b = make_var("b", model)
        assert interp.evaluate_expression(var_a, child) == 1
        assert interp.evaluate_expression(var_b, child) == 2


# ---------------------------------------------------------------------------
# 3. Evaluate arithmetic
# ---------------------------------------------------------------------------


class TestArithmetic:
    def test_plus(self, interp: PureInterpreter, model: PureModel) -> None:
        # plus([3, 4]) = 7
        expr = make_func_expr(
            "plus",
            [make_collection([3, 4], model)],
            model,
        )
        assert interp.evaluate_expression(expr) == 7

    def test_minus(self, interp: PureInterpreter, model: PureModel) -> None:
        expr = make_func_expr("minus", [make_int(10, model), make_int(3, model)], model)
        assert interp.evaluate_expression(expr) == 7

    def test_times(self, interp: PureInterpreter, model: PureModel) -> None:
        expr = make_func_expr(
            "times",
            [make_collection([5, 6], model)],
            model,
        )
        assert interp.evaluate_expression(expr) == 30

    def test_divide(self, interp: PureInterpreter, model: PureModel) -> None:
        expr = make_func_expr("divide", [make_int(10, model), make_int(4, model)], model)
        assert interp.evaluate_expression(expr) == pytest.approx(2.5)


# ---------------------------------------------------------------------------
# 4. Evaluate comparisons
# ---------------------------------------------------------------------------


class TestComparisons:
    def test_less_than_true(self, interp: PureInterpreter, model: PureModel) -> None:
        expr = make_func_expr("lessThan", [make_int(3, model), make_int(5, model)], model)
        assert interp.evaluate_expression(expr) is True

    def test_less_than_false(self, interp: PureInterpreter, model: PureModel) -> None:
        expr = make_func_expr("lessThan", [make_int(5, model), make_int(3, model)], model)
        assert interp.evaluate_expression(expr) is False

    def test_greater_than(self, interp: PureInterpreter, model: PureModel) -> None:
        expr = make_func_expr("greaterThan", [make_int(10, model), make_int(2, model)], model)
        assert interp.evaluate_expression(expr) is True

    def test_equal_true(self, interp: PureInterpreter, model: PureModel) -> None:
        expr = make_func_expr("equal", [make_int(7, model), make_int(7, model)], model)
        assert interp.evaluate_expression(expr) is True

    def test_equal_false(self, interp: PureInterpreter, model: PureModel) -> None:
        expr = make_func_expr("equal", [make_int(7, model), make_int(8, model)], model)
        assert interp.evaluate_expression(expr) is False


# ---------------------------------------------------------------------------
# 5. Evaluate string concatenation
# ---------------------------------------------------------------------------


class TestStringConcat:
    def test_string_plus(self, interp: PureInterpreter, model: PureModel) -> None:
        # meta::pure::functions::string::plus takes a list of strings
        collection = InstanceValue(
            generic_type=model.string_type(),
            multiplicity=ZERO_MANY,
            values=["Hello", ", ", "World!"],
        )
        expr = make_func_expr(
            "meta::pure::functions::string::plus",
            [collection],
            model,
        )
        assert interp.evaluate_expression(expr) == "Hello, World!"


# ---------------------------------------------------------------------------
# 6. Evaluate let bindings and expression sequences
# ---------------------------------------------------------------------------


class TestLetBindings:
    def test_let_and_reference(self, interp: PureInterpreter, model: PureModel) -> None:
        # let('x', 42); $x
        let_expr = make_func_expr(
            "letFunction",
            [make_string("x", model), make_int(42, model)],
            model,
        )
        var_x = make_var("x", model)

        # Use executor directly for sequence evaluation
        result = interp._executor.evaluate_sequence([let_expr, var_x], VariableContext())
        assert result == 42

    def test_multiple_lets(self, interp: PureInterpreter, model: PureModel) -> None:
        # let('a', 10); let('b', 20); plus([$a, $b])
        let_a = make_func_expr(
            "letFunction",
            [make_string("a", model), make_int(10, model)],
            model,
        )
        let_b = make_func_expr(
            "letFunction",
            [make_string("b", model), make_int(20, model)],
            model,
        )
        # plus([$a, $b]) — build as plus with a collection containing var refs
        var_a = make_var("a", model)
        var_b = make_var("b", model)
        # We need an InstanceValue containing the two var expressions
        collection = InstanceValue(
            generic_type=model.integer_type(),
            multiplicity=ZERO_MANY,
            values=[var_a, var_b],
        )
        add_expr = make_func_expr("plus", [collection], model)

        result = interp._executor.evaluate_sequence([let_a, let_b, add_expr], VariableContext())
        assert result == 30


# ---------------------------------------------------------------------------
# 7. Evaluate if/then/else
# ---------------------------------------------------------------------------


class TestIfThenElse:
    def _make_lambda(self, body: list[ValueSpecification]) -> InstanceValue:
        """Wrap body expressions in a LambdaFunction inside an InstanceValue."""
        lf = LambdaFunction(expression_sequence=body)
        return InstanceValue(
            generic_type=GenericType(),
            multiplicity=PURE_ONE,
            values=[lf],
        )

    def test_if_true_branch(self, interp: PureInterpreter, model: PureModel) -> None:
        then_branch = self._make_lambda([make_string("yes", model)])
        else_branch = self._make_lambda([make_string("no", model)])
        expr = make_func_expr(
            "if",
            [make_bool(True, model), then_branch, else_branch],
            model,
        )
        assert interp.evaluate_expression(expr) == "yes"

    def test_if_false_branch(self, interp: PureInterpreter, model: PureModel) -> None:
        then_branch = self._make_lambda([make_string("yes", model)])
        else_branch = self._make_lambda([make_string("no", model)])
        expr = make_func_expr(
            "if",
            [make_bool(False, model), then_branch, else_branch],
            model,
        )
        assert interp.evaluate_expression(expr) == "no"


# ---------------------------------------------------------------------------
# 8. Evaluate a user-defined function call
# ---------------------------------------------------------------------------


class TestUserFunction:
    def test_call_user_function(self, interp: PureInterpreter, model: PureModel) -> None:
        # Define: function myPkg::double(n: Integer[1]): Integer[1] { plus([$n, $n]) }
        param = VariableExpression(generic_type=model.integer_type(), multiplicity=PURE_ONE, name="n")
        func_type = FunctionType(
            parameters=[param],
            return_type=model.integer_type(),
        )
        var_n = make_var("n", model)
        collection = InstanceValue(
            generic_type=model.integer_type(),
            multiplicity=ZERO_MANY,
            values=[var_n, var_n],
        )
        body_expr = make_func_expr("plus", [collection], model)

        pkg = model.get_or_create_package("myPkg")
        func = ConcreteFunctionDefinition(
            name="double",
            function_type=func_type,
            expression_sequence=[body_expr],
        )
        func.package = pkg
        model.add_function(func)

        # Call via interpreter.execute
        result = interp.execute("myPkg::double", [5])
        assert result == 10


# ---------------------------------------------------------------------------
# 9. Evaluate property access on a DynamicCoreInstance
# ---------------------------------------------------------------------------


class TestPropertyAccess:
    def test_property_access(self, interp: PureInterpreter, model: PureModel) -> None:
        # Register a class and create an instance
        cls = Class(name="Person")
        cls.properties.append(Property(name="name", generic_type=model.string_type(), multiplicity=PURE_ONE))
        pkg = model.get_or_create_package("test")
        pkg.add_child(cls)
        model.add_class(cls)

        instance = interp.create_instance("test::Person", {"name": "Alice"})
        ctx = VariableContext(bindings={"p": instance})

        # Build: $p.name  =>  FunctionExpression(function_name="name", params=[$p])
        var_p = make_var("p", model)
        expr = make_func_expr("name", [var_p], model)

        result = interp.evaluate_expression(expr, ctx)
        assert result == "Alice"


# ---------------------------------------------------------------------------
# 10. Evaluate filter/map with lambdas
# ---------------------------------------------------------------------------


class TestFilterMap:
    def test_filter(self, interp: PureInterpreter, model: PureModel) -> None:
        # filter([1,2,3,4,5], {x | greaterThan($x, 3)})
        collection = make_collection([1, 2, 3, 4, 5], model)

        # Lambda: {x | greaterThan($x, 3)}
        param_x = VariableExpression(generic_type=model.integer_type(), multiplicity=PURE_ONE, name="x")
        lambda_body = make_func_expr(
            "greaterThan",
            [make_var("x", model), make_int(3, model)],
            model,
        )
        lf = LambdaFunction(
            function_type=FunctionType(parameters=[param_x]),
            expression_sequence=[lambda_body],
        )
        lambda_iv = InstanceValue(generic_type=GenericType(), multiplicity=PURE_ONE, values=[lf])

        expr = make_func_expr(
            "meta::pure::functions::collection::filter",
            [collection, lambda_iv],
            model,
        )
        result = interp.evaluate_expression(expr)
        assert result == [4, 5]

    def test_map(self, interp: PureInterpreter, model: PureModel) -> None:
        # map([1,2,3], {x | plus([$x, 10])})
        collection = make_collection([1, 2, 3], model)

        param_x = VariableExpression(generic_type=model.integer_type(), multiplicity=PURE_ONE, name="x")
        var_x = make_var("x", model)
        add_body = make_func_expr(
            "plus",
            [
                InstanceValue(
                    generic_type=model.integer_type(),
                    multiplicity=ZERO_MANY,
                    values=[var_x, make_int(10, model)],
                )
            ],
            model,
        )
        lf = LambdaFunction(
            function_type=FunctionType(parameters=[param_x]),
            expression_sequence=[add_body],
        )
        lambda_iv = InstanceValue(generic_type=GenericType(), multiplicity=PURE_ONE, values=[lf])

        expr = make_func_expr(
            "meta::pure::functions::collection::map",
            [collection, lambda_iv],
            model,
        )
        result = interp.evaluate_expression(expr)
        assert result == [11, 12, 13]


# ---------------------------------------------------------------------------
# 11. Create instance and access properties
# ---------------------------------------------------------------------------


class TestCreateInstance:
    def test_create_and_access(self, interp: PureInterpreter, model: PureModel) -> None:
        cls = Class(name="Car")
        cls.properties.append(Property(name="brand", generic_type=model.string_type(), multiplicity=PURE_ONE))
        cls.properties.append(Property(name="year", generic_type=model.integer_type(), multiplicity=PURE_ONE))
        pkg = model.get_or_create_package("test")
        pkg.add_child(cls)
        model.add_class(cls)

        instance = interp.create_instance("test::Car", {"brand": "Toyota", "year": 2024})
        assert isinstance(instance, DynamicCoreInstance)
        assert instance.get_property_value("brand") == "Toyota"
        assert instance.get_property_value("year") == 2024


# ---------------------------------------------------------------------------
# VariableContext unit tests
# ---------------------------------------------------------------------------


class TestVariableContext:
    def test_empty_context_raises(self) -> None:
        ctx = VariableContext()
        with pytest.raises(KeyError, match="nope"):
            ctx.get("nope")

    def test_with_binding(self) -> None:
        ctx = VariableContext().with_binding("x", 10)
        assert ctx.get("x") == 10

    def test_parent_lookup(self) -> None:
        parent = VariableContext(bindings={"a": 1})
        child = parent.with_binding("b", 2)
        assert child.get("a") == 1
        assert child.get("b") == 2

    def test_shadowing(self) -> None:
        parent = VariableContext(bindings={"x": "old"})
        child = parent.with_binding("x", "new")
        assert child.get("x") == "new"

    def test_has(self) -> None:
        ctx = VariableContext(bindings={"y": 42})
        assert ctx.has("y") is True
        assert ctx.has("z") is False
