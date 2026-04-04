"""Tests for protocol serialization (JSON serde for PureModelContextData)."""

from __future__ import annotations

import json

from legend.compiler.compiler import PureCompiler
from legend.core.m3.associations import Association
from legend.core.m3.functions import ConcreteFunctionDefinition, FunctionType
from legend.core.m3.generic_types import Generalization
from legend.core.m3.graph import PureModel
from legend.core.m3.multiplicity import PURE_ONE, ZERO_MANY, ZERO_ONE
from legend.core.m3.packages import PackageableElement
from legend.core.m3.profiles import Profile, Stereotype, Tag
from legend.core.m3.properties import Property
from legend.core.m3.types import (
    Class,
    Enumeration,
    EnumValue,
    StereotypePtr,
    TaggedValue,
)
from legend.core.m3.values import VariableExpression
from legend.language.unresolved import UnresolvedGenericType
from legend.protocol.model import (
    ProtocolClass,
    PureModelContextData,
)
from legend.protocol.serialization import (
    from_json,
    from_protocol,
    to_json,
    to_protocol,
)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _compile(elements: list[PackageableElement]) -> PureModel:
    return PureCompiler().compile(elements)


def _make_class(
    name: str,
    properties: list[Property] | None = None,
    generalizations: list[Generalization] | None = None,
    stereotypes: list[StereotypePtr] | None = None,
    tagged_values: list[TaggedValue] | None = None,
) -> Class:
    return Class(
        name=name,
        properties=properties or [],
        generalizations=generalizations or [],
        stereotypes=stereotypes or [],
        tagged_values=tagged_values or [],
    )


def _make_property(name: str, type_path: str, multiplicity=PURE_ONE) -> Property:
    return Property(
        name=name,
        generic_type=UnresolvedGenericType(type_path=type_path),
        multiplicity=multiplicity,
    )


def _make_string_property(name: str) -> Property:
    return _make_property(name, "String")


# ---------------------------------------------------------------------------
# 1. Class serialization
# ---------------------------------------------------------------------------


class TestClassSerialization:
    def test_simple_class_round_trip(self):
        cls = _make_class("my::pkg::Person", properties=[_make_string_property("name")])
        model = _compile([cls])

        json_str = to_json(model)
        pmcd = from_json(json_str)

        elements = from_protocol(pmcd)
        model2 = _compile(elements)

        person2 = model2.get_class("my::pkg::Person")
        assert person2.name == "Person"
        assert person2.path == "my::pkg::Person"
        assert person2.get_property("name") is not None
        assert person2.get_property("name").generic_type.raw_type.path == "String"

    def test_class_with_multiple_properties(self):
        cls = _make_class(
            "Employee",
            properties=[
                _make_string_property("name"),
                _make_property("age", "Integer"),
                _make_property("active", "Boolean"),
            ],
        )
        model = _compile([cls])

        pmcd = to_protocol(model)
        assert len(pmcd.elements) == 1
        pc = pmcd.elements[0]
        assert isinstance(pc, ProtocolClass)
        assert pc.name == "Employee"
        assert len(pc.properties) == 3
        prop_names = {p.name for p in pc.properties}
        assert prop_names == {"name", "age", "active"}

    def test_class_in_root_package(self):
        cls = _make_class("Animal", properties=[_make_string_property("species")])
        model = _compile([cls])

        pmcd = to_protocol(model)
        pc = pmcd.elements[0]
        assert isinstance(pc, ProtocolClass)
        assert pc.package == ""
        assert pc.name == "Animal"

    def test_class_multiplicity_serialization(self):
        cls = _make_class(
            "Container",
            properties=[
                _make_property("items", "String", ZERO_MANY),
                _make_property("label", "String", ZERO_ONE),
            ],
        )
        model = _compile([cls])

        json_str = to_json(model)
        data = json.loads(json_str)
        props = data["elements"][0]["properties"]

        items_prop = next(p for p in props if p["name"] == "items")
        assert items_prop["multiplicity"]["lowerBound"] == 0
        assert "upperBound" not in items_prop["multiplicity"]

        label_prop = next(p for p in props if p["name"] == "label")
        assert label_prop["multiplicity"]["lowerBound"] == 0
        assert label_prop["multiplicity"]["upperBound"] == 1


# ---------------------------------------------------------------------------
# 2. Enumeration serialization
# ---------------------------------------------------------------------------


class TestEnumerationSerialization:
    def test_enum_round_trip(self):
        enum = Enumeration(
            name="my::Color",
            values=[
                EnumValue(name="RED"),
                EnumValue(name="GREEN"),
                EnumValue(name="BLUE"),
            ],
        )
        model = _compile([enum])

        json_str = to_json(model)
        pmcd = from_json(json_str)
        elements = from_protocol(pmcd)
        model2 = _compile(elements)

        color2 = model2.get_enumeration("my::Color")
        assert color2.name == "Color"
        value_names = {v.name for v in color2.values}
        assert value_names == {"RED", "GREEN", "BLUE"}

    def test_enum_protocol_format(self):
        enum = Enumeration(
            name="Status",
            values=[EnumValue(name="ACTIVE"), EnumValue(name="INACTIVE")],
        )
        model = _compile([enum])

        json_str = to_json(model)
        data = json.loads(json_str)
        elem = data["elements"][0]

        assert elem["_type"] == "Enumeration"
        assert elem["name"] == "Status"
        assert len(elem["values"]) == 2
        assert elem["values"][0]["value"] == "ACTIVE"


# ---------------------------------------------------------------------------
# 3. Association serialization
# ---------------------------------------------------------------------------


class TestAssociationSerialization:
    def test_association_round_trip(self):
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

        json_str = to_json(model)
        pmcd = from_json(json_str)
        elements = from_protocol(pmcd)
        model2 = _compile(elements)

        person2 = model2.get_class("Person")
        firm2 = model2.get_class("Firm")

        # Association injects properties into the target classes
        assert person2.get_property("employer") is not None
        assert person2.get_property("employer").generic_type.raw_type is firm2
        assert firm2.get_property("employees") is not None
        assert firm2.get_property("employees").generic_type.raw_type is person2

    def test_association_protocol_format(self):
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

        json_str = to_json(model)
        data = json.loads(json_str)
        assoc_data = next(e for e in data["elements"] if e["_type"] == "association")

        assert assoc_data["name"] == "AB"
        assert len(assoc_data["properties"]) == 2


# ---------------------------------------------------------------------------
# 4. Function serialization
# ---------------------------------------------------------------------------


class TestFunctionSerialization:
    def test_function_round_trip(self):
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

        json_str = to_json(model)
        pmcd = from_json(json_str)
        elements = from_protocol(pmcd)
        model2 = _compile(elements)

        funcs = model2.get_functions("my::pkg::greet")
        assert len(funcs) == 1
        f = funcs[0]
        assert f.function_type.return_type.raw_type.path == "String"
        assert len(f.function_type.parameters) == 1
        assert f.function_type.parameters[0].name == "name"

    def test_function_protocol_format(self):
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

        json_str = to_json(model)
        data = json.loads(json_str)
        elem = data["elements"][0]

        assert elem["_type"] == "function"
        assert elem["name"] == "add"
        assert elem["returnType"] == "Integer"
        assert len(elem["parameters"]) == 2
        assert elem["parameters"][0]["name"] == "a"
        assert elem["parameters"][0]["type"] == "Integer"


# ---------------------------------------------------------------------------
# 5. Profile serialization
# ---------------------------------------------------------------------------


class TestProfileSerialization:
    def test_profile_round_trip(self):
        prof = Profile(
            name="my::TestProfile",
            stereotypes=[Stereotype(value="entity"), Stereotype(value="table")],
            tags=[Tag(value="doc"), Tag(value="deprecated")],
        )
        model = _compile([prof])

        json_str = to_json(model)
        pmcd = from_json(json_str)
        elements = from_protocol(pmcd)
        model2 = _compile(elements)

        prof2 = model2.get_profile("my::TestProfile")
        assert prof2.name == "TestProfile"
        assert {s.value for s in prof2.stereotypes} == {"entity", "table"}
        assert {t.value for t in prof2.tags} == {"doc", "deprecated"}

    def test_profile_protocol_format(self):
        prof = Profile(
            name="MyProfile",
            stereotypes=[Stereotype(value="st1")],
            tags=[Tag(value="tag1")],
        )
        model = _compile([prof])

        json_str = to_json(model)
        data = json.loads(json_str)
        elem = data["elements"][0]

        assert elem["_type"] == "profile"
        assert elem["name"] == "MyProfile"
        assert elem["stereotypes"] == ["st1"]
        assert elem["tags"] == ["tag1"]


# ---------------------------------------------------------------------------
# 6. Complex model with inheritance and cross-references
# ---------------------------------------------------------------------------


class TestComplexModel:
    def _build_elements(self) -> list[PackageableElement]:
        """Build a complex model with all element types."""
        color_enum = Enumeration(
            name="model::Color",
            values=[EnumValue(name="RED"), EnumValue(name="GREEN"), EnumValue(name="BLUE")],
        )
        vehicle = _make_class(
            "model::Vehicle",
            properties=[
                _make_string_property("make"),
                _make_property("color", "model::Color"),
            ],
        )
        car = _make_class(
            "model::Car",
            properties=[_make_property("numDoors", "Integer")],
            generalizations=[Generalization(general=UnresolvedGenericType(type_path="model::Vehicle"))],
        )
        person = _make_class(
            "model::Person",
            properties=[
                _make_string_property("name"),
                _make_property("age", "Integer"),
            ],
        )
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
        profile = Profile(
            name="model::TestProfile",
            stereotypes=[Stereotype(value="entity")],
            tags=[Tag(value="doc")],
        )
        return [color_enum, vehicle, car, person, assoc, func, profile]

    def test_full_round_trip(self):
        """Compile -> to_json -> from_json -> compile again -> verify equivalent."""
        elements = self._build_elements()
        model1 = _compile(elements)

        json_str = to_json(model1)
        pmcd = from_json(json_str)
        elements2 = from_protocol(pmcd)
        model2 = _compile(elements2)

        # Verify enum
        enum2 = model2.get_enumeration("model::Color")
        assert len(enum2.values) == 3
        assert {v.name for v in enum2.values} == {"RED", "GREEN", "BLUE"}

        # Verify classes
        vehicle2 = model2.get_class("model::Vehicle")
        car2 = model2.get_class("model::Car")
        person2 = model2.get_class("model::Person")

        # Car extends Vehicle
        assert car2.generalizations[0].general.raw_type is vehicle2

        # Car inherits properties from Vehicle
        all_car_props = {p.name for p in car2.all_properties()}
        assert "numDoors" in all_car_props
        assert "make" in all_car_props
        assert "color" in all_car_props

        # Vehicle.color is the Color enum
        color_prop = vehicle2.get_property("color")
        assert color_prop.generic_type.raw_type is enum2

        # Association injected properties
        assert person2.get_property("cars") is not None
        assert person2.get_property("cars").generic_type.raw_type is car2
        assert car2.get_property("owner") is not None
        assert car2.get_property("owner").generic_type.raw_type is person2

        # Function
        funcs = model2.get_functions("model::describe")
        assert len(funcs) == 1
        assert funcs[0].function_type.return_type.raw_type.path == "String"
        assert funcs[0].function_type.parameters[0].generic_type.raw_type is vehicle2

        # Profile
        prof2 = model2.get_profile("model::TestProfile")
        assert {s.value for s in prof2.stereotypes} == {"entity"}
        assert {t.value for t in prof2.tags} == {"doc"}

    def test_json_structure(self):
        """Verify the JSON structure matches Legend protocol conventions."""
        elements = self._build_elements()
        model = _compile(elements)

        json_str = to_json(model)
        data = json.loads(json_str)

        # Top-level structure
        assert data["_type"] == "data"
        assert "serializer" in data
        assert "elements" in data
        assert isinstance(data["elements"], list)

        # Collect element types
        type_counts: dict[str, int] = {}
        for elem in data["elements"]:
            t = elem["_type"]
            type_counts[t] = type_counts.get(t, 0) + 1

        assert type_counts["class"] == 3
        assert type_counts["Enumeration"] == 1
        assert type_counts["association"] == 1
        assert type_counts["function"] == 1
        assert type_counts["profile"] == 1

    def test_json_is_valid_json(self):
        """Ensure to_json produces valid JSON that can be parsed."""
        elements = self._build_elements()
        model = _compile(elements)

        json_str = to_json(model)
        # Should not raise
        parsed = json.loads(json_str)
        assert isinstance(parsed, dict)

    def test_double_round_trip(self):
        """model -> json -> model -> json -> verify JSON strings are identical."""
        elements = self._build_elements()
        model1 = _compile(elements)

        json1 = to_json(model1)
        pmcd = from_json(json1)
        elements2 = from_protocol(pmcd)
        model2 = _compile(elements2)
        json2 = to_json(model2)

        # Parse both to compare as data (order within elements may vary)
        data1 = json.loads(json1)
        data2 = json.loads(json2)

        # Sort elements by (_type, name) for stable comparison
        def sort_key(e: dict) -> tuple:
            return (e.get("_type", ""), e.get("name", ""))

        data1["elements"].sort(key=sort_key)
        data2["elements"].sort(key=sort_key)

        assert data1 == data2


# ---------------------------------------------------------------------------
# 7. Edge cases
# ---------------------------------------------------------------------------


class TestEdgeCases:
    def test_empty_model(self):
        model = PureModel()
        json_str = to_json(model)
        data = json.loads(json_str)
        assert data["elements"] == []

    def test_from_json_empty_elements(self):
        json_str = '{"_type": "data", "serializer": {}, "elements": []}'
        pmcd = from_json(json_str)
        assert len(pmcd.elements) == 0
        elements = from_protocol(pmcd)
        assert elements == []

    def test_to_protocol_returns_pmcd(self):
        model = PureModel()
        pmcd = to_protocol(model)
        assert isinstance(pmcd, PureModelContextData)
        assert pmcd._type == "data"

    def test_unknown_element_type_ignored(self):
        """Unknown _type values should be parsed but not converted to M3 elements."""
        json_str = json.dumps(
            {
                "_type": "data",
                "serializer": {},
                "elements": [
                    {"_type": "unknownThing", "package": "", "name": "X"},
                    {"_type": "class", "package": "", "name": "RealClass", "properties": []},
                ],
            }
        )
        pmcd = from_json(json_str)
        assert len(pmcd.elements) == 2

        # from_protocol should skip the unknown element
        elements = from_protocol(pmcd)
        assert len(elements) == 1
        assert elements[0].name == "RealClass"
