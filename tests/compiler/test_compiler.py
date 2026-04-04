"""Tests for the multi-pass Pure compiler."""

from __future__ import annotations

import pytest

from legend.compiler.compiler import PureCompiler
from legend.compiler.errors import PureCompilationException
from legend.core.m3.associations import Association
from legend.core.m3.functions import ConcreteFunctionDefinition, FunctionType
from legend.core.m3.generic_types import Generalization
from legend.core.m3.graph import PureModel
from legend.core.m3.multiplicity import PURE_ONE, ZERO_MANY
from legend.core.m3.packages import PackageableElement
from legend.core.m3.properties import Property
from legend.core.m3.types import Class, Enumeration, EnumValue
from legend.core.m3.values import VariableExpression
from legend.language.unresolved import UnresolvedGenericType

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_class(
    name: str,
    properties: list[Property] | None = None,
    generalizations: list[Generalization] | None = None,
) -> Class:
    return Class(
        name=name,
        properties=properties or [],
        generalizations=generalizations or [],
    )


def _make_property(name: str, type_path: str, multiplicity=PURE_ONE) -> Property:
    return Property(
        name=name,
        generic_type=UnresolvedGenericType(type_path=type_path),
        multiplicity=multiplicity,
    )


def _make_string_property(name: str) -> Property:
    return _make_property(name, "String")


def _compile(elements: list[PackageableElement]) -> PureModel:
    compiler = PureCompiler()
    return compiler.compile(elements)


# ---------------------------------------------------------------------------
# 1. Simple class — correct package path
# ---------------------------------------------------------------------------


class TestSimpleClass:
    def test_class_registered_in_model(self):
        cls = _make_class("my::pkg::Person", properties=[_make_string_property("name")])
        model = _compile([cls])

        resolved = model.get_class("my::pkg::Person")
        assert resolved is cls
        assert resolved.name == "Person"
        assert resolved.path == "my::pkg::Person"

    def test_class_in_root_package(self):
        cls = _make_class("Animal", properties=[_make_string_property("species")])
        model = _compile([cls])

        resolved = model.get_class("Animal")
        assert resolved is cls
        assert resolved.package is model.root_package


# ---------------------------------------------------------------------------
# 2. Generalization (inheritance) linking
# ---------------------------------------------------------------------------


class TestGeneralization:
    def test_supertype_linked(self):
        base = _make_class("my::pkg::Animal", properties=[_make_string_property("name")])
        child = _make_class(
            "my::pkg::Dog",
            generalizations=[Generalization(general=UnresolvedGenericType(type_path="my::pkg::Animal"))],
        )

        model = _compile([base, child])

        dog = model.get_class("my::pkg::Dog")
        assert len(dog.generalizations) == 1
        gen = dog.generalizations[0]
        assert gen.general.raw_type is base
        assert gen.specific is dog

    def test_inherited_properties(self):
        base = _make_class("Base", properties=[_make_string_property("baseProp")])
        child = _make_class(
            "Child",
            properties=[_make_string_property("childProp")],
            generalizations=[Generalization(general=UnresolvedGenericType(type_path="Base"))],
        )

        model = _compile([base, child])

        child_cls = model.get_class("Child")
        all_props = child_cls.all_properties()
        prop_names = [p.name for p in all_props]
        assert "childProp" in prop_names
        assert "baseProp" in prop_names


# ---------------------------------------------------------------------------
# 3. Property type resolution
# ---------------------------------------------------------------------------


class TestPropertyTypeResolution:
    def test_property_referencing_another_class(self):
        address = _make_class("Address", properties=[_make_string_property("street")])
        person = _make_class(
            "Person",
            properties=[
                _make_string_property("name"),
                _make_property("address", "Address"),
            ],
        )

        model = _compile([address, person])

        person_cls = model.get_class("Person")
        addr_prop = person_cls.get_property("address")
        assert addr_prop is not None
        assert addr_prop.generic_type.raw_type is address

    def test_property_with_primitive_type(self):
        cls = _make_class("Thing", properties=[_make_property("count", "Integer")])
        model = _compile([cls])

        thing = model.get_class("Thing")
        count_prop = thing.get_property("count")
        assert count_prop is not None
        assert count_prop.generic_type.raw_type is model.get_primitive_type("Integer")


# ---------------------------------------------------------------------------
# 4. Enumeration
# ---------------------------------------------------------------------------


class TestEnumeration:
    def test_enum_registered(self):
        enum = Enumeration(
            name="my::Color",
            values=[
                EnumValue(name="RED"),
                EnumValue(name="GREEN"),
                EnumValue(name="BLUE"),
            ],
        )

        model = _compile([enum])

        resolved = model.get_enumeration("my::Color")
        assert resolved is enum
        assert resolved.name == "Color"
        assert len(resolved.values) == 3
        assert resolved.get_value("RED") is not None

    def test_enum_values_have_owner(self):
        enum = Enumeration(
            name="Status",
            values=[EnumValue(name="ACTIVE"), EnumValue(name="INACTIVE")],
        )

        model = _compile([enum])

        resolved = model.get_enumeration("Status")
        for val in resolved.values:
            assert val.owner is resolved


# ---------------------------------------------------------------------------
# 5. Function registration
# ---------------------------------------------------------------------------


class TestFunction:
    def test_function_registered(self):
        func = ConcreteFunctionDefinition(
            name="my::pkg::greet",
            function_type=FunctionType(
                parameters=[
                    VariableExpression(
                        name="name",
                        generic_type=UnresolvedGenericType(type_path="String"),
                        multiplicity=PURE_ONE,
                    ),
                ],
                return_type=UnresolvedGenericType(type_path="String"),
                return_multiplicity=PURE_ONE,
            ),
        )

        model = _compile([func])

        funcs = model.get_functions("my::pkg::greet")
        assert len(funcs) == 1
        assert funcs[0] is func

    def test_function_types_resolved(self):
        func = ConcreteFunctionDefinition(
            name="add",
            function_type=FunctionType(
                parameters=[
                    VariableExpression(
                        name="a",
                        generic_type=UnresolvedGenericType(type_path="Integer"),
                        multiplicity=PURE_ONE,
                    ),
                    VariableExpression(
                        name="b",
                        generic_type=UnresolvedGenericType(type_path="Integer"),
                        multiplicity=PURE_ONE,
                    ),
                ],
                return_type=UnresolvedGenericType(type_path="Integer"),
                return_multiplicity=PURE_ONE,
            ),
        )

        model = _compile([func])

        resolved_func = model.get_functions("add")[0]
        int_type = model.get_primitive_type("Integer")
        assert resolved_func.function_type.return_type.raw_type is int_type
        for param in resolved_func.function_type.parameters:
            assert param.generic_type.raw_type is int_type


# ---------------------------------------------------------------------------
# 6. Association — properties injected into both classes
# ---------------------------------------------------------------------------


class TestAssociation:
    def test_association_injects_properties(self):
        person = _make_class("Person", properties=[_make_string_property("name")])
        firm = _make_class("Firm", properties=[_make_string_property("legalName")])

        assoc = Association(
            name="PersonFirm",
            properties=[
                Property(
                    name="employer",
                    generic_type=UnresolvedGenericType(type_path="Firm"),
                    multiplicity=PURE_ONE,
                ),
                Property(
                    name="employees",
                    generic_type=UnresolvedGenericType(type_path="Person"),
                    multiplicity=ZERO_MANY,
                ),
            ],
        )

        model = _compile([person, firm, assoc])

        person_cls = model.get_class("Person")
        firm_cls = model.get_class("Firm")

        # "employer" property (type=Firm) should be injected into Person
        employer_prop = person_cls.get_property("employer")
        assert employer_prop is not None
        assert employer_prop.generic_type.raw_type is firm_cls

        # "employees" property (type=Person) should be injected into Firm
        employees_prop = firm_cls.get_property("employees")
        assert employees_prop is not None
        assert employees_prop.generic_type.raw_type is person_cls

    def test_association_registered_in_model(self):
        a = _make_class("A")
        b = _make_class("B")
        assoc = Association(
            name="AB",
            properties=[
                Property(
                    name="bs",
                    generic_type=UnresolvedGenericType(type_path="B"),
                    multiplicity=ZERO_MANY,
                ),
                Property(
                    name="a",
                    generic_type=UnresolvedGenericType(type_path="A"),
                    multiplicity=PURE_ONE,
                ),
            ],
        )

        model = _compile([a, b, assoc])
        resolved = model.get_association("AB")
        assert resolved is assoc


# ---------------------------------------------------------------------------
# 7. Duplicate class name raises error
# ---------------------------------------------------------------------------


class TestDuplicateDetection:
    def test_duplicate_class_raises(self):
        cls1 = _make_class("Person")
        cls2 = _make_class("Person")

        with pytest.raises(PureCompilationException) as exc_info:
            _compile([cls1, cls2])

        assert len(exc_info.value.errors) == 1
        assert "Duplicate" in exc_info.value.errors[0].message

    def test_duplicate_in_package(self):
        cls1 = _make_class("my::pkg::Person")
        cls2 = _make_class("my::pkg::Person")

        with pytest.raises(PureCompilationException) as exc_info:
            _compile([cls1, cls2])

        assert "Duplicate" in str(exc_info.value)


# ---------------------------------------------------------------------------
# 8. Unresolved type reference raises error
# ---------------------------------------------------------------------------


class TestUnresolvedType:
    def test_unresolved_property_type_raises(self):
        cls = _make_class(
            "Person",
            properties=[_make_property("address", "NonExistentType")],
        )

        with pytest.raises(PureCompilationException) as exc_info:
            _compile([cls])

        errors = exc_info.value.errors
        assert any("Cannot resolve type" in e.message for e in errors)

    def test_unresolved_supertype_raises(self):
        cls = _make_class(
            "Dog",
            generalizations=[Generalization(general=UnresolvedGenericType(type_path="NonExistent"))],
        )

        with pytest.raises(PureCompilationException) as exc_info:
            _compile([cls])

        errors = exc_info.value.errors
        assert any("Cannot resolve type" in e.message for e in errors)


# ---------------------------------------------------------------------------
# 9. Complete small model
# ---------------------------------------------------------------------------


class TestCompleteModel:
    def test_full_model(self):
        """Compile a model with classes, enum, function, and association."""
        # Enum
        color_enum = Enumeration(
            name="model::Color",
            values=[EnumValue(name="RED"), EnumValue(name="GREEN"), EnumValue(name="BLUE")],
        )

        # Classes
        vehicle = _make_class(
            "model::Vehicle",
            properties=[
                _make_string_property("make"),
                _make_property("color", "model::Color"),
            ],
        )
        car = _make_class(
            "model::Car",
            properties=[
                _make_property("numDoors", "Integer"),
            ],
            generalizations=[Generalization(general=UnresolvedGenericType(type_path="model::Vehicle"))],
        )
        person = _make_class(
            "model::Person",
            properties=[
                _make_string_property("name"),
                _make_property("age", "Integer"),
            ],
        )

        # Association
        assoc = Association(
            name="model::PersonCar",
            properties=[
                Property(
                    name="cars",
                    generic_type=UnresolvedGenericType(type_path="model::Car"),
                    multiplicity=ZERO_MANY,
                ),
                Property(
                    name="owner",
                    generic_type=UnresolvedGenericType(type_path="model::Person"),
                    multiplicity=PURE_ONE,
                ),
            ],
        )

        # Function
        func = ConcreteFunctionDefinition(
            name="model::describe",
            function_type=FunctionType(
                parameters=[
                    VariableExpression(
                        name="v",
                        generic_type=UnresolvedGenericType(type_path="model::Vehicle"),
                        multiplicity=PURE_ONE,
                    ),
                ],
                return_type=UnresolvedGenericType(type_path="String"),
                return_multiplicity=PURE_ONE,
            ),
        )

        model = _compile([color_enum, vehicle, car, person, assoc, func])

        # Verify enum
        resolved_enum = model.get_enumeration("model::Color")
        assert len(resolved_enum.values) == 3

        # Verify classes
        vehicle_cls = model.get_class("model::Vehicle")
        car_cls = model.get_class("model::Car")
        person_cls = model.get_class("model::Person")

        # Car extends Vehicle
        assert car_cls.generalizations[0].general.raw_type is vehicle_cls

        # Car inherits "make" and "color" from Vehicle
        all_car_props = car_cls.all_properties()
        prop_names = {p.name for p in all_car_props}
        assert "numDoors" in prop_names
        assert "make" in prop_names
        assert "color" in prop_names

        # Vehicle.color type is the Color enum
        color_prop = vehicle_cls.get_property("color")
        assert color_prop is not None
        assert color_prop.generic_type.raw_type is resolved_enum

        # Association injected properties
        assert person_cls.get_property("cars") is not None
        assert person_cls.get_property("cars").generic_type.raw_type is car_cls
        assert car_cls.get_property("owner") is not None
        assert car_cls.get_property("owner").generic_type.raw_type is person_cls

        # Function
        funcs = model.get_functions("model::describe")
        assert len(funcs) == 1
        assert funcs[0].function_type.return_type.raw_type is model.get_primitive_type("String")
        assert funcs[0].function_type.parameters[0].generic_type.raw_type is vehicle_cls
