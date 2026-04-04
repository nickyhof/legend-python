"""Extended interpreter tests: match, new, qualified properties, multi-expression bodies, if, collections."""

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
from legend.core.m3.types import Class, make_generic_type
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


def _make_lambda_iv(
    body: list[ValueSpecification],
    param_name: str | None = None,
    param_type: GenericType | None = None,
) -> InstanceValue:
    """Wrap body expressions in a LambdaFunction inside an InstanceValue."""
    if param_name is not None:
        param_gt = param_type if param_type is not None else GenericType()
        param = VariableExpression(generic_type=param_gt, multiplicity=PURE_ONE, name=param_name)
        ft = FunctionType(parameters=[param])
    else:
        ft = FunctionType()
    lf = LambdaFunction(function_type=ft, expression_sequence=body)
    return InstanceValue(
        generic_type=GenericType(),
        multiplicity=PURE_ONE,
        values=[lf],
    )


# ---------------------------------------------------------------------------
# 1. Match/case expressions
# ---------------------------------------------------------------------------


class TestMatchExpression:
    """Test match(value, [lambdas]) pattern matching by parameter type."""

    def test_match_string(self, interp: PureInterpreter, model: PureModel) -> None:
        """Match should pick the String branch for a string value."""
        string_gt = model.string_type()
        int_gt = model.integer_type()

        # Lambda for String: {s: String[1] | 'got string: ' + $s}
        string_body = make_func_expr("plus", [make_string("got string: ", model), make_var("s", model)], model)
        string_lambda = LambdaFunction(
            function_type=FunctionType(
                parameters=[VariableExpression(generic_type=string_gt, multiplicity=PURE_ONE, name="s")]
            ),
            expression_sequence=[string_body],
        )

        # Lambda for Integer: {i: Integer[1] | 'got int'}
        int_lambda = LambdaFunction(
            function_type=FunctionType(
                parameters=[VariableExpression(generic_type=int_gt, multiplicity=PURE_ONE, name="i")]
            ),
            expression_sequence=[make_string("got int", model)],
        )

        lambdas_iv = InstanceValue(
            generic_type=GenericType(),
            multiplicity=ZERO_MANY,
            values=[string_lambda, int_lambda],
        )

        expr = make_func_expr("match", [make_string("hello", model), lambdas_iv], model)
        result = interp.evaluate_expression(expr)
        assert result == "got string: hello"

    def test_match_integer(self, interp: PureInterpreter, model: PureModel) -> None:
        """Match should pick the Integer branch for an int value."""
        string_gt = model.string_type()
        int_gt = model.integer_type()

        string_lambda = LambdaFunction(
            function_type=FunctionType(
                parameters=[VariableExpression(generic_type=string_gt, multiplicity=PURE_ONE, name="s")]
            ),
            expression_sequence=[make_string("got string", model)],
        )

        int_lambda = LambdaFunction(
            function_type=FunctionType(
                parameters=[VariableExpression(generic_type=int_gt, multiplicity=PURE_ONE, name="i")]
            ),
            expression_sequence=[make_string("got int", model)],
        )

        lambdas_iv = InstanceValue(
            generic_type=GenericType(),
            multiplicity=ZERO_MANY,
            values=[string_lambda, int_lambda],
        )

        expr = make_func_expr("match", [make_int(42, model), lambdas_iv], model)
        result = interp.evaluate_expression(expr)
        assert result == "got int"

    def test_match_any_fallback(self, interp: PureInterpreter, model: PureModel) -> None:
        """Match with Any[1] should act as a catch-all fallback."""
        string_gt = model.string_type()
        any_gt = make_generic_type(model.any_type)

        string_lambda = LambdaFunction(
            function_type=FunctionType(
                parameters=[VariableExpression(generic_type=string_gt, multiplicity=PURE_ONE, name="s")]
            ),
            expression_sequence=[make_string("got string", model)],
        )

        any_lambda = LambdaFunction(
            function_type=FunctionType(
                parameters=[VariableExpression(generic_type=any_gt, multiplicity=PURE_ONE, name="a")]
            ),
            expression_sequence=[make_string("got something else", model)],
        )

        lambdas_iv = InstanceValue(
            generic_type=GenericType(),
            multiplicity=ZERO_MANY,
            values=[string_lambda, any_lambda],
        )

        # Pass a float, which should not match String but should match Any
        expr = make_func_expr("match", [make_float(3.14, model), lambdas_iv], model)
        result = interp.evaluate_expression(expr)
        assert result == "got something else"

    def test_match_no_match_raises(self, interp: PureInterpreter, model: PureModel) -> None:
        """Match should raise when no branch matches."""
        string_gt = model.string_type()

        string_lambda = LambdaFunction(
            function_type=FunctionType(
                parameters=[VariableExpression(generic_type=string_gt, multiplicity=PURE_ONE, name="s")]
            ),
            expression_sequence=[make_string("got string", model)],
        )

        lambdas_iv = InstanceValue(
            generic_type=GenericType(),
            multiplicity=ZERO_MANY,
            values=[string_lambda],
        )

        expr = make_func_expr("match", [make_int(42, model), lambdas_iv], model)
        with pytest.raises(RuntimeError, match="No matching branch"):
            interp.evaluate_expression(expr)

    def test_match_with_class_type(self, interp: PureInterpreter, model: PureModel) -> None:
        """Match should match DynamicCoreInstance against class type."""
        cls = Class(name="Dog")
        cls.properties.append(Property(name="name", generic_type=model.string_type(), multiplicity=PURE_ONE))
        pkg = model.get_or_create_package("test")
        pkg.add_child(cls)
        model.add_class(cls)

        dog_gt = make_generic_type(cls)
        string_gt = model.string_type()

        # Lambda for String
        string_lambda = LambdaFunction(
            function_type=FunctionType(
                parameters=[VariableExpression(generic_type=string_gt, multiplicity=PURE_ONE, name="s")]
            ),
            expression_sequence=[make_string("got string", model)],
        )

        # Lambda for Dog — access the name property
        dog_name_expr = make_func_expr("name", [make_var("d", model)], model)
        dog_lambda = LambdaFunction(
            function_type=FunctionType(
                parameters=[VariableExpression(generic_type=dog_gt, multiplicity=PURE_ONE, name="d")]
            ),
            expression_sequence=[dog_name_expr],
        )

        lambdas_iv = InstanceValue(
            generic_type=GenericType(),
            multiplicity=ZERO_MANY,
            values=[string_lambda, dog_lambda],
        )

        instance = interp.create_instance("test::Dog", {"name": "Rex"})
        ctx = VariableContext(bindings={"myDog": instance})
        expr = make_func_expr("match", [make_var("myDog", model), lambdas_iv], model)
        result = interp.evaluate_expression(expr, ctx)
        assert result == "Rex"


# ---------------------------------------------------------------------------
# 2. New expressions (object instantiation)
# ---------------------------------------------------------------------------


class TestNewExpression:
    """Test new(ClassName, properties) object instantiation."""

    def test_new_with_dict_properties(self, interp: PureInterpreter, model: PureModel) -> None:
        """new should create a DynamicCoreInstance with properties set."""
        cls = Class(name="Person")
        cls.properties.append(Property(name="firstName", generic_type=model.string_type(), multiplicity=PURE_ONE))
        cls.properties.append(Property(name="age", generic_type=model.integer_type(), multiplicity=PURE_ONE))
        pkg = model.get_or_create_package("my")
        pkg.add_child(cls)
        model.add_class(cls)

        # Build new expression with dict-style properties
        class_name = make_string("my::Person", model)
        props = InstanceValue(
            generic_type=GenericType(),
            multiplicity=ZERO_MANY,
            values=[{"firstName": "Alice", "age": 30}],
        )
        expr = make_func_expr("new", [class_name, props], model)
        result = interp.evaluate_expression(expr)

        assert isinstance(result, DynamicCoreInstance)
        assert result.get_property_value("firstName") == "Alice"
        assert result.get_property_value("age") == 30

    def test_new_via_interpreter_create_instance(self, interp: PureInterpreter, model: PureModel) -> None:
        """Verify create_instance works for the same scenario."""
        cls = Class(name="Car")
        cls.properties.append(Property(name="brand", generic_type=model.string_type(), multiplicity=PURE_ONE))
        pkg = model.get_or_create_package("my")
        pkg.add_child(cls)
        model.add_class(cls)

        instance = interp.create_instance("my::Car", {"brand": "Toyota"})
        assert isinstance(instance, DynamicCoreInstance)
        assert instance.get_property_value("brand") == "Toyota"

    def test_new_property_access(self, interp: PureInterpreter, model: PureModel) -> None:
        """After new, should be able to access properties via interpreter."""
        cls = Class(name="Item")
        cls.properties.append(Property(name="label", generic_type=model.string_type(), multiplicity=PURE_ONE))
        pkg = model.get_or_create_package("my")
        pkg.add_child(cls)
        model.add_class(cls)

        # Create via new expression
        class_name = make_string("my::Item", model)
        props = InstanceValue(
            generic_type=GenericType(),
            multiplicity=ZERO_MANY,
            values=[{"label": "Widget"}],
        )
        new_expr = make_func_expr("new", [class_name, props], model)
        instance = interp.evaluate_expression(new_expr)

        # Access property
        ctx = VariableContext(bindings={"item": instance})
        access_expr = make_func_expr("label", [make_var("item", model)], model)
        result = interp.evaluate_expression(access_expr, ctx)
        assert result == "Widget"


# ---------------------------------------------------------------------------
# 3. Qualified property access (properties with parameters)
# ---------------------------------------------------------------------------


class TestQualifiedPropertyAccess:
    """Test property access with parameters, e.g. $person.addresses(0)."""

    def test_indexed_property_access(self, interp: PureInterpreter, model: PureModel) -> None:
        """$obj.items(0) should return the first element of a multi-valued property."""
        cls = Class(name="Bag")
        cls.properties.append(Property(name="items", generic_type=model.string_type(), multiplicity=ZERO_MANY))
        pkg = model.get_or_create_package("test")
        pkg.add_child(cls)
        model.add_class(cls)

        instance = interp.create_instance("test::Bag", {"items": ["apple", "banana", "cherry"]})
        ctx = VariableContext(bindings={"bag": instance})

        # Build: $bag.items(1) => FunctionExpression("items", [$bag, 1])
        expr = make_func_expr(
            "items",
            [make_var("bag", model), make_int(1, model)],
            model,
        )
        result = interp.evaluate_expression(expr, ctx)
        assert result == "banana"

    def test_indexed_property_access_via_property_name(self, interp: PureInterpreter, model: PureModel) -> None:
        """property($obj, 'items', 0) should return indexed element."""
        cls = Class(name="Bag2")
        cls.properties.append(Property(name="items", generic_type=model.string_type(), multiplicity=ZERO_MANY))
        pkg = model.get_or_create_package("test")
        pkg.add_child(cls)
        model.add_class(cls)

        instance = interp.create_instance("test::Bag2", {"items": ["x", "y", "z"]})
        ctx = VariableContext(bindings={"bag": instance})

        expr = make_func_expr(
            "property",
            [make_var("bag", model), make_string("items", model), make_int(2, model)],
            model,
        )
        result = interp.evaluate_expression(expr, ctx)
        assert result == "z"


# ---------------------------------------------------------------------------
# 4. Let bindings in sequence (multi-expression function bodies)
# ---------------------------------------------------------------------------


class TestLetBindingsInSequence:
    """Test let bindings that introduce variables for subsequent expressions."""

    def test_let_chain(self, interp: PureInterpreter, model: PureModel) -> None:
        """let x = 10; let y = 20; x + y should equal 30."""
        let_x = make_func_expr("letFunction", [make_string("x", model), make_int(10, model)], model)
        let_y = make_func_expr("letFunction", [make_string("y", model), make_int(20, model)], model)

        var_x = make_var("x", model)
        var_y = make_var("y", model)
        add_expr = make_func_expr("plus", [var_x, var_y], model)

        result = interp._executor.evaluate_sequence([let_x, let_y, add_expr], VariableContext())
        assert result == 30

    def test_let_overwrites_previous(self, interp: PureInterpreter, model: PureModel) -> None:
        """A later let can shadow an earlier one."""
        let_x_1 = make_func_expr("letFunction", [make_string("x", model), make_int(1, model)], model)
        let_x_2 = make_func_expr("letFunction", [make_string("x", model), make_int(99, model)], model)
        var_x = make_var("x", model)

        result = interp._executor.evaluate_sequence([let_x_1, let_x_2, var_x], VariableContext())
        assert result == 99

    def test_let_depends_on_previous(self, interp: PureInterpreter, model: PureModel) -> None:
        """let a = 5; let b = a + 3; b should equal 8."""
        let_a = make_func_expr("letFunction", [make_string("a", model), make_int(5, model)], model)

        # b = a + 3
        add_expr = make_func_expr("plus", [make_var("a", model), make_int(3, model)], model)
        let_b = make_func_expr("letFunction", [make_string("b", model), add_expr], model)

        var_b = make_var("b", model)

        result = interp._executor.evaluate_sequence([let_a, let_b, var_b], VariableContext())
        assert result == 8


# ---------------------------------------------------------------------------
# 5. If expression with both branches
# ---------------------------------------------------------------------------


class TestIfExpression:
    """Test if(condition, thenLambda, elseLambda) execution."""

    def test_if_true_branch(self, interp: PureInterpreter, model: PureModel) -> None:
        then_branch = _make_lambda_iv([make_string("yes", model)])
        else_branch = _make_lambda_iv([make_string("no", model)])
        expr = make_func_expr("if", [make_bool(True, model), then_branch, else_branch], model)
        assert interp.evaluate_expression(expr) == "yes"

    def test_if_false_branch(self, interp: PureInterpreter, model: PureModel) -> None:
        then_branch = _make_lambda_iv([make_string("yes", model)])
        else_branch = _make_lambda_iv([make_string("no", model)])
        expr = make_func_expr("if", [make_bool(False, model), then_branch, else_branch], model)
        assert interp.evaluate_expression(expr) == "no"

    def test_if_with_computed_condition(self, interp: PureInterpreter, model: PureModel) -> None:
        """Condition is itself an expression: greaterThan($x, 10)."""
        ctx = VariableContext(bindings={"x": 15})
        cond = make_func_expr("greaterThan", [make_var("x", model), make_int(10, model)], model)
        then_branch = _make_lambda_iv([make_string("big", model)])
        else_branch = _make_lambda_iv([make_string("small", model)])
        expr = make_func_expr("if", [cond, then_branch, else_branch], model)
        assert interp.evaluate_expression(expr, ctx) == "big"

    def test_if_branches_are_lazy(self, interp: PureInterpreter, model: PureModel) -> None:
        """Only the chosen branch should be evaluated."""
        # We test laziness by making the false branch reference an undefined variable.
        # If it were evaluated, it would raise KeyError.
        then_branch = _make_lambda_iv([make_string("ok", model)])
        # else_branch references $undefined, which would fail if evaluated
        else_body = make_func_expr("plus", [make_var("undefined_var", model), make_int(1, model)], model)
        else_branch = _make_lambda_iv([else_body])
        expr = make_func_expr("if", [make_bool(True, model), then_branch, else_branch], model)
        # Should not raise because the else branch is not evaluated
        assert interp.evaluate_expression(expr) == "ok"


# ---------------------------------------------------------------------------
# 6. Multi-expression function bodies
# ---------------------------------------------------------------------------


class TestMultiExpressionBodies:
    """Test functions with multiple expressions, returning the last."""

    def test_sequence_returns_last(self, interp: PureInterpreter, model: PureModel) -> None:
        """A sequence of expressions returns the value of the last one."""
        exprs: list[ValueSpecification] = [
            make_string("ignored", model),
            make_int(42, model),
            make_string("final", model),
        ]
        result = interp._executor.evaluate_sequence(exprs, VariableContext())
        assert result == "final"

    def test_multi_expr_function(self, interp: PureInterpreter, model: PureModel) -> None:
        """Define a function with let bindings and return computed value."""
        # function my::compute(n: Integer[1]): Integer[1] {
        #   let doubled = $n * 2;
        #   let result = $doubled + 1;
        #   $result
        # }
        param = VariableExpression(generic_type=model.integer_type(), multiplicity=PURE_ONE, name="n")
        func_type = FunctionType(parameters=[param], return_type=model.integer_type())

        doubled_expr = make_func_expr("times", [make_var("n", model), make_int(2, model)], model)
        let_doubled = make_func_expr("letFunction", [make_string("doubled", model), doubled_expr], model)
        result_expr = make_func_expr("plus", [make_var("doubled", model), make_int(1, model)], model)
        let_result = make_func_expr("letFunction", [make_string("result", model), result_expr], model)
        return_expr = make_var("result", model)

        pkg = model.get_or_create_package("my")
        func = ConcreteFunctionDefinition(
            name="compute",
            function_type=func_type,
            expression_sequence=[let_doubled, let_result, return_expr],
        )
        func.package = pkg
        model.add_function(func)

        result = interp.execute("my::compute", [5])
        assert result == 11  # 5 * 2 + 1


# ---------------------------------------------------------------------------
# 7. Collection operations returning new collections
# ---------------------------------------------------------------------------


class TestCollectionOperations:
    """Test map, filter, fold work correctly with lambda execution."""

    def test_map_with_lambda(self, interp: PureInterpreter, model: PureModel) -> None:
        """map([1,2,3], {x | x + 10}) should return [11, 12, 13]."""
        collection = make_collection([1, 2, 3], model)

        param_x = VariableExpression(generic_type=model.integer_type(), multiplicity=PURE_ONE, name="x")
        body = make_func_expr(
            "plus",
            [
                InstanceValue(
                    generic_type=model.integer_type(),
                    multiplicity=ZERO_MANY,
                    values=[make_var("x", model), make_int(10, model)],
                )
            ],
            model,
        )
        lf = LambdaFunction(function_type=FunctionType(parameters=[param_x]), expression_sequence=[body])
        lambda_iv = InstanceValue(generic_type=GenericType(), multiplicity=PURE_ONE, values=[lf])

        expr = make_func_expr("map", [collection, lambda_iv], model)
        result = interp.evaluate_expression(expr)
        assert result == [11, 12, 13]

    def test_filter_with_lambda(self, interp: PureInterpreter, model: PureModel) -> None:
        """filter([1,2,3,4,5], {x | x > 3}) should return [4, 5]."""
        collection = make_collection([1, 2, 3, 4, 5], model)

        param_x = VariableExpression(generic_type=model.integer_type(), multiplicity=PURE_ONE, name="x")
        body = make_func_expr("greaterThan", [make_var("x", model), make_int(3, model)], model)
        lf = LambdaFunction(function_type=FunctionType(parameters=[param_x]), expression_sequence=[body])
        lambda_iv = InstanceValue(generic_type=GenericType(), multiplicity=PURE_ONE, values=[lf])

        expr = make_func_expr("filter", [collection, lambda_iv], model)
        result = interp.evaluate_expression(expr)
        assert result == [4, 5]

    def test_fold_with_lambda(self, interp: PureInterpreter, model: PureModel) -> None:
        """fold([1,2,3,4], 0, {acc, x | acc + x}) should return 10."""
        collection = make_collection([1, 2, 3, 4], model)
        initial = make_int(0, model)

        param_acc = VariableExpression(generic_type=model.integer_type(), multiplicity=PURE_ONE, name="acc")
        param_x = VariableExpression(generic_type=model.integer_type(), multiplicity=PURE_ONE, name="x")
        body = make_func_expr(
            "plus",
            [
                InstanceValue(
                    generic_type=model.integer_type(),
                    multiplicity=ZERO_MANY,
                    values=[make_var("acc", model), make_var("x", model)],
                )
            ],
            model,
        )
        lf = LambdaFunction(
            function_type=FunctionType(parameters=[param_acc, param_x]),
            expression_sequence=[body],
        )
        lambda_iv = InstanceValue(generic_type=GenericType(), multiplicity=PURE_ONE, values=[lf])

        expr = make_func_expr("fold", [collection, initial, lambda_iv], model)
        result = interp.evaluate_expression(expr)
        assert result == 10

    def test_map_returns_new_collection(self, interp: PureInterpreter, model: PureModel) -> None:
        """Verify map returns a new list, not modifying the original."""
        original = [1, 2, 3]
        collection = make_collection(list(original), model)

        param_x = VariableExpression(generic_type=model.integer_type(), multiplicity=PURE_ONE, name="x")
        body = make_func_expr("times", [make_var("x", model), make_int(2, model)], model)
        lf = LambdaFunction(function_type=FunctionType(parameters=[param_x]), expression_sequence=[body])
        lambda_iv = InstanceValue(generic_type=GenericType(), multiplicity=PURE_ONE, values=[lf])

        expr = make_func_expr("map", [collection, lambda_iv], model)
        result = interp.evaluate_expression(expr)
        assert result == [2, 4, 6]
        # Original should be unchanged
        assert collection.values == [1, 2, 3]


# ---------------------------------------------------------------------------
# 8. Integration: complex multi-feature scenarios
# ---------------------------------------------------------------------------


class TestIntegrationScenarios:
    """Integration tests combining multiple language features."""

    def test_let_if_match_combined(self, interp: PureInterpreter, model: PureModel) -> None:
        """Combine let, if, and match in a sequence."""
        # let x = 42;
        # if(greaterThan($x, 10), | 'big', | 'small')
        let_x = make_func_expr("letFunction", [make_string("x", model), make_int(42, model)], model)

        cond = make_func_expr("greaterThan", [make_var("x", model), make_int(10, model)], model)
        then_branch = _make_lambda_iv([make_string("big", model)])
        else_branch = _make_lambda_iv([make_string("small", model)])
        if_expr = make_func_expr("if", [cond, then_branch, else_branch], model)

        result = interp._executor.evaluate_sequence([let_x, if_expr], VariableContext())
        assert result == "big"

    def test_new_then_property_access(self, interp: PureInterpreter, model: PureModel) -> None:
        """Create an object with new, bind it with let, then access its property."""
        cls = Class(name="Widget")
        cls.properties.append(Property(name="label", generic_type=model.string_type(), multiplicity=PURE_ONE))
        pkg = model.get_or_create_package("test")
        pkg.add_child(cls)
        model.add_class(cls)

        # new('test::Widget', {label: 'Gizmo'})
        class_name = make_string("test::Widget", model)
        props = InstanceValue(
            generic_type=GenericType(),
            multiplicity=ZERO_MANY,
            values=[{"label": "Gizmo"}],
        )
        new_expr = make_func_expr("new", [class_name, props], model)

        # let w = new(...)
        let_w = make_func_expr("letFunction", [make_string("w", model), new_expr], model)

        # $w.label
        label_expr = make_func_expr("label", [make_var("w", model)], model)

        result = interp._executor.evaluate_sequence([let_w, label_expr], VariableContext())
        assert result == "Gizmo"

    def test_filter_then_map(self, interp: PureInterpreter, model: PureModel) -> None:
        """Chain filter and map: filter([1..5], >2) then map(x*10)."""
        collection = make_collection([1, 2, 3, 4, 5], model)

        # filter lambda: {x | x > 2}
        param_x_f = VariableExpression(generic_type=model.integer_type(), multiplicity=PURE_ONE, name="x")
        filter_body = make_func_expr("greaterThan", [make_var("x", model), make_int(2, model)], model)
        filter_lf = LambdaFunction(
            function_type=FunctionType(parameters=[param_x_f]),
            expression_sequence=[filter_body],
        )
        filter_lambda_iv = InstanceValue(generic_type=GenericType(), multiplicity=PURE_ONE, values=[filter_lf])
        filter_expr = make_func_expr("filter", [collection, filter_lambda_iv], model)

        # map lambda: {x | x * 10}
        param_x_m = VariableExpression(generic_type=model.integer_type(), multiplicity=PURE_ONE, name="x")
        map_body = make_func_expr("times", [make_var("x", model), make_int(10, model)], model)
        map_lf = LambdaFunction(
            function_type=FunctionType(parameters=[param_x_m]),
            expression_sequence=[map_body],
        )
        map_lambda_iv = InstanceValue(generic_type=GenericType(), multiplicity=PURE_ONE, values=[map_lf])

        # map(filter(...), mapLambda)
        map_expr = make_func_expr("map", [filter_expr, map_lambda_iv], model)
        result = interp.evaluate_expression(map_expr)
        assert result == [30, 40, 50]
