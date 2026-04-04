from __future__ import annotations

from legend.core.m3.associations import Association
from legend.core.m3.functions import ConcreteFunctionDefinition
from legend.core.m3.multiplicity import PURE_ONE, ZERO_MANY, ZERO_ONE, Multiplicity
from legend.core.m3.profiles import Profile
from legend.core.m3.types import Class, Enumeration
from legend.core.m3.values import (
    FunctionExpression,
    InstanceValue,
    LambdaFunction,
    VariableExpression,
)
from legend.language.lexer import TokenType, tokenize
from legend.language.parser import ImportStatement, parse_pure
from legend.language.unresolved import UnresolvedGenericType

# ── Lexer smoke tests ──────────────────────────────────────────────────────


class TestLexer:
    def test_basic_tokens(self) -> None:
        tokens = tokenize("Class my::Person { }")
        types = [t.type for t in tokens]
        assert types == [
            TokenType.CLASS,
            TokenType.IDENTIFIER,
            TokenType.COLONCOLON,
            TokenType.IDENTIFIER,
            TokenType.LBRACE,
            TokenType.RBRACE,
            TokenType.EOF,
        ]

    def test_string_literal(self) -> None:
        tokens = tokenize("'hello world'")
        assert tokens[0].type == TokenType.STRING
        assert tokens[0].value == "hello world"

    def test_number_literals(self) -> None:
        tokens = tokenize("42 3.14")
        assert tokens[0].type == TokenType.INTEGER
        assert tokens[0].value == "42"
        assert tokens[1].type == TokenType.FLOAT
        assert tokens[1].value == "3.14"

    def test_comments(self) -> None:
        tokens = tokenize("a // comment\nb /* block */ c")
        names = [t.value for t in tokens if t.type == TokenType.IDENTIFIER]
        assert names == ["a", "b", "c"]


# ── Class parsing ──────────────────────────────────────────────────────────


class TestClassParsing:
    def test_simple_class(self) -> None:
        src = """\
Class my::Person {
    firstName: String[1];
    age: Integer[0..1];
}
"""
        elements = parse_pure(src)
        assert len(elements) == 1
        cls = elements[0]
        assert isinstance(cls, Class)
        assert cls.name == "Person"
        assert len(cls.properties) == 2

        first_name = cls.properties[0]
        assert first_name.name == "firstName"
        assert isinstance(first_name.generic_type, UnresolvedGenericType)
        assert first_name.generic_type.type_path == "String"
        assert first_name.multiplicity == PURE_ONE

        age = cls.properties[1]
        assert age.name == "age"
        assert age.generic_type.type_path == "Integer"
        assert age.multiplicity == ZERO_ONE

    def test_class_with_extends(self) -> None:
        src = """\
Class my::Employee extends my::Person {
    employeeId: String[1];
}
"""
        elements = parse_pure(src)
        cls = elements[0]
        assert isinstance(cls, Class)
        assert cls.name == "Employee"
        assert len(cls.generalizations) == 1
        gen = cls.generalizations[0]
        assert isinstance(gen.general, UnresolvedGenericType)
        assert gen.general.type_path == "my::Person"
        assert gen.specific is cls

    def test_class_with_constraint(self) -> None:
        src = """\
Class my::Person {
    ~nameNotEmpty: $this.firstName != '';
    firstName: String[1];
}
"""
        elements = parse_pure(src)
        cls = elements[0]
        assert isinstance(cls, Class)
        assert len(cls.constraints) == 1
        assert cls.constraints[0].name == "nameNotEmpty"

    def test_class_source_information(self) -> None:
        src = "Class Foo { x: String[1]; }"
        elements = parse_pure(src, source_id="test.pure")
        cls = elements[0]
        assert isinstance(cls, Class)
        assert cls.source_information is not None
        assert cls.source_information.source_id == "test.pure"
        assert cls.source_information.start_line == 1


# ── Enumeration parsing ───────────────────────────────────────────────────


class TestEnumParsing:
    def test_simple_enum(self) -> None:
        src = "Enum my::Color { Red, Green, Blue }"
        elements = parse_pure(src)
        assert len(elements) == 1
        enum = elements[0]
        assert isinstance(enum, Enumeration)
        assert enum.name == "Color"
        assert [v.name for v in enum.values] == ["Red", "Green", "Blue"]
        for v in enum.values:
            assert v.owner is enum


# ── Function parsing ──────────────────────────────────────────────────────


class TestFunctionParsing:
    def test_simple_function(self) -> None:
        src = """\
function my::greet(name: String[1]): String[1] {
    'Hello, ' + $name
}
"""
        elements = parse_pure(src)
        assert len(elements) == 1
        func = elements[0]
        assert isinstance(func, ConcreteFunctionDefinition)
        assert func.name == "greet"

        ft = func.function_type
        assert len(ft.parameters) == 1
        assert ft.parameters[0].name == "name"
        assert isinstance(ft.return_type, UnresolvedGenericType)
        assert ft.return_type.type_path == "String"
        assert ft.return_multiplicity == PURE_ONE

        assert len(func.expression_sequence) == 1
        body = func.expression_sequence[0]
        assert isinstance(body, FunctionExpression)
        assert body.function_name == "plus"


# ── Expression parsing ────────────────────────────────────────────────────


class TestExpressionParsing:
    def _expr(self, src: str) -> object:
        """Parse a function wrapping the expression and return the body."""
        wrapped = f"function test(): String[1] {{ {src} }}"
        elements = parse_pure(wrapped)
        func = elements[0]
        assert isinstance(func, ConcreteFunctionDefinition)
        return func.expression_sequence[0]

    def test_integer_literal(self) -> None:
        e = self._expr("42")
        assert isinstance(e, InstanceValue)
        assert e.values == [42]

    def test_float_literal(self) -> None:
        e = self._expr("3.14")
        assert isinstance(e, InstanceValue)
        assert e.values == [3.14]

    def test_string_literal(self) -> None:
        e = self._expr("'hello'")
        assert isinstance(e, InstanceValue)
        assert e.values == ["hello"]

    def test_boolean_literals(self) -> None:
        e_true = self._expr("true")
        assert isinstance(e_true, InstanceValue)
        assert e_true.values == [True]

        e_false = self._expr("false")
        assert isinstance(e_false, InstanceValue)
        assert e_false.values == [False]

    def test_variable_reference(self) -> None:
        e = self._expr("$x")
        assert isinstance(e, VariableExpression)
        assert e.name == "x"

    def test_property_access(self) -> None:
        e = self._expr("$x.name")
        assert isinstance(e, FunctionExpression)
        assert e.function_name == "property"
        assert len(e.parameter_values) == 2
        var = e.parameter_values[0]
        assert isinstance(var, VariableExpression)
        assert var.name == "x"
        prop_arg = e.parameter_values[1]
        assert isinstance(prop_arg, InstanceValue)
        assert prop_arg.values == ["name"]

    def test_function_call(self) -> None:
        e = self._expr("greet('Alice')")
        assert isinstance(e, FunctionExpression)
        assert e.function_name == "greet"
        assert len(e.parameter_values) == 1
        arg = e.parameter_values[0]
        assert isinstance(arg, InstanceValue)
        assert arg.values == ["Alice"]

    def test_arrow_syntax(self) -> None:
        e = self._expr("$x->filter({v | $v.age > 21})")
        assert isinstance(e, FunctionExpression)
        assert e.function_name == "filter"
        assert len(e.parameter_values) == 2
        assert isinstance(e.parameter_values[0], VariableExpression)
        # Second arg is the lambda wrapped in an InstanceValue
        lam_iv = e.parameter_values[1]
        assert isinstance(lam_iv, InstanceValue)
        lam = lam_iv.values[0]
        assert isinstance(lam, LambdaFunction)
        assert lam.function_type is not None
        assert len(lam.function_type.parameters) == 1
        assert lam.function_type.parameters[0].name == "v"

    def test_lambda_typed_params(self) -> None:
        e = self._expr("{x: Integer[1] | $x + 1}")
        assert isinstance(e, InstanceValue)
        lam = e.values[0]
        assert isinstance(lam, LambdaFunction)
        assert lam.function_type is not None
        assert len(lam.function_type.parameters) == 1
        p = lam.function_type.parameters[0]
        assert p.name == "x"
        assert isinstance(p.generic_type, UnresolvedGenericType)
        assert p.generic_type.type_path == "Integer"

    def test_arithmetic(self) -> None:
        e = self._expr("1 + 2 * 3")
        # Should be plus(1, times(2, 3)) due to precedence
        assert isinstance(e, FunctionExpression)
        assert e.function_name == "plus"
        right = e.parameter_values[1]
        assert isinstance(right, FunctionExpression)
        assert right.function_name == "times"

    def test_comparison(self) -> None:
        e = self._expr("$a > $b")
        assert isinstance(e, FunctionExpression)
        assert e.function_name == "greaterThan"

    def test_equality(self) -> None:
        e = self._expr("$a == $b")
        assert isinstance(e, FunctionExpression)
        assert e.function_name == "equal"

    def test_not_equal(self) -> None:
        e = self._expr("$a != $b")
        assert isinstance(e, FunctionExpression)
        assert e.function_name == "notEqual"

    def test_logical_and_or(self) -> None:
        e = self._expr("true && false || true")
        # || has lower precedence so: or(and(true, false), true)
        assert isinstance(e, FunctionExpression)
        assert e.function_name == "or"
        left = e.parameter_values[0]
        assert isinstance(left, FunctionExpression)
        assert left.function_name == "and"

    def test_not_operator(self) -> None:
        e = self._expr("!true")
        assert isinstance(e, FunctionExpression)
        assert e.function_name == "not"

    def test_collection_literal(self) -> None:
        e = self._expr("[]")
        assert isinstance(e, InstanceValue)
        assert e.values == []

    def test_string_concatenation(self) -> None:
        e = self._expr("'Hello, ' + 'World'")
        assert isinstance(e, FunctionExpression)
        assert e.function_name == "plus"


# ── Multiplicity parsing ──────────────────────────────────────────────────


class TestMultiplicityParsing:
    def _prop_mult(self, mult_str: str) -> Multiplicity:
        src = f"Class T {{ x: String{mult_str}; }}"
        cls = parse_pure(src)[0]
        assert isinstance(cls, Class)
        return cls.properties[0].multiplicity

    def test_one(self) -> None:
        assert self._prop_mult("[1]") == PURE_ONE

    def test_zero_one(self) -> None:
        assert self._prop_mult("[0..1]") == ZERO_ONE

    def test_zero_many(self) -> None:
        assert self._prop_mult("[*]") == ZERO_MANY

    def test_one_many(self) -> None:
        assert self._prop_mult("[1..*]") == Multiplicity(1, None)

    def test_custom(self) -> None:
        assert self._prop_mult("[2..5]") == Multiplicity(2, 5)


# ── Association parsing ───────────────────────────────────────────────────


class TestAssociationParsing:
    def test_simple_association(self) -> None:
        src = """\
Association my::PersonAddress {
    person: my::Person[1];
    address: my::Address[*];
}
"""
        elements = parse_pure(src)
        assert len(elements) == 1
        assoc = elements[0]
        assert isinstance(assoc, Association)
        assert assoc.name == "PersonAddress"
        assert len(assoc.properties) == 2

        assert assoc.properties[0].name == "person"
        assert assoc.properties[0].generic_type.type_path == "my::Person"
        assert assoc.properties[0].multiplicity == PURE_ONE

        assert assoc.properties[1].name == "address"
        assert assoc.properties[1].generic_type.type_path == "my::Address"
        assert assoc.properties[1].multiplicity == ZERO_MANY


# ── Profile parsing ───────────────────────────────────────────────────────


class TestProfileParsing:
    def test_simple_profile(self) -> None:
        src = """\
Profile my::temporal {
    stereotypes: [bitemporal];
    tags: [doc];
}
"""
        elements = parse_pure(src)
        assert len(elements) == 1
        profile = elements[0]
        assert isinstance(profile, Profile)
        assert profile.name == "temporal"
        assert [s.value for s in profile.stereotypes] == ["bitemporal"]
        assert [t.value for t in profile.tags] == ["doc"]


# ── Import parsing ────────────────────────────────────────────────────────


class TestImportParsing:
    def test_import(self) -> None:
        src = "import my::domain::*;"
        elements = parse_pure(src)
        assert len(elements) == 1
        imp = elements[0]
        assert isinstance(imp, ImportStatement)
        assert imp.path == "my::domain::*"


# ── Complete model parsing ────────────────────────────────────────────────


class TestCompleteModel:
    def test_multi_element_model(self) -> None:
        src = """\
import my::domain::*;

Enum my::Color { Red, Green, Blue }

Class my::Person {
    firstName: String[1];
    lastName: String[1];
    age: Integer[0..1];
    favoriteColor: my::Color[0..1];
}

Class my::Employee extends my::Person {
    employeeId: String[1];
}

Association my::PersonAddress {
    person: my::Person[1];
    address: my::Address[*];
}

Profile my::temporal {
    stereotypes: [bitemporal];
    tags: [doc];
}

function my::fullName(p: my::Person[1]): String[1] {
    $p.firstName + ' ' + $p.lastName
}
"""
        elements = parse_pure(src)
        assert len(elements) == 7

        assert isinstance(elements[0], ImportStatement)
        assert isinstance(elements[1], Enumeration)
        assert isinstance(elements[2], Class)
        assert isinstance(elements[3], Class)
        assert isinstance(elements[4], Association)
        assert isinstance(elements[5], Profile)
        assert isinstance(elements[6], ConcreteFunctionDefinition)

        # Verify the inheritance link
        employee = elements[3]
        assert isinstance(employee, Class)
        assert employee.name == "Employee"
        assert len(employee.generalizations) == 1
        assert employee.generalizations[0].general.type_path == "my::Person"  # type: ignore[union-attr]

        # Verify function body has expression
        func = elements[6]
        assert isinstance(func, ConcreteFunctionDefinition)
        assert len(func.expression_sequence) == 1
