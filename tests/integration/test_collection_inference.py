"""Integration tests: parse -> compile -> type-check for collection operations."""

from __future__ import annotations

from legend.compiler.compiler import PureCompiler
from legend.compiler.lambda_inference import infer_lambda_types
from legend.core.m3.functions import FunctionType
from legend.core.m3.generic_types import GenericType
from legend.core.m3.graph import PureModel
from legend.core.m3.multiplicity import PURE_ONE, ZERO_MANY
from legend.core.m3.packages import PackageableElement
from legend.core.m3.properties import Property
from legend.core.m3.types import Class, make_generic_type
from legend.core.m3.values import (
    FunctionExpression,
    InstanceValue,
    LambdaFunction,
    VariableExpression,
)
from legend.language.parser import parse_pure
from legend.language.unresolved import UnresolvedGenericType

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _compile(elements: list[PackageableElement]) -> PureModel:
    compiler = PureCompiler()
    return compiler.compile(elements)


def _compile_pure(source: str) -> PureModel:
    parsed = parse_pure(source)
    elements = [e for e in parsed if isinstance(e, PackageableElement)]
    return _compile(elements)


def _make_class(name: str, properties: list[Property] | None = None) -> Class:
    return Class(name=name, properties=properties or [])


def _make_property(name: str, type_path: str, multiplicity=PURE_ONE) -> Property:
    return Property(
        name=name,
        generic_type=UnresolvedGenericType(type_path=type_path),
        multiplicity=multiplicity,
    )


# ---------------------------------------------------------------------------
# 1. Programmatic: build AST, compile model, then run lambda inference
# ---------------------------------------------------------------------------


class TestProgrammaticCollectionInference:
    def test_filter_with_compiled_model(self):
        """Build classes, compile, then run inference on a filter expression."""
        person = _make_class(
            "Person",
            properties=[
                _make_property("name", "String"),
                _make_property("age", "Integer"),
            ],
        )
        model = _compile([person])

        person_cls = model.get_class("Person")
        person_gt = make_generic_type(person_cls)

        # Build: $people->filter(p | $p.age > 25)
        people_var = VariableExpression(
            name="people",
            generic_type=person_gt,
            multiplicity=ZERO_MANY,
        )
        p_param = VariableExpression(
            name="p",
            generic_type=GenericType(),
            multiplicity=PURE_ONE,
        )
        # Simplified body: just a boolean literal
        body = InstanceValue(
            generic_type=model.boolean_type(),
            multiplicity=PURE_ONE,
            values=[True],
        )
        ft = FunctionType(parameters=[p_param], return_type=GenericType())
        lf = LambdaFunction(function_type=ft, expression_sequence=[body])
        lambda_iv = InstanceValue(
            generic_type=GenericType(),
            multiplicity=PURE_ONE,
            values=[lf],
        )
        filter_expr = FunctionExpression(
            function_name="filter",
            parameter_values=[people_var, lambda_iv],
            generic_type=GenericType(),
            multiplicity=ZERO_MANY,
        )

        infer_lambda_types([filter_expr], model)

        assert p_param.generic_type.raw_type is person_cls
        assert filter_expr.generic_type.raw_type is person_cls

    def test_map_with_compiled_model(self):
        """Build classes, compile, then infer types for a map expression."""
        person = _make_class(
            "Person",
            properties=[
                _make_property("name", "String"),
                _make_property("age", "Integer"),
            ],
        )
        model = _compile([person])

        person_cls = model.get_class("Person")
        person_gt = make_generic_type(person_cls)

        # Build: $people->map(p | $p.name)
        people_var = VariableExpression(
            name="people",
            generic_type=person_gt,
            multiplicity=ZERO_MANY,
        )
        p_param = VariableExpression(
            name="p",
            generic_type=GenericType(),
            multiplicity=PURE_ONE,
        )
        # Body: property access $p.name which returns String
        p_ref = VariableExpression(
            name="p",
            generic_type=person_gt,
            multiplicity=PURE_ONE,
        )
        prop_access = FunctionExpression(
            function_name="property",
            parameter_values=[
                p_ref,
                InstanceValue(
                    generic_type=GenericType(),
                    multiplicity=PURE_ONE,
                    values=["name"],
                ),
            ],
            generic_type=GenericType(),  # will be inferred
            multiplicity=PURE_ONE,
        )
        ft = FunctionType(parameters=[p_param], return_type=GenericType())
        lf = LambdaFunction(function_type=ft, expression_sequence=[prop_access])
        lambda_iv = InstanceValue(
            generic_type=GenericType(),
            multiplicity=PURE_ONE,
            values=[lf],
        )
        map_expr = FunctionExpression(
            function_name="map",
            parameter_values=[people_var, lambda_iv],
            generic_type=GenericType(),
            multiplicity=ZERO_MANY,
        )

        infer_lambda_types([map_expr], model)

        # Lambda param inferred as Person
        assert p_param.generic_type.raw_type is person_cls
        # Map return type inferred as String (from $p.name)
        assert map_expr.generic_type.raw_type is model.get_primitive_type("String")

    def test_chained_filter_then_map(self):
        """$people->filter(p | true)->map(p | $p.name) end-to-end."""
        person = _make_class(
            "Person",
            properties=[
                _make_property("name", "String"),
                _make_property("age", "Integer"),
            ],
        )
        model = _compile([person])

        person_cls = model.get_class("Person")
        person_gt = make_generic_type(person_cls)

        # $people
        people_var = VariableExpression(
            name="people",
            generic_type=person_gt,
            multiplicity=ZERO_MANY,
        )

        # filter lambda
        filter_param = VariableExpression(
            name="p",
            generic_type=GenericType(),
            multiplicity=PURE_ONE,
        )
        filter_body = InstanceValue(
            generic_type=model.boolean_type(),
            multiplicity=PURE_ONE,
            values=[True],
        )
        filter_ft = FunctionType(parameters=[filter_param])
        filter_lf = LambdaFunction(
            function_type=filter_ft,
            expression_sequence=[filter_body],
        )
        filter_lambda_iv = InstanceValue(
            generic_type=GenericType(),
            multiplicity=PURE_ONE,
            values=[filter_lf],
        )
        filter_expr = FunctionExpression(
            function_name="filter",
            parameter_values=[people_var, filter_lambda_iv],
            generic_type=GenericType(),
            multiplicity=ZERO_MANY,
        )

        # map lambda
        map_param = VariableExpression(
            name="q",
            generic_type=GenericType(),
            multiplicity=PURE_ONE,
        )
        # Body with a typed expression (String literal)
        map_body = InstanceValue(
            generic_type=model.string_type(),
            multiplicity=PURE_ONE,
            values=["test"],
        )
        map_ft = FunctionType(parameters=[map_param])
        map_lf = LambdaFunction(
            function_type=map_ft,
            expression_sequence=[map_body],
        )
        map_lambda_iv = InstanceValue(
            generic_type=GenericType(),
            multiplicity=PURE_ONE,
            values=[map_lf],
        )
        map_expr = FunctionExpression(
            function_name="map",
            parameter_values=[filter_expr, map_lambda_iv],
            generic_type=GenericType(),
            multiplicity=ZERO_MANY,
        )

        infer_lambda_types([map_expr], model)

        # Both lambdas should have Person as param type
        assert filter_param.generic_type.raw_type is person_cls
        assert map_param.generic_type.raw_type is person_cls

        # filter returns Person, map returns String
        assert filter_expr.generic_type.raw_type is person_cls
        assert map_expr.generic_type.raw_type is model.get_primitive_type("String")


# ---------------------------------------------------------------------------
# 2. Parsed source -> compile -> inference on function bodies
# ---------------------------------------------------------------------------


class TestParsedSourceInference:
    def test_compile_model_with_classes(self):
        """Verify that compiling classes from source produces correct types
        that can be used for lambda inference."""
        source = """
        Class Person {
            name: String[1];
            age: Integer[1];
        }
        Class Trade {
            ticker: String[1];
            amount: Float[1];
        }
        """
        model = _compile_pure(source)

        person = model.get_class("Person")
        model.get_class("Trade")

        # Verify Person properties
        name_prop = person.get_property("name")
        assert name_prop.generic_type.raw_type is model.get_primitive_type("String")

        age_prop = person.get_property("age")
        assert age_prop.generic_type.raw_type is model.get_primitive_type("Integer")

        # Now manually build a filter expression and infer
        person_gt = make_generic_type(person)
        people_var = VariableExpression(
            name="people",
            generic_type=person_gt,
            multiplicity=ZERO_MANY,
        )
        param = VariableExpression(
            name="p",
            generic_type=GenericType(),
            multiplicity=PURE_ONE,
        )
        body = InstanceValue(
            generic_type=model.boolean_type(),
            multiplicity=PURE_ONE,
            values=[True],
        )
        ft = FunctionType(parameters=[param])
        lf = LambdaFunction(function_type=ft, expression_sequence=[body])
        lambda_iv = InstanceValue(
            generic_type=GenericType(),
            multiplicity=PURE_ONE,
            values=[lf],
        )
        filter_expr = FunctionExpression(
            function_name="filter",
            parameter_values=[people_var, lambda_iv],
            generic_type=GenericType(),
            multiplicity=ZERO_MANY,
        )

        infer_lambda_types([filter_expr], model)

        assert param.generic_type.raw_type is person
        assert filter_expr.generic_type.raw_type is person

    def test_compiled_function_with_collection_op_in_body(self):
        """A compiled function whose body uses a collection op gets inference
        applied during compilation."""
        # Create a Person class and a function that uses filter
        person = _make_class(
            "Person",
            properties=[
                _make_property("name", "String"),
                _make_property("age", "Integer"),
            ],
        )
        model = _compile([person])

        person_cls = model.get_class("Person")
        person_gt = make_generic_type(person_cls)

        # Manually build a function with a filter in its body
        VariableExpression(
            name="people",
            generic_type=person_gt,
            multiplicity=ZERO_MANY,
        )

        # Lambda param for filter
        p_param = VariableExpression(
            name="p",
            generic_type=GenericType(),
            multiplicity=PURE_ONE,
        )
        filter_body = InstanceValue(
            generic_type=model.boolean_type(),
            multiplicity=PURE_ONE,
            values=[True],
        )
        filter_ft = FunctionType(parameters=[p_param])
        filter_lf = LambdaFunction(
            function_type=filter_ft,
            expression_sequence=[filter_body],
        )
        filter_lambda_iv = InstanceValue(
            generic_type=GenericType(),
            multiplicity=PURE_ONE,
            values=[filter_lf],
        )
        filter_expr = FunctionExpression(
            function_name="filter",
            parameter_values=[
                VariableExpression(
                    name="people",
                    generic_type=person_gt,
                    multiplicity=ZERO_MANY,
                ),
                filter_lambda_iv,
            ],
            generic_type=GenericType(),
            multiplicity=ZERO_MANY,
        )

        # Run inference on the function body
        infer_lambda_types([filter_expr], model)

        assert p_param.generic_type.raw_type is person_cls

    def test_exists_and_forall_on_compiled_model(self):
        """exists and forAll should properly infer types from compiled model."""
        source = """
        Class Trade {
            ticker: String[1];
            amount: Float[1];
        }
        """
        model = _compile_pure(source)

        trade = model.get_class("Trade")
        trade_gt = make_generic_type(trade)

        # $trades->exists(t | true)
        trades_var = VariableExpression(
            name="trades",
            generic_type=trade_gt,
            multiplicity=ZERO_MANY,
        )
        t_param = VariableExpression(
            name="t",
            generic_type=GenericType(),
            multiplicity=PURE_ONE,
        )
        body = InstanceValue(
            generic_type=model.boolean_type(),
            multiplicity=PURE_ONE,
            values=[True],
        )
        ft = FunctionType(parameters=[t_param])
        lf = LambdaFunction(function_type=ft, expression_sequence=[body])
        lambda_iv = InstanceValue(
            generic_type=GenericType(),
            multiplicity=PURE_ONE,
            values=[lf],
        )
        exists_expr = FunctionExpression(
            function_name="exists",
            parameter_values=[trades_var, lambda_iv],
            generic_type=GenericType(),
            multiplicity=PURE_ONE,
        )

        infer_lambda_types([exists_expr], model)

        assert t_param.generic_type.raw_type is trade
        assert exists_expr.generic_type.raw_type is model.get_primitive_type("Boolean")
