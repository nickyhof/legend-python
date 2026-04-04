"""Comprehensive tests for Pure source code generation."""

from __future__ import annotations

import pytest

from legend.codegen.expression_generator import generate_expression, generate_lambda
from legend.codegen.pure_generator import (
    PureCodeGenerator,
    format_multiplicity,
    format_type,
)
from legend.compiler import PureCompiler
from legend.core.m3.functions import FunctionType
from legend.core.m3.generic_types import GenericType, TypeParameter
from legend.core.m3.graph import PureModel
from legend.core.m3.multiplicity import (
    ONE_MANY,
    PURE_ONE,
    ZERO_MANY,
    ZERO_ONE,
    Multiplicity,
)
from legend.core.m3.packages import PackageableElement
from legend.core.m3.values import (
    FunctionExpression,
    InstanceValue,
    LambdaFunction,
    VariableExpression,
)
from legend.language.parser import parse_pure
from legend.language.unresolved import UnresolvedGenericType


def _compile_source(source: str) -> PureModel:
    """Parse and compile Pure source, returning the model."""
    elements = parse_pure(source)
    packageable = [e for e in elements if isinstance(e, PackageableElement)]
    compiler = PureCompiler()
    compiler.compile(packageable)
    return compiler.model


def _parse_and_generate(source: str) -> str:
    """Parse source, compile, and generate back."""
    model = _compile_source(source)
    gen = PureCodeGenerator()
    return gen.generate_model(model)


# ---------------------------------------------------------------------------
# Multiplicity formatting
# ---------------------------------------------------------------------------


class TestMultiplicityFormatting:
    def test_pure_one(self):
        assert format_multiplicity(PURE_ONE) == "[1]"

    def test_zero_one(self):
        assert format_multiplicity(ZERO_ONE) == "[0..1]"

    def test_zero_many(self):
        assert format_multiplicity(ZERO_MANY) == "[*]"

    def test_one_many(self):
        assert format_multiplicity(ONE_MANY) == "[1..*]"

    def test_custom(self):
        assert format_multiplicity(Multiplicity(2, 5)) == "[2..5]"

    def test_custom_zero_upper(self):
        assert format_multiplicity(Multiplicity(0, 0)) == "[0..0]"


# ---------------------------------------------------------------------------
# Type formatting
# ---------------------------------------------------------------------------


class TestTypeFormatting:
    def test_primitive_type(self):
        model = PureModel()
        gt = model.string_type()
        assert format_type(gt) == "String"

    def test_integer_type(self):
        model = PureModel()
        gt = model.integer_type()
        assert format_type(gt) == "Integer"

    def test_unresolved_type(self):
        gt = UnresolvedGenericType(type_path="my::pkg::Person")
        assert format_type(gt) == "my::pkg::Person"

    def test_generic_type_with_args(self):
        gt = UnresolvedGenericType(
            type_path="List",
            type_arguments=[UnresolvedGenericType(type_path="String")],
        )
        assert format_type(gt) == "List<String>"

    def test_type_parameter(self):
        tp = TypeParameter(name="T")
        gt = GenericType(type_parameter=tp)
        assert format_type(gt) == "T"


# ---------------------------------------------------------------------------
# Enumeration generation
# ---------------------------------------------------------------------------


class TestEnumerationGeneration:
    SOURCE = """
    Enum my::Color
    {
        RED,
        GREEN,
        BLUE
    }
    """

    def test_enum_generation(self):
        output = _parse_and_generate(self.SOURCE)
        assert "Enum my::Color" in output
        assert "RED," in output
        assert "GREEN," in output
        assert "BLUE" in output

    def test_enum_roundtrip(self):
        """Parse -> compile -> generate -> parse again -> verify."""
        model1 = _compile_source(self.SOURCE)
        generated = PureCodeGenerator().generate_model(model1)
        model2 = _compile_source(generated)

        enum1 = model1.get_enumeration("my::Color")
        enum2 = model2.get_enumeration("my::Color")
        assert enum1.name == enum2.name
        assert [v.name for v in enum1.values] == [v.name for v in enum2.values]


# ---------------------------------------------------------------------------
# Class generation
# ---------------------------------------------------------------------------


class TestClassGeneration:
    SIMPLE_CLASS = """
    Class my::Person
    {
        firstName: String[1];
        lastName: String[1];
        age: Integer[1];
    }
    """

    def test_simple_class(self):
        output = _parse_and_generate(self.SIMPLE_CLASS)
        assert "Class my::Person" in output
        assert "firstName: String[1];" in output
        assert "lastName: String[1];" in output
        assert "age: Integer[1];" in output

    def test_class_roundtrip(self):
        model1 = _compile_source(self.SIMPLE_CLASS)
        generated = PureCodeGenerator().generate_model(model1)
        model2 = _compile_source(generated)

        cls1 = model1.get_class("my::Person")
        cls2 = model2.get_class("my::Person")
        assert cls1.name == cls2.name
        assert [p.name for p in cls1.properties] == [p.name for p in cls2.properties]

    def test_class_with_optional_property(self):
        source = """
        Class my::Foo
        {
            bar: String[0..1];
        }
        """
        output = _parse_and_generate(source)
        assert "bar: String[0..1];" in output

    def test_class_with_many_property(self):
        source = """
        Class my::Foo
        {
            items: String[*];
        }
        """
        output = _parse_and_generate(source)
        assert "items: String[*];" in output

    def test_class_with_generalization(self):
        source = """
        Class my::Base
        {
            id: Integer[1];
        }
        Class my::Child extends my::Base
        {
            name: String[1];
        }
        """
        output = _parse_and_generate(source)
        assert "extends my::Base" in output


# ---------------------------------------------------------------------------
# Class with derived property
# ---------------------------------------------------------------------------


class TestDerivedPropertyGeneration:
    SOURCE = """
    Class my::Person
    {
        firstName: String[1];
        lastName: String[1];
        fullName() {$this.firstName + ' ' + $this.lastName}: String[1];
    }
    """

    def test_derived_property_generated(self):
        output = _parse_and_generate(self.SOURCE)
        assert "fullName()" in output
        # The expression should contain $this.firstName and $this.lastName
        assert "$this.firstName" in output
        assert "$this.lastName" in output

    def test_derived_property_roundtrip(self):
        model1 = _compile_source(self.SOURCE)
        generated = PureCodeGenerator().generate_model(model1)
        model2 = _compile_source(generated)

        cls1 = model1.get_class("my::Person")
        cls2 = model2.get_class("my::Person")
        assert len(cls1.qualified_properties) == len(cls2.qualified_properties)
        assert cls1.qualified_properties[0].name == cls2.qualified_properties[0].name


# ---------------------------------------------------------------------------
# Class with constraint
# ---------------------------------------------------------------------------


class TestConstraintGeneration:
    SOURCE = """
    Class my::Person
    {
        age: Integer[1];
        constraint validAge: $this.age >= 0;
    }
    """

    def test_constraint_generated(self):
        output = _parse_and_generate(self.SOURCE)
        assert "constraint validAge:" in output
        assert "$this.age" in output

    def test_constraint_roundtrip(self):
        model1 = _compile_source(self.SOURCE)
        generated = PureCodeGenerator().generate_model(model1)
        model2 = _compile_source(generated)

        cls1 = model1.get_class("my::Person")
        cls2 = model2.get_class("my::Person")
        assert len(cls1.constraints) == len(cls2.constraints)
        assert cls1.constraints[0].name == cls2.constraints[0].name


# ---------------------------------------------------------------------------
# Stereotype annotations
# ---------------------------------------------------------------------------


class TestStereotypeGeneration:
    SOURCE = """
    Profile temporal
    {
        stereotypes: [businessTemporal, processingTemporal, biTemporal];
    }

    <<temporal.businessTemporal>>
    Class my::Trade
    {
        id: Integer[1];
    }
    """

    def test_stereotype_generated(self):
        output = _parse_and_generate(self.SOURCE)
        assert "<<temporal.businessTemporal>>" in output

    def test_stereotype_roundtrip(self):
        model1 = _compile_source(self.SOURCE)
        generated = PureCodeGenerator().generate_model(model1)
        model2 = _compile_source(generated)

        cls1 = model1.get_class("my::Trade")
        cls2 = model2.get_class("my::Trade")
        assert len(cls1.stereotypes) == len(cls2.stereotypes)
        assert cls1.stereotypes[0].profile == cls2.stereotypes[0].profile
        assert cls1.stereotypes[0].value == cls2.stereotypes[0].value


# ---------------------------------------------------------------------------
# Milestoned class
# ---------------------------------------------------------------------------


class TestMilestonedClassGeneration:
    SOURCE = """
    Profile temporal
    {
        stereotypes: [businessTemporal];
    }

    <<temporal.businessTemporal>>
    Class my::Trade
    {
        id: Integer[1];
        ticker: String[1];
    }
    """

    def test_milestoned_class_no_generated_props(self):
        """Milestoning-generated properties should NOT appear in the output."""
        output = _parse_and_generate(self.SOURCE)
        assert "id: Integer[1];" in output
        assert "ticker: String[1];" in output
        # businessDate_from / _thru should NOT appear (they are auto-generated)
        assert "businessDate_from" not in output
        assert "businessDate_thru" not in output


# ---------------------------------------------------------------------------
# Association generation
# ---------------------------------------------------------------------------


class TestAssociationGeneration:
    SOURCE = """
    Class my::Person
    {
        name: String[1];
    }

    Class my::Firm
    {
        name: String[1];
    }

    Association my::PersonFirm
    {
        employer: my::Firm[1];
        employees: my::Person[*];
    }
    """

    def test_association_generated(self):
        output = _parse_and_generate(self.SOURCE)
        assert "Association my::PersonFirm" in output
        assert "employer: my::Firm[1];" in output or "employer: Firm[1];" in output
        assert "employees:" in output

    def test_association_roundtrip(self):
        model1 = _compile_source(self.SOURCE)
        generated = PureCodeGenerator().generate_model(model1)
        model2 = _compile_source(generated)

        assoc1 = model1.get_association("my::PersonFirm")
        assoc2 = model2.get_association("my::PersonFirm")
        assert assoc1.name == assoc2.name
        assert len(assoc1.properties) == len(assoc2.properties)


# ---------------------------------------------------------------------------
# Function generation
# ---------------------------------------------------------------------------


class TestFunctionGeneration:
    SOURCE = """
    function my::greet(name: String[1]): String[1]
    {
        'Hello, ' + $name
    }
    """

    def test_function_generated(self):
        output = _parse_and_generate(self.SOURCE)
        assert "function my::greet(" in output
        assert "name: String[1]" in output
        assert ": String[1]" in output

    def test_function_roundtrip(self):
        model1 = _compile_source(self.SOURCE)
        generated = PureCodeGenerator().generate_model(model1)
        model2 = _compile_source(generated)

        funcs1 = model1.get_functions("my::greet")
        funcs2 = model2.get_functions("my::greet")
        assert len(funcs1) == len(funcs2)
        assert funcs1[0].name == funcs2[0].name

    def test_multiarg_function(self):
        source = """
        function my::add(a: Integer[1], b: Integer[1]): Integer[1]
        {
            $a + $b
        }
        """
        output = _parse_and_generate(source)
        assert "a: Integer[1]" in output
        assert "b: Integer[1]" in output

    def test_multiarg_function_roundtrip(self):
        source = """
        function my::add(a: Integer[1], b: Integer[1]): Integer[1]
        {
            $a + $b
        }
        """
        model1 = _compile_source(source)
        generated = PureCodeGenerator().generate_model(model1)
        model2 = _compile_source(generated)

        funcs1 = model1.get_functions("my::add")
        funcs2 = model2.get_functions("my::add")
        assert len(funcs1[0].function_type.parameters) == len(funcs2[0].function_type.parameters)


# ---------------------------------------------------------------------------
# Profile generation
# ---------------------------------------------------------------------------


class TestProfileGeneration:
    SOURCE = """
    Profile my::metadata
    {
        stereotypes: [deprecated, experimental];
        tags: [doc, author];
    }
    """

    def test_profile_generated(self):
        output = _parse_and_generate(self.SOURCE)
        assert "Profile my::metadata" in output
        assert "stereotypes:" in output
        assert "deprecated" in output
        assert "experimental" in output
        assert "tags:" in output
        assert "doc" in output
        assert "author" in output

    def test_profile_roundtrip(self):
        model1 = _compile_source(self.SOURCE)
        generated = PureCodeGenerator().generate_model(model1)
        model2 = _compile_source(generated)

        prof1 = model1.get_profile("my::metadata")
        prof2 = model2.get_profile("my::metadata")
        assert [s.value for s in prof1.stereotypes] == [s.value for s in prof2.stereotypes]
        assert [t.value for t in prof1.tags] == [t.value for t in prof2.tags]


# ---------------------------------------------------------------------------
# Mapping generation
# ---------------------------------------------------------------------------


class TestMappingGeneration:
    SOURCE = """
    Class my::Trade
    {
        id: Integer[1];
        ticker: String[1];
    }

    Mapping my::TradeMapping
    (
        my::Trade: Relational
        {
            ~mainTable trade_table
            id: trade_table.trade_id,
            ticker: trade_table.ticker_symbol
        }
    )
    """

    def test_mapping_generated(self):
        output = _parse_and_generate(self.SOURCE)
        assert "Mapping my::TradeMapping" in output
        assert "Relational" in output
        assert "~mainTable" in output or "mainTable" in output

    def test_mapping_roundtrip(self):
        model1 = _compile_source(self.SOURCE)
        generated = PureCodeGenerator().generate_model(model1)
        model2 = _compile_source(generated)

        m1 = model1.get_mapping("my::TradeMapping")
        m2 = model2.get_mapping("my::TradeMapping")
        assert m1.name == m2.name
        assert len(m1.class_mappings) == len(m2.class_mappings)


# ---------------------------------------------------------------------------
# Service generation
# ---------------------------------------------------------------------------


class TestServiceGeneration:
    SOURCE = """
    Class my::Trade
    {
        ticker: String[1];
    }

    function my::getTradesByTicker(ticker: String[1]): my::Trade[*]
    {
        my::Trade
    }

    Mapping my::TradeMapping
    (
        my::Trade: Relational
        {
            ~mainTable trade_table
            ticker: trade_table.ticker
        }
    )

    Service my::TradeService
    {
        pattern: '/api/trades/{ticker}';
        documentation: 'Get trades';
        execution: Single
        {
            function: my::getTradesByTicker;
            mapping: my::TradeMapping;
        }
        parameters:
        {
            ticker: String[1];
        }
    }
    """

    def test_service_generated(self):
        output = _parse_and_generate(self.SOURCE)
        assert "Service my::TradeService" in output
        assert "pattern:" in output
        assert "/api/trades/{ticker}" in output
        assert "documentation:" in output
        assert "Single" in output

    def test_service_roundtrip(self):
        model1 = _compile_source(self.SOURCE)
        generated = PureCodeGenerator().generate_model(model1)
        model2 = _compile_source(generated)

        svc1 = model1.get_service("my::TradeService")
        svc2 = model2.get_service("my::TradeService")
        assert svc1.name == svc2.name
        assert svc1.pattern == svc2.pattern
        assert svc1.documentation == svc2.documentation
        assert len(svc1.parameters) == len(svc2.parameters)


# ---------------------------------------------------------------------------
# Expression generation
# ---------------------------------------------------------------------------


class TestExpressionGeneration:
    def test_string_literal(self):
        iv = InstanceValue(
            generic_type=UnresolvedGenericType(type_path="String"),
            multiplicity=PURE_ONE,
            values=["hello"],
        )
        assert generate_expression(iv) == "'hello'"

    def test_integer_literal(self):
        iv = InstanceValue(
            generic_type=UnresolvedGenericType(type_path="Integer"),
            multiplicity=PURE_ONE,
            values=[42],
        )
        assert generate_expression(iv) == "42"

    def test_float_literal(self):
        iv = InstanceValue(
            generic_type=UnresolvedGenericType(type_path="Float"),
            multiplicity=PURE_ONE,
            values=[3.14],
        )
        assert generate_expression(iv) == "3.14"

    def test_boolean_true(self):
        iv = InstanceValue(
            generic_type=UnresolvedGenericType(type_path="Boolean"),
            multiplicity=PURE_ONE,
            values=[True],
        )
        assert generate_expression(iv) == "true"

    def test_boolean_false(self):
        iv = InstanceValue(
            generic_type=UnresolvedGenericType(type_path="Boolean"),
            multiplicity=PURE_ONE,
            values=[False],
        )
        assert generate_expression(iv) == "false"

    def test_variable_expression(self):
        ve = VariableExpression(
            name="x",
            generic_type=GenericType(),
            multiplicity=PURE_ONE,
        )
        assert generate_expression(ve) == "$x"

    def test_addition(self):
        left = InstanceValue(
            generic_type=UnresolvedGenericType(type_path="Integer"),
            multiplicity=PURE_ONE,
            values=[1],
        )
        right = InstanceValue(
            generic_type=UnresolvedGenericType(type_path="Integer"),
            multiplicity=PURE_ONE,
            values=[2],
        )
        fe = FunctionExpression(
            function_name="plus",
            parameter_values=[left, right],
            generic_type=GenericType(),
            multiplicity=PURE_ONE,
        )
        assert generate_expression(fe) == "1 + 2"

    def test_comparison(self):
        left = VariableExpression(
            name="age",
            generic_type=GenericType(),
            multiplicity=PURE_ONE,
        )
        right = InstanceValue(
            generic_type=UnresolvedGenericType(type_path="Integer"),
            multiplicity=PURE_ONE,
            values=[0],
        )
        fe = FunctionExpression(
            function_name="greaterThanEqual",
            parameter_values=[left, right],
            generic_type=GenericType(),
            multiplicity=PURE_ONE,
        )
        assert generate_expression(fe) == "$age >= 0"

    def test_property_access(self):
        this_var = VariableExpression(
            name="this",
            generic_type=GenericType(),
            multiplicity=PURE_ONE,
        )
        prop_name_iv = InstanceValue(
            generic_type=UnresolvedGenericType(type_path="String"),
            multiplicity=PURE_ONE,
            values=["firstName"],
        )
        fe = FunctionExpression(
            function_name="property",
            parameter_values=[this_var, prop_name_iv],
            generic_type=GenericType(),
            multiplicity=PURE_ONE,
        )
        assert generate_expression(fe) == "$this.firstName"

    def test_string_concatenation(self):
        s1 = InstanceValue(
            generic_type=UnresolvedGenericType(type_path="String"),
            multiplicity=PURE_ONE,
            values=["Hello, "],
        )
        s2 = InstanceValue(
            generic_type=UnresolvedGenericType(type_path="String"),
            multiplicity=PURE_ONE,
            values=["World"],
        )
        fe = FunctionExpression(
            function_name="plus",
            parameter_values=[s1, s2],
            generic_type=GenericType(),
            multiplicity=PURE_ONE,
        )
        assert generate_expression(fe) == "'Hello, ' + 'World'"

    def test_lambda_no_params(self):
        body_expr = InstanceValue(
            generic_type=UnresolvedGenericType(type_path="Integer"),
            multiplicity=PURE_ONE,
            values=[42],
        )
        lam = LambdaFunction(
            function_type=FunctionType(parameters=[]),
            expression_sequence=[body_expr],
        )
        assert generate_lambda(lam) == "|42"

    def test_lambda_with_params(self):
        param = VariableExpression(
            name="x",
            generic_type=UnresolvedGenericType(type_path="Integer"),
            multiplicity=PURE_ONE,
        )
        body_expr = VariableExpression(
            name="x",
            generic_type=GenericType(),
            multiplicity=PURE_ONE,
        )
        lam = LambdaFunction(
            function_type=FunctionType(parameters=[param]),
            expression_sequence=[body_expr],
        )
        result = generate_lambda(lam)
        assert "{x: Integer[1] | $x}" == result

    def test_not_operator(self):
        operand = VariableExpression(
            name="flag",
            generic_type=GenericType(),
            multiplicity=PURE_ONE,
        )
        fe = FunctionExpression(
            function_name="not",
            parameter_values=[operand],
            generic_type=UnresolvedGenericType(type_path="Boolean"),
            multiplicity=PURE_ONE,
        )
        assert generate_expression(fe) == "!$flag"

    def test_nested_arithmetic_precedence(self):
        """(a + b) * c should parenthesize the addition."""
        a = VariableExpression(name="a", generic_type=GenericType(), multiplicity=PURE_ONE)
        b = VariableExpression(name="b", generic_type=GenericType(), multiplicity=PURE_ONE)
        c = VariableExpression(name="c", generic_type=GenericType(), multiplicity=PURE_ONE)
        add = FunctionExpression(
            function_name="plus",
            parameter_values=[a, b],
            generic_type=GenericType(),
            multiplicity=PURE_ONE,
        )
        mult = FunctionExpression(
            function_name="times",
            parameter_values=[add, c],
            generic_type=GenericType(),
            multiplicity=PURE_ONE,
        )
        result = generate_expression(mult)
        assert result == "($a + $b) * $c"

    def test_let_expression(self):
        name_iv = InstanceValue(
            generic_type=UnresolvedGenericType(type_path="String"),
            multiplicity=PURE_ONE,
            values=["x"],
        )
        val = InstanceValue(
            generic_type=UnresolvedGenericType(type_path="Integer"),
            multiplicity=PURE_ONE,
            values=[42],
        )
        fe = FunctionExpression(
            function_name="letFunction",
            parameter_values=[name_iv, val],
            generic_type=GenericType(),
            multiplicity=PURE_ONE,
        )
        assert generate_expression(fe) == "let x = 42"

    def test_if_expression(self):
        cond = VariableExpression(name="flag", generic_type=GenericType(), multiplicity=PURE_ONE)
        then_val = InstanceValue(
            generic_type=UnresolvedGenericType(type_path="Integer"),
            multiplicity=PURE_ONE,
            values=[1],
        )
        else_val = InstanceValue(
            generic_type=UnresolvedGenericType(type_path="Integer"),
            multiplicity=PURE_ONE,
            values=[0],
        )
        fe = FunctionExpression(
            function_name="if",
            parameter_values=[cond, then_val, else_val],
            generic_type=GenericType(),
            multiplicity=PURE_ONE,
        )
        assert generate_expression(fe) == "if($flag, 1, 0)"


# ---------------------------------------------------------------------------
# Type parameter generation
# ---------------------------------------------------------------------------


class TestTypeParameterGeneration:
    SOURCE = """
    Class my::Pair<K, V>
    {
        first: K[1];
        second: V[1];
    }
    """

    def test_type_parameters_generated(self):
        output = _parse_and_generate(self.SOURCE)
        assert "Pair<K, V>" in output

    def test_type_parameter_roundtrip(self):
        model1 = _compile_source(self.SOURCE)
        generated = PureCodeGenerator().generate_model(model1)
        model2 = _compile_source(generated)

        cls1 = model1.get_class("my::Pair")
        cls2 = model2.get_class("my::Pair")
        assert len(cls1.type_parameters) == len(cls2.type_parameters)
        assert cls1.type_parameters[0].name == cls2.type_parameters[0].name


# ---------------------------------------------------------------------------
# generate_element dispatch
# ---------------------------------------------------------------------------


class TestGenerateElement:
    def test_dispatch_class(self):
        model = _compile_source("Class my::Foo { x: Integer[1]; }")
        gen = PureCodeGenerator()
        cls = model.get_class("my::Foo")
        text = gen.generate_element(cls)
        assert "Class my::Foo" in text

    def test_dispatch_enum(self):
        model = _compile_source("Enum my::Color { RED, GREEN }")
        gen = PureCodeGenerator()
        enum = model.get_enumeration("my::Color")
        text = gen.generate_element(enum)
        assert "Enum my::Color" in text

    def test_dispatch_function(self):
        source = """
        function my::f(): Integer[1]
        {
            42
        }
        """
        model = _compile_source(source)
        gen = PureCodeGenerator()
        func = model.get_functions("my::f")[0]
        text = gen.generate_element(func)
        assert "function my::f(" in text

    def test_dispatch_unsupported(self):
        gen = PureCodeGenerator()
        with pytest.raises(ValueError, match="Unsupported"):
            gen.generate_element(PackageableElement(name="bogus"))


# ---------------------------------------------------------------------------
# PureModel.to_pure() convenience method
# ---------------------------------------------------------------------------


class TestModelToPure:
    def test_to_pure(self):
        source = """
        Class my::Foo
        {
            x: Integer[1];
        }
        """
        model = _compile_source(source)
        text = model.to_pure()
        assert "Class my::Foo" in text
        assert "x: Integer[1];" in text


# ---------------------------------------------------------------------------
# Complex model with all element types
# ---------------------------------------------------------------------------


class TestComplexModel:
    SOURCE = """
    Profile my::metadata
    {
        stereotypes: [deprecated];
        tags: [doc];
    }

    Enum my::Color
    {
        RED,
        GREEN,
        BLUE
    }

    Class my::Person
    {
        firstName: String[1];
        lastName: String[1];
        age: Integer[1];
        fullName() {$this.firstName + ' ' + $this.lastName}: String[1];
        constraint validAge: $this.age >= 0;
    }

    Class my::Employee extends my::Person
    {
        company: String[1];
    }

    function my::greet(name: String[1]): String[1]
    {
        'Hello, ' + $name
    }
    """

    def test_complex_model_generation(self):
        output = _parse_and_generate(self.SOURCE)
        assert "Profile my::metadata" in output
        assert "Enum my::Color" in output
        assert "Class my::Person" in output
        assert "Class my::Employee" in output
        assert "extends my::Person" in output
        assert "function my::greet(" in output

    def test_complex_model_roundtrip(self):
        model1 = _compile_source(self.SOURCE)
        generated = PureCodeGenerator().generate_model(model1)
        model2 = _compile_source(generated)

        # Verify all elements present in both models
        assert model2.get_enumeration("my::Color")
        assert model2.get_class("my::Person")
        assert model2.get_class("my::Employee")
        assert model2.get_functions("my::greet")
        assert model2.get_profile("my::metadata")

        # Verify properties are equivalent
        p1 = model1.get_class("my::Person")
        p2 = model2.get_class("my::Person")
        assert [pp.name for pp in p1.properties] == [pp.name for pp in p2.properties]
        assert [qp.name for qp in p1.qualified_properties] == [qp.name for qp in p2.qualified_properties]
        assert [c.name for c in p1.constraints] == [c.name for c in p2.constraints]
