"""Tests for runtime constraint evaluation on Pure class instances."""

from __future__ import annotations

import pytest

from legend.compiler.compiler import PureCompiler
from legend.core.m4.core_instance import DynamicCoreInstance
from legend.interpreter.errors import ConstraintViolationError
from legend.interpreter.interpreter import PureInterpreter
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
# 1. Constraint passes
# ---------------------------------------------------------------------------


class TestConstraintPasses:
    def test_valid_instance_passes_constraint(self) -> None:
        src = """\
Class my::Person
{
    name: String[1];
    age: Integer[1];

    constraint validAge: $this.age >= 0;
}
"""
        interp = _build_interpreter(src)
        # Should not raise
        instance = interp.create_instance("my::Person", {"name": "Alice", "age": 25})
        assert isinstance(instance, DynamicCoreInstance)
        assert instance.get_property_value("name") == "Alice"
        assert instance.get_property_value("age") == 25

    def test_boundary_value_passes_constraint(self) -> None:
        src = """\
Class my::Person
{
    age: Integer[1];

    constraint validAge: $this.age >= 0;
}
"""
        interp = _build_interpreter(src)
        # age=0 is exactly on the boundary, should pass
        instance = interp.create_instance("my::Person", {"age": 0})
        assert instance.get_property_value("age") == 0


# ---------------------------------------------------------------------------
# 2. Constraint fails with error
# ---------------------------------------------------------------------------


class TestConstraintFails:
    def test_constraint_violation_raises_error(self) -> None:
        src = """\
Class my::Person
{
    age: Integer[1];

    constraint validAge: $this.age >= 0;
}
"""
        interp = _build_interpreter(src)
        with pytest.raises(ConstraintViolationError, match="validAge"):
            interp.create_instance("my::Person", {"age": -1})

    def test_constraint_violation_has_class_name(self) -> None:
        src = """\
Class my::Person
{
    age: Integer[1];

    constraint validAge: $this.age >= 0;
}
"""
        interp = _build_interpreter(src)
        with pytest.raises(ConstraintViolationError) as exc_info:
            interp.create_instance("my::Person", {"age": -5})
        err = exc_info.value
        assert err.constraint_name == "validAge"
        assert "my::Person" in err.class_name

    def test_constraint_violation_is_exception(self) -> None:
        """ConstraintViolationError is a proper Exception subclass."""
        err = ConstraintViolationError("myConstraint", "my::Foo")
        assert isinstance(err, Exception)
        assert "myConstraint" in str(err)
        assert "my::Foo" in str(err)


# ---------------------------------------------------------------------------
# 3. Multiple constraints
# ---------------------------------------------------------------------------


class TestMultipleConstraints:
    def test_all_constraints_pass(self) -> None:
        src = """\
Class my::Person
{
    name: String[1];
    age: Integer[1];

    constraint validAge: $this.age >= 0;
    constraint ageNotTooOld: $this.age <= 200;
}
"""
        interp = _build_interpreter(src)
        instance = interp.create_instance("my::Person", {"name": "Bob", "age": 50})
        assert instance.get_property_value("age") == 50

    def test_first_constraint_fails(self) -> None:
        src = """\
Class my::Person
{
    age: Integer[1];

    constraint validAge: $this.age >= 0;
    constraint ageNotTooOld: $this.age <= 200;
}
"""
        interp = _build_interpreter(src)
        with pytest.raises(ConstraintViolationError, match="validAge"):
            interp.create_instance("my::Person", {"age": -1})

    def test_second_constraint_fails(self) -> None:
        src = """\
Class my::Person
{
    age: Integer[1];

    constraint validAge: $this.age >= 0;
    constraint ageNotTooOld: $this.age <= 200;
}
"""
        interp = _build_interpreter(src)
        with pytest.raises(ConstraintViolationError, match="ageNotTooOld"):
            interp.create_instance("my::Person", {"age": 300})


# ---------------------------------------------------------------------------
# 4. Inherited constraints
# ---------------------------------------------------------------------------


class TestInheritedConstraints:
    def test_inherited_constraint_passes(self) -> None:
        src = """\
Class my::Animal
{
    age: Integer[1];

    constraint validAge: $this.age >= 0;
}

Class my::Dog extends my::Animal
{
    breed: String[1];
}
"""
        interp = _build_interpreter(src)
        instance = interp.create_instance("my::Dog", {"age": 5, "breed": "Labrador"})
        assert instance.get_property_value("breed") == "Labrador"

    def test_inherited_constraint_fails(self) -> None:
        src = """\
Class my::Animal
{
    age: Integer[1];

    constraint validAge: $this.age >= 0;
}

Class my::Dog extends my::Animal
{
    breed: String[1];
}
"""
        interp = _build_interpreter(src)
        with pytest.raises(ConstraintViolationError, match="validAge"):
            interp.create_instance("my::Dog", {"age": -1, "breed": "Poodle"})

    def test_subclass_own_plus_inherited_constraints(self) -> None:
        src = """\
Class my::Animal
{
    age: Integer[1];

    constraint validAge: $this.age >= 0;
}

Class my::Dog extends my::Animal
{
    breed: String[1];

    constraint breedNotEmpty: $this.breed != '';
}
"""
        interp = _build_interpreter(src)
        # Both pass
        instance = interp.create_instance("my::Dog", {"age": 3, "breed": "Husky"})
        assert instance.get_property_value("breed") == "Husky"

        # Inherited constraint fails
        with pytest.raises(ConstraintViolationError, match="validAge"):
            interp.create_instance("my::Dog", {"age": -1, "breed": "Husky"})

        # Own constraint fails
        with pytest.raises(ConstraintViolationError, match="breedNotEmpty"):
            interp.create_instance("my::Dog", {"age": 3, "breed": ""})


# ---------------------------------------------------------------------------
# 5. Constraint with tilde syntax
# ---------------------------------------------------------------------------


class TestTildeConstraintSyntax:
    def test_tilde_constraint_evaluated(self) -> None:
        src = """\
Class my::Foo
{
    ~positive: $this.x > 0;
    x: Integer[1];
}
"""
        interp = _build_interpreter(src)
        instance = interp.create_instance("my::Foo", {"x": 5})
        assert instance.get_property_value("x") == 5

        with pytest.raises(ConstraintViolationError, match="positive"):
            interp.create_instance("my::Foo", {"x": -1})


# ---------------------------------------------------------------------------
# 6. Constraint with compound expression (and)
# ---------------------------------------------------------------------------


class TestCompoundConstraint:
    def test_and_constraint(self) -> None:
        src = """\
Class my::Person
{
    age: Integer[1];

    constraint validAge: $this.age >= 0 && $this.age <= 150;
}
"""
        interp = _build_interpreter(src)
        instance = interp.create_instance("my::Person", {"age": 100})
        assert instance.get_property_value("age") == 100

        with pytest.raises(ConstraintViolationError, match="validAge"):
            interp.create_instance("my::Person", {"age": -1})

        with pytest.raises(ConstraintViolationError, match="validAge"):
            interp.create_instance("my::Person", {"age": 200})
