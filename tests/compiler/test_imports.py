"""Tests for import statement resolution in the compiler."""

from __future__ import annotations

import pytest

from legend.compiler.compiler import PureCompiler
from legend.compiler.errors import PureCompilationException
from legend.core.m3.generic_types import Generalization
from legend.core.m3.graph import PureModel
from legend.core.m3.multiplicity import PURE_ONE
from legend.core.m3.packages import PackageableElement
from legend.core.m3.properties import Property
from legend.core.m3.types import Class
from legend.language.parser import ImportStatement, parse_pure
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


def _make_property(name: str, type_path: str) -> Property:
    return Property(
        name=name,
        generic_type=UnresolvedGenericType(type_path=type_path),
        multiplicity=PURE_ONE,
    )


def _compile(elements: list[PackageableElement | ImportStatement]) -> PureModel:
    compiler = PureCompiler()
    return compiler.compile(elements)


# ---------------------------------------------------------------------------
# Wildcard import
# ---------------------------------------------------------------------------


class TestWildcardImport:
    def test_wildcard_import_resolves_type(self):
        """A wildcard import makes all elements in the package available by simple name."""
        address = _make_class("my::domain::Address", properties=[_make_property("street", "String")])
        person = _make_class(
            "other::pkg::Person",
            properties=[
                _make_property("name", "String"),
                _make_property("home", "Address"),  # unqualified, resolved via import
            ],
        )
        imp = ImportStatement("my::domain::*")

        model = _compile([address, imp, person])

        person_cls = model.get_class("other::pkg::Person")
        home_prop = person_cls.get_property("home")
        assert home_prop is not None
        assert home_prop.generic_type.raw_type is address

    def test_wildcard_import_multiple_elements(self):
        """Wildcard import makes all elements in the package available."""
        cls_a = _make_class("pkg::A")
        cls_b = _make_class("pkg::B")
        consumer = _make_class(
            "other::Consumer",
            properties=[
                _make_property("a", "A"),
                _make_property("b", "B"),
            ],
        )
        imp = ImportStatement("pkg::*")

        model = _compile([cls_a, cls_b, imp, consumer])

        consumer_cls = model.get_class("other::Consumer")
        assert consumer_cls.get_property("a").generic_type.raw_type is cls_a
        assert consumer_cls.get_property("b").generic_type.raw_type is cls_b


# ---------------------------------------------------------------------------
# Specific import
# ---------------------------------------------------------------------------


class TestSpecificImport:
    def test_specific_import_resolves_type(self):
        """A specific import makes exactly one element available by simple name."""
        address = _make_class("my::domain::Address", properties=[_make_property("street", "String")])
        person = _make_class(
            "other::pkg::Person",
            properties=[
                _make_property("name", "String"),
                _make_property("home", "Address"),
            ],
        )
        imp = ImportStatement("my::domain::Address")

        model = _compile([address, imp, person])

        person_cls = model.get_class("other::pkg::Person")
        home_prop = person_cls.get_property("home")
        assert home_prop is not None
        assert home_prop.generic_type.raw_type is address

    def test_specific_import_does_not_import_siblings(self):
        """A specific import only imports the named element, not siblings."""
        cls_a = _make_class("pkg::A")
        cls_b = _make_class("pkg::B")
        consumer = _make_class(
            "other::Consumer",
            properties=[_make_property("b", "B")],  # B is NOT imported
        )
        imp = ImportStatement("pkg::A")  # only A is imported

        with pytest.raises(PureCompilationException) as exc_info:
            _compile([cls_a, cls_b, imp, consumer])

        assert any("Cannot resolve type 'B'" in e.message for e in exc_info.value.errors)


# ---------------------------------------------------------------------------
# Unresolved import
# ---------------------------------------------------------------------------


class TestUnresolvedImport:
    def test_wildcard_import_unresolved_package(self):
        """A wildcard import of a non-existent package raises an error."""
        consumer = _make_class("Consumer")
        imp = ImportStatement("nonexistent::pkg::*")

        with pytest.raises(PureCompilationException) as exc_info:
            _compile([imp, consumer])

        assert any("Cannot resolve import package" in e.message for e in exc_info.value.errors)

    def test_specific_import_unresolved_element(self):
        """A specific import of a non-existent element raises an error."""
        consumer = _make_class("Consumer")
        imp = ImportStatement("nonexistent::pkg::Thing")

        with pytest.raises(PureCompilationException) as exc_info:
            _compile([imp, consumer])

        assert any("Cannot resolve import" in e.message for e in exc_info.value.errors)


# ---------------------------------------------------------------------------
# Multiple imports
# ---------------------------------------------------------------------------


class TestMultipleImports:
    def test_multiple_imports_from_different_packages(self):
        """Multiple imports from different packages all work."""
        address = _make_class("geo::Address", properties=[_make_property("city", "String")])
        color = _make_class("ui::Color", properties=[_make_property("name", "String")])
        consumer = _make_class(
            "app::Widget",
            properties=[
                _make_property("addr", "Address"),
                _make_property("color", "Color"),
            ],
        )
        imp1 = ImportStatement("geo::*")
        imp2 = ImportStatement("ui::*")

        model = _compile([address, color, imp1, imp2, consumer])

        widget = model.get_class("app::Widget")
        assert widget.get_property("addr").generic_type.raw_type is address
        assert widget.get_property("color").generic_type.raw_type is color

    def test_specific_and_wildcard_imports_combined(self):
        """Specific and wildcard imports can be mixed."""
        cls_a = _make_class("pkg1::A")
        cls_b = _make_class("pkg2::B")
        cls_c = _make_class("pkg2::C")
        consumer = _make_class(
            "app::Consumer",
            properties=[
                _make_property("a", "A"),
                _make_property("b", "B"),
                _make_property("c", "C"),
            ],
        )
        imp1 = ImportStatement("pkg1::A")  # specific
        imp2 = ImportStatement("pkg2::*")  # wildcard

        model = _compile([cls_a, cls_b, cls_c, imp1, imp2, consumer])

        consumer_cls = model.get_class("app::Consumer")
        assert consumer_cls.get_property("a").generic_type.raw_type is cls_a
        assert consumer_cls.get_property("b").generic_type.raw_type is cls_b
        assert consumer_cls.get_property("c").generic_type.raw_type is cls_c


# ---------------------------------------------------------------------------
# Fully-qualified references do not need imports
# ---------------------------------------------------------------------------


class TestFullyQualifiedNoImportNeeded:
    def test_fully_qualified_reference_without_import(self):
        """Fully-qualified type references work without any import."""
        address = _make_class("my::domain::Address", properties=[_make_property("street", "String")])
        person = _make_class(
            "other::Person",
            properties=[
                _make_property("name", "String"),
                _make_property("home", "my::domain::Address"),  # fully qualified
            ],
        )

        model = _compile([address, person])

        person_cls = model.get_class("other::Person")
        home_prop = person_cls.get_property("home")
        assert home_prop is not None
        assert home_prop.generic_type.raw_type is address


# ---------------------------------------------------------------------------
# Imports via parser (end-to-end with Pure source)
# ---------------------------------------------------------------------------


class TestImportParsing:
    def test_parsed_wildcard_import(self):
        """End-to-end: parser produces ImportStatement that compiler resolves."""
        source = """\
Class my::domain::Address {
    street: String[1];
}

import my::domain::*;

Class other::Person {
    name: String[1];
    home: Address[1];
}
"""
        elements = parse_pure(source)
        model = _compile(elements)

        person_cls = model.get_class("other::Person")
        address_cls = model.get_class("my::domain::Address")
        home_prop = person_cls.get_property("home")
        assert home_prop is not None
        assert home_prop.generic_type.raw_type is address_cls

    def test_parsed_specific_import(self):
        """End-to-end: specific import parsed and resolved."""
        source = """\
Class pkg::Foo {
    x: Integer[1];
}

import pkg::Foo;

Class other::Bar {
    foo: Foo[1];
}
"""
        elements = parse_pure(source)
        model = _compile(elements)

        bar_cls = model.get_class("other::Bar")
        foo_cls = model.get_class("pkg::Foo")
        foo_prop = bar_cls.get_property("foo")
        assert foo_prop is not None
        assert foo_prop.generic_type.raw_type is foo_cls

    def test_import_used_in_generalization(self):
        """Import resolution works for supertype references too."""
        source = """\
Class base::Animal {
    name: String[1];
}

import base::*;

Class pets::Dog extends Animal {
    breed: String[1];
}
"""
        elements = parse_pure(source)
        model = _compile(elements)

        dog_cls = model.get_class("pets::Dog")
        animal_cls = model.get_class("base::Animal")
        assert dog_cls.generalizations[0].general.raw_type is animal_cls
