"""Tests for external model loading, compilation helpers, and model merging."""

from __future__ import annotations

import json
import os
import tempfile

import pytest

from legend.compiler.compiler import PureCompiler
from legend.core.m3.associations import Association
from legend.core.m3.generic_types import Generalization
from legend.core.m3.graph import PureModel
from legend.core.m3.multiplicity import PURE_ONE, ZERO_MANY
from legend.core.m3.packages import PackageableElement
from legend.core.m3.properties import Property
from legend.core.m3.types import (
    Class,
    Enumeration,
    EnumValue,
)
from legend.language.unresolved import UnresolvedGenericType
from legend.protocol.model import PureModelContextData
from legend.protocol.serialization import (
    compile_protocol,
    from_json,
    load_model_from_dict,
    load_model_from_file,
    merge_models,
    to_json,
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


def _person_dict() -> dict:
    """A minimal valid protocol dict with a Person class."""
    return {
        "_type": "data",
        "serializer": {"name": "pure", "version": "vX_X_X"},
        "origin": {},
        "elements": [
            {
                "_type": "class",
                "package": "my::pkg",
                "name": "Person",
                "properties": [
                    {
                        "name": "name",
                        "type": "String",
                        "multiplicity": {"lowerBound": 1, "upperBound": 1},
                    }
                ],
            }
        ],
    }


def _firm_dict() -> dict:
    """A minimal valid protocol dict with a Firm class."""
    return {
        "_type": "data",
        "serializer": {"name": "pure", "version": "vX_X_X"},
        "origin": {},
        "elements": [
            {
                "_type": "class",
                "package": "my::pkg",
                "name": "Firm",
                "properties": [
                    {
                        "name": "legalName",
                        "type": "String",
                        "multiplicity": {"lowerBound": 1, "upperBound": 1},
                    }
                ],
            }
        ],
    }


# ---------------------------------------------------------------------------
# 1. load_model_from_file
# ---------------------------------------------------------------------------


class TestLoadModelFromFile:
    def test_load_from_json_file(self):
        data = _person_dict()
        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False, encoding="utf-8") as f:
            json.dump(data, f)
            path = f.name

        try:
            model = load_model_from_file(path)
            person = model.get_class("my::pkg::Person")
            assert person.name == "Person"
            assert person.get_property("name") is not None
            assert person.get_property("name").generic_type.raw_type.path == "String"
        finally:
            os.unlink(path)

    def test_file_not_found(self):
        with pytest.raises(FileNotFoundError):
            load_model_from_file("/nonexistent/path/model.json")

    def test_invalid_json_file(self):
        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False, encoding="utf-8") as f:
            f.write("NOT VALID JSON {{{")
            path = f.name

        try:
            with pytest.raises(json.JSONDecodeError):
                load_model_from_file(path)
        finally:
            os.unlink(path)


# ---------------------------------------------------------------------------
# 2. load_model_from_dict
# ---------------------------------------------------------------------------


class TestLoadModelFromDict:
    def test_load_from_dict(self):
        data = _person_dict()
        model = load_model_from_dict(data)
        person = model.get_class("my::pkg::Person")
        assert person.name == "Person"
        assert person.get_property("name").generic_type.raw_type.path == "String"

    def test_empty_elements(self):
        data = {"_type": "data", "serializer": {}, "elements": []}
        model = load_model_from_dict(data)
        # Should produce a valid model with no user elements
        assert model.get_element("my::pkg::Person") is None

    def test_missing_elements_key(self):
        # PureModelContextData.from_dict defaults elements to [] when missing
        data = {"_type": "data", "serializer": {}}
        model = load_model_from_dict(data)
        assert model.get_element("Anything") is None

    def test_class_with_enum_property(self):
        data = {
            "_type": "data",
            "serializer": {},
            "elements": [
                {
                    "_type": "Enumeration",
                    "package": "",
                    "name": "Color",
                    "values": [
                        {"value": "RED"},
                        {"value": "GREEN"},
                    ],
                },
                {
                    "_type": "class",
                    "package": "",
                    "name": "Car",
                    "properties": [
                        {
                            "name": "color",
                            "type": "Color",
                            "multiplicity": {"lowerBound": 1, "upperBound": 1},
                        }
                    ],
                },
            ],
        }
        model = load_model_from_dict(data)
        car = model.get_class("Car")
        color_prop = car.get_property("color")
        assert color_prop.generic_type.raw_type.path == "Color"
        enum = model.get_enumeration("Color")
        assert {v.name for v in enum.values} == {"RED", "GREEN"}


# ---------------------------------------------------------------------------
# 3. compile_protocol
# ---------------------------------------------------------------------------


class TestCompileProtocol:
    def test_compile_protocol_simple(self):
        pmcd = PureModelContextData.from_dict(_person_dict())
        model = compile_protocol(pmcd)
        person = model.get_class("my::pkg::Person")
        assert person.path == "my::pkg::Person"

    def test_compile_protocol_with_function(self):
        data = {
            "_type": "data",
            "serializer": {},
            "elements": [
                {
                    "_type": "function",
                    "package": "util",
                    "name": "identity",
                    "parameters": [
                        {
                            "name": "x",
                            "type": "String",
                            "multiplicity": {"lowerBound": 1, "upperBound": 1},
                        }
                    ],
                    "returnType": "String",
                    "returnMultiplicity": {"lowerBound": 1, "upperBound": 1},
                }
            ],
        }
        pmcd = PureModelContextData.from_dict(data)
        model = compile_protocol(pmcd)
        funcs = model.get_functions("util::identity")
        assert len(funcs) == 1
        assert funcs[0].function_type.return_type.raw_type.path == "String"


# ---------------------------------------------------------------------------
# 4. merge_models
# ---------------------------------------------------------------------------


class TestMergeModels:
    def test_merge_two_models(self):
        model_a = load_model_from_dict(_person_dict())
        model_b = load_model_from_dict(_firm_dict())

        merged = merge_models(model_a, model_b)

        person = merged.get_class("my::pkg::Person")
        firm = merged.get_class("my::pkg::Firm")
        assert person.name == "Person"
        assert firm.name == "Firm"
        assert person.get_property("name").generic_type.raw_type.path == "String"
        assert firm.get_property("legalName").generic_type.raw_type.path == "String"

    def test_merge_single_model(self):
        model = load_model_from_dict(_person_dict())
        merged = merge_models(model)
        person = merged.get_class("my::pkg::Person")
        assert person.name == "Person"

    def test_merge_no_models_raises(self):
        with pytest.raises(ValueError, match="at least one model"):
            merge_models()

    def test_merge_preserves_all_element_types(self):
        """Merge a model with classes and a model with an enum."""
        class_data = _person_dict()
        enum_data = {
            "_type": "data",
            "serializer": {},
            "elements": [
                {
                    "_type": "Enumeration",
                    "package": "types",
                    "name": "Status",
                    "values": [{"value": "ACTIVE"}, {"value": "INACTIVE"}],
                }
            ],
        }

        model_a = load_model_from_dict(class_data)
        model_b = load_model_from_dict(enum_data)

        merged = merge_models(model_a, model_b)
        assert merged.get_class("my::pkg::Person") is not None
        enum = merged.get_enumeration("types::Status")
        assert {v.name for v in enum.values} == {"ACTIVE", "INACTIVE"}

    def test_merge_three_models(self):
        data_a = _person_dict()
        data_b = _firm_dict()
        data_c = {
            "_type": "data",
            "serializer": {},
            "elements": [
                {
                    "_type": "class",
                    "package": "ext",
                    "name": "Address",
                    "properties": [
                        {
                            "name": "street",
                            "type": "String",
                            "multiplicity": {"lowerBound": 1, "upperBound": 1},
                        }
                    ],
                }
            ],
        }

        merged = merge_models(
            load_model_from_dict(data_a),
            load_model_from_dict(data_b),
            load_model_from_dict(data_c),
        )
        assert merged.get_class("my::pkg::Person") is not None
        assert merged.get_class("my::pkg::Firm") is not None
        assert merged.get_class("ext::Address") is not None


# ---------------------------------------------------------------------------
# 5. Error handling
# ---------------------------------------------------------------------------


class TestErrorHandling:
    def test_invalid_json_string_in_from_json(self):
        with pytest.raises(json.JSONDecodeError):
            from_json("not json at all")

    def test_missing_name_in_class_element(self):
        """A class element without a 'name' field should raise during deserialization."""
        data = {
            "_type": "data",
            "serializer": {},
            "elements": [
                {"_type": "class", "package": "", "properties": []},
            ],
        }
        with pytest.raises(KeyError):
            load_model_from_dict(data)

    def test_missing_property_fields(self):
        """Properties missing required fields should raise during deserialization."""
        data = {
            "_type": "data",
            "serializer": {},
            "elements": [
                {
                    "_type": "class",
                    "package": "",
                    "name": "Bad",
                    "properties": [
                        {"name": "x"}  # missing 'type' and 'multiplicity'
                    ],
                }
            ],
        }
        with pytest.raises(KeyError):
            load_model_from_dict(data)


# ---------------------------------------------------------------------------
# 6. Round-trip: model -> JSON file -> load -> verify equivalent
# ---------------------------------------------------------------------------


class TestRoundTrip:
    def test_model_to_file_and_back(self):
        # Build and compile a model with multiple element types
        person = _make_class(
            "demo::Person",
            properties=[_make_property("name", "String")],
        )
        firm = _make_class(
            "demo::Firm",
            properties=[_make_property("legalName", "String")],
        )
        assoc = Association(
            name="demo::Employment",
            properties=[
                Property(
                    name="employer",
                    generic_type=UnresolvedGenericType(type_path="demo::Firm"),
                    multiplicity=PURE_ONE,
                ),
                Property(
                    name="employees",
                    generic_type=UnresolvedGenericType(type_path="demo::Person"),
                    multiplicity=ZERO_MANY,
                ),
            ],
        )
        original_model = _compile([person, firm, assoc])

        # Write to a temp file
        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False, encoding="utf-8") as f:
            f.write(to_json(original_model))
            path = f.name

        try:
            # Reload
            reloaded_model = load_model_from_file(path)

            # Verify classes
            p2 = reloaded_model.get_class("demo::Person")
            f2 = reloaded_model.get_class("demo::Firm")
            assert p2.name == "Person"
            assert f2.name == "Firm"

            # Verify association-injected properties
            assert p2.get_property("employer") is not None
            assert p2.get_property("employer").generic_type.raw_type is f2
            assert f2.get_property("employees") is not None
            assert f2.get_property("employees").generic_type.raw_type is p2

            # Verify JSON equivalence
            json1 = json.loads(to_json(original_model))
            json2 = json.loads(to_json(reloaded_model))

            def sort_key(e: dict) -> tuple:
                return (e.get("_type", ""), e.get("name", ""))

            json1["elements"].sort(key=sort_key)
            json2["elements"].sort(key=sort_key)
            assert json1 == json2
        finally:
            os.unlink(path)

    def test_enum_round_trip_via_file(self):
        enum = Enumeration(
            name="colors::RGB",
            values=[EnumValue(name="R"), EnumValue(name="G"), EnumValue(name="B")],
        )
        original = _compile([enum])

        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False, encoding="utf-8") as f:
            f.write(to_json(original))
            path = f.name

        try:
            reloaded = load_model_from_file(path)
            e2 = reloaded.get_enumeration("colors::RGB")
            assert {v.name for v in e2.values} == {"R", "G", "B"}
        finally:
            os.unlink(path)
