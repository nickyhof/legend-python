"""Tests for Pure expression tree -> SQL generation."""

from legend.core.m3.generic_types import GenericType
from legend.core.m3.graph import PureModel
from legend.core.m3.multiplicity import PURE_ONE, ZERO_MANY
from legend.core.m3.properties import Property
from legend.core.m3.types import Class
from legend.core.m3.values import (
    FunctionExpression,
    InstanceValue,
    LambdaFunction,
    VariableExpression,
)
from legend.store.relational.sql_generator import PureToSqlGenerator


def _setup_model_with_person() -> tuple[PureModel, Class]:
    """Create a PureModel with a Person class."""
    model = PureModel()
    cls = Class(name="Person")
    cls.properties = [
        Property(
            name="name",
            generic_type=model.string_type(),
            multiplicity=PURE_ONE,
        ),
        Property(
            name="age",
            generic_type=model.integer_type(),
            multiplicity=PURE_ONE,
        ),
    ]
    model.add_class(cls)
    return model, cls


def _make_get_all(cls: Class) -> FunctionExpression:
    """Create a getAll(Person) expression."""
    class_ref = InstanceValue(
        generic_type=GenericType(raw_type=cls),
        multiplicity=PURE_ONE,
        values=[cls],
    )
    return FunctionExpression(
        function_name="getAll",
        generic_type=GenericType(raw_type=cls),
        multiplicity=ZERO_MANY,
        parameter_values=[class_ref],
    )


def _make_property_access(prop_name: str) -> FunctionExpression:
    """Create a property access expression: $x.propName."""
    var = VariableExpression(
        name="x",
        generic_type=GenericType(),
        multiplicity=PURE_ONE,
    )
    prop_ref = InstanceValue(
        generic_type=GenericType(),
        multiplicity=PURE_ONE,
        values=[prop_name],
    )
    return FunctionExpression(
        function_name="property",
        generic_type=GenericType(),
        multiplicity=PURE_ONE,
        parameter_values=[var, prop_ref],
    )


def _make_filter(source: FunctionExpression, body_expr: FunctionExpression) -> FunctionExpression:
    """Create a filter(source, {x | body}) expression."""
    lam = LambdaFunction(expression_sequence=[body_expr])
    lambda_value = InstanceValue(
        generic_type=GenericType(),
        multiplicity=PURE_ONE,
        values=[lam],
    )
    return FunctionExpression(
        function_name="filter",
        generic_type=source.generic_type,
        multiplicity=source.multiplicity,
        parameter_values=[source, lambda_value],
    )


class TestPureToSqlGenerator:
    def test_simple_get_all(self) -> None:
        model, cls = _setup_model_with_person()
        gen = PureToSqlGenerator(model)
        expr = _make_get_all(cls)
        sql = gen.generate(expr)
        assert sql == 'SELECT * FROM "Person"'

    def test_filter_with_equal(self) -> None:
        model, cls = _setup_model_with_person()
        gen = PureToSqlGenerator(model)

        get_all = _make_get_all(cls)
        prop_access = _make_property_access("name")
        literal = InstanceValue(generic_type=GenericType(), multiplicity=PURE_ONE, values=["Alice"])
        condition = FunctionExpression(
            function_name="equal",
            generic_type=GenericType(),
            multiplicity=PURE_ONE,
            parameter_values=[prop_access, literal],
        )
        filtered = _make_filter(get_all, condition)
        sql = gen.generate(filtered)
        assert sql == """SELECT * FROM "Person" WHERE "name" = 'Alice'"""

    def test_filter_with_starts_with(self) -> None:
        model, cls = _setup_model_with_person()
        gen = PureToSqlGenerator(model)

        get_all = _make_get_all(cls)
        prop_access = _make_property_access("name")
        literal = InstanceValue(generic_type=GenericType(), multiplicity=PURE_ONE, values=["Al"])
        condition = FunctionExpression(
            function_name="startsWith",
            generic_type=GenericType(),
            multiplicity=PURE_ONE,
            parameter_values=[prop_access, literal],
        )
        filtered = _make_filter(get_all, condition)
        sql = gen.generate(filtered)
        assert sql == """SELECT * FROM "Person" WHERE "name" LIKE 'Al%'"""

    def test_filter_with_boolean_and(self) -> None:
        model, cls = _setup_model_with_person()
        gen = PureToSqlGenerator(model)

        get_all = _make_get_all(cls)

        name_prop = _make_property_access("name")
        name_lit = InstanceValue(generic_type=GenericType(), multiplicity=PURE_ONE, values=["Alice"])
        name_eq = FunctionExpression(
            function_name="equal",
            generic_type=GenericType(),
            multiplicity=PURE_ONE,
            parameter_values=[name_prop, name_lit],
        )

        age_prop = _make_property_access("age")
        age_lit = InstanceValue(generic_type=GenericType(), multiplicity=PURE_ONE, values=[30])
        age_gt = FunctionExpression(
            function_name="greaterThan",
            generic_type=GenericType(),
            multiplicity=PURE_ONE,
            parameter_values=[age_prop, age_lit],
        )

        and_expr = FunctionExpression(
            function_name="and",
            generic_type=GenericType(),
            multiplicity=PURE_ONE,
            parameter_values=[name_eq, age_gt],
        )
        filtered = _make_filter(get_all, and_expr)
        sql = gen.generate(filtered)
        assert sql == ('SELECT * FROM "Person" WHERE ("name" = \'Alice\' AND "age" > 30)')

    def test_property_access_generates_column_reference(self) -> None:
        model, _cls = _setup_model_with_person()
        gen = PureToSqlGenerator(model)
        prop = _make_property_access("age")
        fragment = gen._generate_expression(prop)
        assert fragment == '"age"'
