"""Tests for derived (qualified) property evaluation in the interpreter."""

from __future__ import annotations

import pytest

from legend.compiler.compiler import PureCompiler
from legend.core.m3.generic_types import GenericType
from legend.core.m3.multiplicity import PURE_ONE
from legend.core.m3.values import (
    SimpleFunctionExpression,
    ValueSpecification,
    VariableExpression,
)
from legend.interpreter.interpreter import PureInterpreter
from legend.interpreter.variable_context import VariableContext
from legend.language.parser import parse_pure

# ---------------------------------------------------------------------------
# End-to-end helper: parse -> compile -> interpret
# ---------------------------------------------------------------------------


def _build_interpreter(pure_source: str) -> PureInterpreter:
    """Parse Pure source, compile it, and return an interpreter."""
    elements = parse_pure(pure_source)
    compiler = PureCompiler()
    model = compiler.compile(elements)
    return PureInterpreter(model)


# ---------------------------------------------------------------------------
# AST-level helpers for lower-level tests
# ---------------------------------------------------------------------------


def make_var(name: str) -> VariableExpression:
    return VariableExpression(generic_type=GenericType(), multiplicity=PURE_ONE, name=name)


def make_func_expr(
    function_name: str,
    params: list[ValueSpecification],
) -> SimpleFunctionExpression:
    return SimpleFunctionExpression(
        generic_type=GenericType(),
        multiplicity=PURE_ONE,
        function_name=function_name,
        parameter_values=params,
    )


# ---------------------------------------------------------------------------
# 1. Simple derived property
# ---------------------------------------------------------------------------


class TestSimpleDerivedProperty:
    def test_derived_property_string_concat(self) -> None:
        """A derived property that concatenates two string properties."""
        src = """\
Class my::Person
{
    firstName: String[1];
    lastName: String[1];
    fullName() {$this.firstName + ' ' + $this.lastName}: String[1];
}
"""
        interp = _build_interpreter(src)
        instance = interp.create_instance(
            "my::Person",
            {
                "firstName": "John",
                "lastName": "Doe",
            },
        )

        # Access the derived property via the interpreter
        ctx = VariableContext(bindings={"p": instance})
        expr = make_func_expr("fullName", [make_var("p")])
        result = interp.evaluate_expression(expr, ctx)
        assert result == "John Doe"

    def test_derived_property_arithmetic(self) -> None:
        """A derived property that multiplies two numeric properties."""
        src = """\
Class my::Rectangle
{
    width: Float[1];
    height: Float[1];
    area() {$this.width * $this.height}: Float[1];
}
"""
        interp = _build_interpreter(src)
        instance = interp.create_instance(
            "my::Rectangle",
            {
                "width": 5.0,
                "height": 3.0,
            },
        )

        ctx = VariableContext(bindings={"r": instance})
        expr = make_func_expr("area", [make_var("r")])
        result = interp.evaluate_expression(expr, ctx)
        assert result == pytest.approx(15.0)


# ---------------------------------------------------------------------------
# 2. Derived property referencing other properties
# ---------------------------------------------------------------------------


class TestDerivedPropertyReferencingOthers:
    def test_derived_references_multiple_properties(self) -> None:
        """A derived property that combines multiple stored properties."""
        src = """\
Class my::Employee
{
    firstName: String[1];
    lastName: String[1];
    department: String[1];
    displayName() {$this.firstName + ' ' + $this.lastName + ' (' + $this.department + ')'}: String[1];
}
"""
        interp = _build_interpreter(src)
        instance = interp.create_instance(
            "my::Employee",
            {
                "firstName": "Jane",
                "lastName": "Smith",
                "department": "Engineering",
            },
        )

        ctx = VariableContext(bindings={"e": instance})
        expr = make_func_expr("displayName", [make_var("e")])
        result = interp.evaluate_expression(expr, ctx)
        assert result == "Jane Smith (Engineering)"


# ---------------------------------------------------------------------------
# 3. Derived property used in filter/select-like operations
# ---------------------------------------------------------------------------


class TestDerivedPropertyInCollectionOps:
    def test_derived_property_in_filter(self) -> None:
        """Filter a list of instances using a derived property value."""
        src = """\
Class my::Box
{
    width: Integer[1];
    height: Integer[1];
    area() {$this.width * $this.height}: Integer[1];
}
"""
        interp = _build_interpreter(src)
        box1 = interp.create_instance("my::Box", {"width": 2, "height": 3})  # area=6
        box2 = interp.create_instance("my::Box", {"width": 5, "height": 4})  # area=20
        box3 = interp.create_instance("my::Box", {"width": 1, "height": 1})  # area=1

        # Manually filter boxes where area > 5 using the interpreter
        results = []
        for box in [box1, box2, box3]:
            ctx = VariableContext(bindings={"b": box})
            area_expr = make_func_expr("area", [make_var("b")])
            area = interp.evaluate_expression(area_expr, ctx)
            if area > 5:
                results.append(box)

        assert len(results) == 2
        assert results[0] is box1  # area=6
        assert results[1] is box2  # area=20

    def test_derived_property_in_map(self) -> None:
        """Map over instances to extract derived property values."""
        src = """\
Class my::Person
{
    firstName: String[1];
    lastName: String[1];
    fullName() {$this.firstName + ' ' + $this.lastName}: String[1];
}
"""
        interp = _build_interpreter(src)
        p1 = interp.create_instance("my::Person", {"firstName": "Alice", "lastName": "A"})
        p2 = interp.create_instance("my::Person", {"firstName": "Bob", "lastName": "B"})

        names = []
        for p in [p1, p2]:
            ctx = VariableContext(bindings={"p": p})
            expr = make_func_expr("fullName", [make_var("p")])
            names.append(interp.evaluate_expression(expr, ctx))

        assert names == ["Alice A", "Bob B"]


# ---------------------------------------------------------------------------
# 4. Derived property transparency (works like a regular property)
# ---------------------------------------------------------------------------


class TestDerivedPropertyTransparency:
    def test_stored_and_derived_coexist(self) -> None:
        """Accessing stored and derived properties on the same instance."""
        src = """\
Class my::Person
{
    firstName: String[1];
    lastName: String[1];
    fullName() {$this.firstName + ' ' + $this.lastName}: String[1];
}
"""
        interp = _build_interpreter(src)
        instance = interp.create_instance(
            "my::Person",
            {
                "firstName": "Alice",
                "lastName": "Wonderland",
            },
        )

        ctx = VariableContext(bindings={"p": instance})

        # Access stored property
        stored_expr = make_func_expr("firstName", [make_var("p")])
        assert interp.evaluate_expression(stored_expr, ctx) == "Alice"

        # Access derived property
        derived_expr = make_func_expr("fullName", [make_var("p")])
        assert interp.evaluate_expression(derived_expr, ctx) == "Alice Wonderland"

    def test_derived_property_not_stored(self) -> None:
        """Derived property should not be stored on the instance."""
        src = """\
Class my::Person
{
    firstName: String[1];
    lastName: String[1];
    fullName() {$this.firstName + ' ' + $this.lastName}: String[1];
}
"""
        interp = _build_interpreter(src)
        instance = interp.create_instance(
            "my::Person",
            {
                "firstName": "X",
                "lastName": "Y",
            },
        )
        # The derived property should NOT be in the stored keys
        assert "fullName" not in instance.get_keys()


# ---------------------------------------------------------------------------
# 5. Combined: constraints and derived properties together
# ---------------------------------------------------------------------------


class TestConstraintsAndDerivedTogether:
    def test_class_with_both_constraint_and_derived(self) -> None:
        """A class with both constraints and derived properties."""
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
        interp = _build_interpreter(src)

        # Valid instance: constraint passes, derived property works
        instance = interp.create_instance(
            "my::Person",
            {
                "firstName": "Bob",
                "lastName": "Jones",
                "age": 30,
            },
        )
        ctx = VariableContext(bindings={"p": instance})
        expr = make_func_expr("fullName", [make_var("p")])
        assert interp.evaluate_expression(expr, ctx) == "Bob Jones"

        # Invalid instance: constraint fails
        from legend.interpreter.errors import ConstraintViolationError

        with pytest.raises(ConstraintViolationError, match="validAge"):
            interp.create_instance(
                "my::Person",
                {
                    "firstName": "Bad",
                    "lastName": "Person",
                    "age": -5,
                },
            )
