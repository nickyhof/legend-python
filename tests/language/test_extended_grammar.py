"""Tests for extended Pure grammar features:

1. Constraints on classes (keyword syntax)
2. Derived properties
3. Let expressions
4. Multi-expression function bodies
5. If expressions
"""

from __future__ import annotations

from legend.core.m3.functions import ConcreteFunctionDefinition
from legend.core.m3.multiplicity import PURE_ONE
from legend.core.m3.types import Class
from legend.core.m3.values import (
    FunctionExpression,
    InstanceValue,
    LambdaFunction,
    VariableExpression,
)
from legend.language.parser import parse_pure

# ---------------------------------------------------------------------------
# 1. Constraints on classes
# ---------------------------------------------------------------------------


class TestConstraints:
    def test_constraint_keyword_syntax(self) -> None:
        src = """\
Class my::Person
{
    name: String[1];
    age: Integer[1];

    constraint validAge: $this.age >= 0 && $this.age <= 150;
}
"""
        elements = parse_pure(src)
        assert len(elements) == 1
        cls = elements[0]
        assert isinstance(cls, Class)
        assert len(cls.properties) == 2
        assert len(cls.constraints) == 1

        c = cls.constraints[0]
        assert c.name == "validAge"
        assert c.function_definition is not None
        body = c.function_definition.expression_sequence
        assert len(body) == 1
        # The body should be an 'and' expression
        expr = body[0]
        assert isinstance(expr, FunctionExpression)
        assert expr.function_name == "and"

    def test_constraint_tilde_syntax(self) -> None:
        """Ensure the legacy ~ constraint syntax still works."""
        src = """\
Class my::Foo
{
    ~positive: $this.x > 0;
    x: Integer[1];
}
"""
        elements = parse_pure(src)
        cls = elements[0]
        assert isinstance(cls, Class)
        assert len(cls.constraints) == 1
        assert cls.constraints[0].name == "positive"

    def test_multiple_constraints(self) -> None:
        src = """\
Class my::Person
{
    name: String[1];
    age: Integer[1];

    constraint validAge: $this.age >= 0;
    constraint nameNotEmpty: $this.name != '';
}
"""
        elements = parse_pure(src)
        cls = elements[0]
        assert isinstance(cls, Class)
        assert len(cls.constraints) == 2
        assert cls.constraints[0].name == "validAge"
        assert cls.constraints[1].name == "nameNotEmpty"

    def test_constraint_no_message(self) -> None:
        src = """\
Class my::X
{
    v: Integer[1];
    constraint pos: $this.v > 0;
}
"""
        cls = parse_pure(src)[0]
        assert isinstance(cls, Class)
        c = cls.constraints[0]
        assert c.message_function is None


# ---------------------------------------------------------------------------
# 2. Derived properties
# ---------------------------------------------------------------------------


class TestDerivedProperties:
    def test_derived_property_basic(self) -> None:
        src = """\
Class my::Person
{
    firstName: String[1];
    lastName: String[1];
    fullName() {$this.firstName + ' ' + $this.lastName}: String[1];
}
"""
        elements = parse_pure(src)
        cls = elements[0]
        assert isinstance(cls, Class)
        assert len(cls.properties) == 2  # firstName, lastName
        assert len(cls.qualified_properties) == 1

        qp = cls.qualified_properties[0]
        assert qp.name == "fullName"
        assert qp.generic_type.type_path == "String"  # type: ignore[union-attr]
        assert qp.multiplicity == PURE_ONE
        assert qp.owner is cls

        # Body should contain the plus expression
        assert len(qp.expression_sequence) == 1
        body = qp.expression_sequence[0]
        assert isinstance(body, FunctionExpression)
        assert body.function_name == "plus"

    def test_derived_property_with_regular_properties(self) -> None:
        src = """\
Class my::Rectangle
{
    width: Float[1];
    height: Float[1];
    area() {$this.width * $this.height}: Float[1];
}
"""
        cls = parse_pure(src)[0]
        assert isinstance(cls, Class)
        assert len(cls.properties) == 2
        assert len(cls.qualified_properties) == 1
        qp = cls.qualified_properties[0]
        assert qp.name == "area"

        body = qp.expression_sequence[0]
        assert isinstance(body, FunctionExpression)
        assert body.function_name == "times"


# ---------------------------------------------------------------------------
# 3. Let expressions
# ---------------------------------------------------------------------------


class TestLetExpressions:
    def _expr(self, src: str) -> FunctionExpression:
        wrapped = f"function test(): Integer[1] {{ {src} }}"
        func = parse_pure(wrapped)[0]
        assert isinstance(func, ConcreteFunctionDefinition)
        expr = func.expression_sequence[0]
        assert isinstance(expr, FunctionExpression)
        return expr

    def test_let_integer(self) -> None:
        e = self._expr("let x = 5")
        assert e.function_name == "letFunction"
        assert len(e.parameter_values) == 2
        # First arg is the name
        name_val = e.parameter_values[0]
        assert isinstance(name_val, InstanceValue)
        assert name_val.values == ["x"]
        # Second arg is the value
        val = e.parameter_values[1]
        assert isinstance(val, InstanceValue)
        assert val.values == [5]

    def test_let_string(self) -> None:
        e = self._expr("let name = 'hello'")
        assert e.function_name == "letFunction"
        name_val = e.parameter_values[0]
        assert isinstance(name_val, InstanceValue)
        assert name_val.values == ["name"]
        val = e.parameter_values[1]
        assert isinstance(val, InstanceValue)
        assert val.values == ["hello"]

    def test_let_expression_value(self) -> None:
        e = self._expr("let y = 2 + 3")
        assert e.function_name == "letFunction"
        val = e.parameter_values[1]
        assert isinstance(val, FunctionExpression)
        assert val.function_name == "plus"


# ---------------------------------------------------------------------------
# 4. Multi-expression function bodies
# ---------------------------------------------------------------------------


class TestMultiExpressionBodies:
    def test_multiple_lets_and_return(self) -> None:
        src = """\
function my::compute(x: Integer[1]): Integer[1]
{
    let doubled = $x * 2;
    let result = $doubled + 1;
    $result;
}
"""
        func = parse_pure(src)[0]
        assert isinstance(func, ConcreteFunctionDefinition)
        assert len(func.expression_sequence) == 3

        # First: let doubled = $x * 2
        e0 = func.expression_sequence[0]
        assert isinstance(e0, FunctionExpression)
        assert e0.function_name == "letFunction"
        name0 = e0.parameter_values[0]
        assert isinstance(name0, InstanceValue)
        assert name0.values == ["doubled"]

        # Second: let result = $doubled + 1
        e1 = func.expression_sequence[1]
        assert isinstance(e1, FunctionExpression)
        assert e1.function_name == "letFunction"
        name1 = e1.parameter_values[0]
        assert isinstance(name1, InstanceValue)
        assert name1.values == ["result"]

        # Third: $result
        e2 = func.expression_sequence[2]
        assert isinstance(e2, VariableExpression)
        assert e2.name == "result"

    def test_function_body_without_lets(self) -> None:
        src = """\
function my::add(a: Integer[1], b: Integer[1]): Integer[1]
{
    $a + $b;
}
"""
        func = parse_pure(src)[0]
        assert isinstance(func, ConcreteFunctionDefinition)
        assert len(func.expression_sequence) == 1
        body = func.expression_sequence[0]
        assert isinstance(body, FunctionExpression)
        assert body.function_name == "plus"


# ---------------------------------------------------------------------------
# 5. If expressions
# ---------------------------------------------------------------------------


class TestIfExpressions:
    def _expr(self, src: str) -> FunctionExpression:
        wrapped = f"function test(): String[1] {{ {src} }}"
        func = parse_pure(wrapped)[0]
        assert isinstance(func, ConcreteFunctionDefinition)
        expr = func.expression_sequence[0]
        assert isinstance(expr, FunctionExpression)
        return expr

    def test_if_with_pipe_lambdas(self) -> None:
        e = self._expr("if($x > 0, |'positive', |'non-positive')")
        assert e.function_name == "if"
        assert len(e.parameter_values) == 3

        # Condition
        cond = e.parameter_values[0]
        assert isinstance(cond, FunctionExpression)
        assert cond.function_name == "greaterThan"

        # Then branch: |'positive' -> InstanceValue wrapping a LambdaFunction
        then_iv = e.parameter_values[1]
        assert isinstance(then_iv, InstanceValue)
        then_lam = then_iv.values[0]
        assert isinstance(then_lam, LambdaFunction)
        assert len(then_lam.expression_sequence) == 1
        then_body = then_lam.expression_sequence[0]
        assert isinstance(then_body, InstanceValue)
        assert then_body.values == ["positive"]

        # Else branch
        else_iv = e.parameter_values[2]
        assert isinstance(else_iv, InstanceValue)
        else_lam = else_iv.values[0]
        assert isinstance(else_lam, LambdaFunction)
        else_body = else_lam.expression_sequence[0]
        assert isinstance(else_body, InstanceValue)
        assert else_body.values == ["non-positive"]

    def test_if_with_block_lambdas(self) -> None:
        e = self._expr("if($x == 0, {|'zero'}, {|'nonzero'})")
        assert e.function_name == "if"
        assert len(e.parameter_values) == 3

    def test_if_nested_in_let(self) -> None:
        src = """\
function my::classify(x: Integer[1]): String[1]
{
    let label = if($x > 0, |'positive', |'non-positive');
    $label;
}
"""
        func = parse_pure(src)[0]
        assert isinstance(func, ConcreteFunctionDefinition)
        assert len(func.expression_sequence) == 2

        # First expression is a let
        e0 = func.expression_sequence[0]
        assert isinstance(e0, FunctionExpression)
        assert e0.function_name == "letFunction"

        # The value of the let is an if expression
        if_expr = e0.parameter_values[1]
        assert isinstance(if_expr, FunctionExpression)
        assert if_expr.function_name == "if"


# ---------------------------------------------------------------------------
# Combined: all features together
# ---------------------------------------------------------------------------


class TestCombined:
    def test_full_class_with_constraints_and_derived(self) -> None:
        src = """\
Class my::Person
{
    firstName: String[1];
    lastName: String[1];
    age: Integer[1];

    fullName() {$this.firstName + ' ' + $this.lastName}: String[1];

    constraint validAge: $this.age >= 0 && $this.age <= 150;
}
"""
        elements = parse_pure(src)
        cls = elements[0]
        assert isinstance(cls, Class)
        assert len(cls.properties) == 3
        assert len(cls.qualified_properties) == 1
        assert len(cls.constraints) == 1
        assert cls.qualified_properties[0].name == "fullName"
        assert cls.constraints[0].name == "validAge"

    def test_function_with_let_and_if(self) -> None:
        src = """\
function my::describe(x: Integer[1]): String[1]
{
    let doubled = $x * 2;
    let label = if($doubled > 10, |'big', |'small');
    $label;
}
"""
        func = parse_pure(src)[0]
        assert isinstance(func, ConcreteFunctionDefinition)
        assert len(func.expression_sequence) == 3
