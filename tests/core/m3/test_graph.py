import pytest

from legend.core.m3.graph import PureModel
from legend.core.m3.types import Class, Enumeration, EnumValue


def test_bootstrap_primitives():
    model = PureModel()
    for name in ["String", "Integer", "Float", "Decimal", "Boolean", "Date", "StrictDate", "DateTime", "Number"]:
        pt = model.get_primitive_type(name)
        assert pt.name == name


def test_unknown_primitive_raises():
    model = PureModel()
    with pytest.raises(KeyError):
        model.get_primitive_type("Unknown")


def test_add_and_get_class():
    model = PureModel()
    pkg = model.get_or_create_package("my::domain")
    person = Class(name="Person")
    pkg.add_child(person)
    model.add_class(person)

    assert model.get_class("my::domain::Person") is person


def test_get_missing_class_raises():
    model = PureModel()
    with pytest.raises(KeyError, match="Class not found"):
        model.get_class("missing::Class")


def test_add_and_get_enumeration():
    model = PureModel()
    pkg = model.get_or_create_package("my")
    color = Enumeration(name="Color", values=[EnumValue(name="Red"), EnumValue(name="Blue")])
    pkg.add_child(color)
    model.add_enumeration(color)

    assert model.get_enumeration("my::Color") is color


def test_resolve_type():
    model = PureModel()
    assert model.resolve_type("String") is model.get_primitive_type("String")
    assert model.resolve_type("Any") is model.any_type
    assert model.resolve_type("Nil") is model.nil_type
    assert model.resolve_type("NonExistent") is None


def test_package_creation():
    model = PureModel()
    pkg1 = model.get_or_create_package("a::b::c")
    pkg2 = model.get_or_create_package("a::b::c")
    assert pkg1 is pkg2

    pkg_a = model.root_package.get_child("a")
    assert pkg_a is not None


def test_type_helpers():
    model = PureModel()
    gt = model.string_type()
    assert gt.raw_type is model.get_primitive_type("String")

    gt = model.integer_type()
    assert gt.raw_type is model.get_primitive_type("Integer")

    gt = model.boolean_type()
    assert gt.raw_type is model.get_primitive_type("Boolean")
