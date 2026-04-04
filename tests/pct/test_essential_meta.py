"""PCT tests for meta::pure::functions::meta::* introspection functions.

Tests: id, type, instanceOf, canResolveService, enumName, enumValues,
       extractEnumValue, stereotype, tag, profile, elementToPath,
       pathToElement, functionReturnType, functionReturnMultiplicity
"""

from __future__ import annotations

import pytest

from tests.pct.conftest import assert_pure, assert_pure_equals, eval_pure

_PREFIX = "meta::pure::functions::meta"


# ── id ──────────────────────────────────────────────────────────────────────


@pytest.mark.pct(function=f"{_PREFIX}::id")
class TestId:
    def test_id_returns_integer(self):
        """id() on a constructed object should return an integer."""
        result = eval_pure("""
            Class test::Thing { name: String[1]; }
            function test::go(): Integer[1] {
                let t = ^test::Thing(name='hello');
                $t->id();
            }
        """)
        assert isinstance(result, int)

    def test_id_different_objects(self):
        """Two distinct objects should get different ids."""
        assert_pure("""
            Class test::Thing { name: String[1]; }
            function test::go(): Boolean[1] {
                let a = ^test::Thing(name='a');
                let b = ^test::Thing(name='b');
                $a->id() != $b->id();
            }
        """)


# ── type ────────────────────────────────────────────────────────────────────


@pytest.mark.pct(function=f"{_PREFIX}::type")
class TestType:
    def test_type_of_string_direct(self):
        """pure_type on a Python string should return 'String'."""
        from legend.core.stdlib.meta import pure_type

        assert pure_type("hello") == "String"

    def test_type_of_integer_direct(self):
        from legend.core.stdlib.meta import pure_type

        assert pure_type(42) == "Integer"

    def test_type_of_boolean_direct(self):
        from legend.core.stdlib.meta import pure_type

        assert pure_type(True) == "Boolean"

    def test_type_of_float_direct(self):
        from legend.core.stdlib.meta import pure_type

        assert pure_type(3.14) == "Float"

    def test_type_of_dynamic_instance(self):
        """pure_type on a DynamicCoreInstance should return the classifier."""
        from legend.core.m3.types import Class
        from legend.core.m4.core_instance import DynamicCoreInstance
        from legend.core.stdlib.meta import pure_type

        cls = Class(name="Person")
        inst = DynamicCoreInstance(name=None, classifier=cls)
        result = pure_type(inst)
        assert result is cls

    def test_type_of_enum_value(self):
        """pure_type on an EnumValue should return its owner enumeration."""
        from legend.core.m3.types import Enumeration, EnumValue
        from legend.core.stdlib.meta import pure_type

        enum = Enumeration(name="Color")
        ev = EnumValue(name="Red", owner=enum)
        result = pure_type(ev)
        assert result is enum


# ── instanceOf ──────────────────────────────────────────────────────────────


@pytest.mark.pct(function=f"{_PREFIX}::instanceOf")
class TestInstanceOf:
    def test_integer_instance_of(self):
        assert_pure("""
            function test::go(): Boolean[1] { 42->instanceOf(Integer) }
        """)

    def test_string_instance_of(self):
        assert_pure("""
            function test::go(): Boolean[1] { 'hello'->instanceOf(String) }
        """)

    def test_boolean_instance_of(self):
        assert_pure("""
            function test::go(): Boolean[1] { true->instanceOf(Boolean) }
        """)

    def test_custom_class_instance_of(self):
        assert_pure("""
            Class test::Widget { x: Integer[1]; }
            function test::go(): Boolean[1] {
                let w = ^test::Widget(x=1);
                $w->instanceOf(test::Widget);
            }
        """)


# ── canResolveService ───────────────────────────────────────────────────────


@pytest.mark.pct(function=f"{_PREFIX}::canResolveService")
class TestCanResolveService:
    def test_can_resolve_service_direct(self):
        """Direct Python test: returns False for a nonexistent service."""
        from legend.compiler import PureCompiler
        from legend.core.stdlib.meta import pure_can_resolve_service

        compiler = PureCompiler()
        compiler.compile([])
        assert pure_can_resolve_service(compiler.model, "nonexistent::Service") is False


# ── enumName ────────────────────────────────────────────────────────────────


@pytest.mark.pct(function=f"{_PREFIX}::enumName")
class TestEnumName:
    def test_enum_name_pure(self):
        assert_pure_equals(
            """
            Enum test::Color { Red, Green, Blue }
            function test::go(): String[1] {
                test::Color.Red->enumName();
            }
        """,
            "Red",
        )

    def test_enum_name_green(self):
        assert_pure_equals(
            """
            Enum test::Color { Red, Green, Blue }
            function test::go(): String[1] {
                test::Color.Green->enumName();
            }
        """,
            "Green",
        )

    def test_enum_name_direct(self):
        from legend.core.m3.types import EnumValue
        from legend.core.stdlib.meta import pure_enum_name

        ev = EnumValue(name="Red")
        assert pure_enum_name(ev) == "Red"


# ── enumValues ──────────────────────────────────────────────────────────────


@pytest.mark.pct(function=f"{_PREFIX}::enumValues")
class TestEnumValues:
    def test_enum_values_size(self):
        assert_pure_equals(
            """
            Enum test::Color { Red, Green, Blue }
            function test::go(): Integer[1] {
                test::Color->enumValues()->size();
            }
        """,
            3,
        )

    def test_enum_values_single(self):
        assert_pure_equals(
            """
            Enum test::Bit { On }
            function test::go(): Integer[1] {
                test::Bit->enumValues()->size();
            }
        """,
            1,
        )

    def test_enum_values_direct(self):
        from legend.core.m3.types import Enumeration, EnumValue
        from legend.core.stdlib.meta import pure_enum_values

        enum = Enumeration(
            name="Color",
            values=[
                EnumValue(name="Red"),
                EnumValue(name="Green"),
                EnumValue(name="Blue"),
            ],
        )
        result = pure_enum_values(enum)
        assert len(result) == 3
        assert result[0].name == "Red"


# ── extractEnumValue ────────────────────────────────────────────────────────


@pytest.mark.pct(function=f"{_PREFIX}::extractEnumValue")
class TestExtractEnumValue:
    def test_extract_enum_value_pure(self):
        assert_pure_equals(
            """
            Enum test::Color { Red, Green, Blue }
            function test::go(): String[1] {
                extractEnumValue(test::Color, 'Red')->enumName();
            }
        """,
            "Red",
        )

    def test_extract_enum_value_direct(self):
        from legend.core.m3.types import Enumeration, EnumValue
        from legend.core.stdlib.meta import pure_extract_enum_value

        ev_red = EnumValue(name="Red")
        ev_green = EnumValue(name="Green")
        enum = Enumeration(name="Color", values=[ev_red, ev_green])
        result = pure_extract_enum_value(enum, "Green")
        assert result is ev_green

    def test_extract_enum_value_not_found(self):
        from legend.core.m3.types import Enumeration, EnumValue
        from legend.core.stdlib.meta import pure_extract_enum_value

        enum = Enumeration(name="Color", values=[EnumValue(name="Red")])
        with pytest.raises(ValueError, match="not found"):
            pure_extract_enum_value(enum, "Purple")


# ── stereotype ──────────────────────────────────────────────────────────────


@pytest.mark.pct(function=f"{_PREFIX}::stereotype")
class TestStereotype:
    def test_stereotype_direct_with_stereotypes(self):
        """Test pure_stereotype returns stereotypes from an element."""
        from legend.core.m3.types import Class, StereotypePtr
        from legend.core.stdlib.meta import pure_stereotype

        cls = Class(
            name="OldClass",
            stereotypes=[StereotypePtr(profile="test::meta", value="deprecated")],
        )
        result = pure_stereotype(cls)
        assert len(result) == 1
        assert result[0].value == "deprecated"

    def test_stereotype_direct_empty(self):
        from legend.core.m3.types import Class
        from legend.core.stdlib.meta import pure_stereotype

        cls = Class(name="PlainClass")
        result = pure_stereotype(cls)
        assert result == []


# ── tag ─────────────────────────────────────────────────────────────────────


@pytest.mark.pct(function=f"{_PREFIX}::tag")
class TestTag:
    def test_tag_direct_with_tagged_values(self):
        """Test pure_tag returns tagged values from an element."""
        from legend.core.m3.types import Class, TaggedValue, TagPtr
        from legend.core.stdlib.meta import pure_tag

        cls = Class(
            name="DocClass",
            tagged_values=[
                TaggedValue(
                    tag=TagPtr(profile="test::docs", value="description"),
                    value="A documented class",
                )
            ],
        )
        result = pure_tag(cls)
        assert len(result) == 1
        assert result[0].value == "A documented class"

    def test_tag_direct_empty(self):
        from legend.core.m3.types import Class
        from legend.core.stdlib.meta import pure_tag

        cls = Class(name="Plain")
        result = pure_tag(cls)
        assert result == []


# ── profile ─────────────────────────────────────────────────────────────────


@pytest.mark.pct(function=f"{_PREFIX}::profile")
class TestProfile:
    def test_profile_direct(self):
        """Test pure_profile resolves a profile from the model."""
        from legend.compiler import PureCompiler
        from legend.core.m3.packages import PackageableElement
        from legend.core.stdlib.meta import pure_profile
        from legend.language.parser import parse_pure

        source = """
            Profile test::myProfile
            {
                stereotypes: [deprecated];
                tags: [doc];
            }
        """
        elements = [e for e in parse_pure(source) if isinstance(e, PackageableElement)]
        compiler = PureCompiler()
        compiler.compile(elements)
        result = pure_profile(compiler.model, "test::myProfile")
        assert result.name == "myProfile"

    def test_profile_not_found(self):
        from legend.compiler import PureCompiler
        from legend.core.stdlib.meta import pure_profile

        compiler = PureCompiler()
        compiler.compile([])
        with pytest.raises(KeyError):
            pure_profile(compiler.model, "nonexistent::Profile")


# ── elementToPath ───────────────────────────────────────────────────────────


@pytest.mark.pct(function=f"{_PREFIX}::elementToPath")
class TestElementToPath:
    def test_element_to_path_with_full_path(self):
        from legend.core.m3.types import Class
        from legend.core.stdlib.meta import pure_element_to_path

        cls = Class(name="Person")
        cls._full_path = "my::pkg::Person"  # type: ignore[attr-defined]
        assert pure_element_to_path(cls) == "my::pkg::Person"

    def test_element_to_path_simple_name(self):
        from legend.core.m3.types import Class
        from legend.core.stdlib.meta import pure_element_to_path

        cls = Class(name="Simple")
        # No _full_path, no path attr -> falls back to name
        assert pure_element_to_path(cls) == "Simple"


# ── pathToElement ───────────────────────────────────────────────────────────


@pytest.mark.pct(function=f"{_PREFIX}::pathToElement")
class TestPathToElement:
    def test_path_to_element_finds_class(self):
        from legend.compiler import PureCompiler
        from legend.core.m3.packages import PackageableElement
        from legend.core.stdlib.meta import pure_path_to_element
        from legend.language.parser import parse_pure

        source = """
            Class test::Person { name: String[1]; }
        """
        elements = [e for e in parse_pure(source) if isinstance(e, PackageableElement)]
        compiler = PureCompiler()
        compiler.compile(elements)
        result = pure_path_to_element(compiler.model, "test::Person")
        assert result.name == "Person"

    def test_path_to_element_not_found(self):
        from legend.compiler import PureCompiler
        from legend.core.stdlib.meta import pure_path_to_element

        compiler = PureCompiler()
        compiler.compile([])
        with pytest.raises(KeyError, match="Element not found"):
            pure_path_to_element(compiler.model, "nonexistent::Class")


# ── functionReturnType ──────────────────────────────────────────────────────


@pytest.mark.pct(function=f"{_PREFIX}::functionReturnType")
class TestFunctionReturnType:
    def test_function_return_type_direct(self):
        """Test that functionReturnType returns the return type of a compiled function."""
        from legend.compiler import PureCompiler
        from legend.core.m3.packages import PackageableElement
        from legend.core.stdlib.meta import pure_function_return_type
        from legend.language.parser import parse_pure

        source = """
            function test::add(a: Integer[1], b: Integer[1]): Integer[1] { $a + $b }
        """
        elements = [e for e in parse_pure(source) if isinstance(e, PackageableElement)]
        compiler = PureCompiler()
        compiler.compile(elements)
        funcs = compiler.model.get_functions("test::add")
        func = funcs[0]
        rt = pure_function_return_type(func)
        # return type should be an Integer GenericType
        assert rt.raw_type is not None
        assert rt.raw_type.name == "Integer"


# ── functionReturnMultiplicity ──────────────────────────────────────────────


@pytest.mark.pct(function=f"{_PREFIX}::functionReturnMultiplicity")
class TestFunctionReturnMultiplicity:
    def test_function_return_multiplicity_direct(self):
        """Test that functionReturnMultiplicity returns the multiplicity."""
        from legend.compiler import PureCompiler
        from legend.core.m3.packages import PackageableElement
        from legend.core.stdlib.meta import pure_function_return_multiplicity
        from legend.language.parser import parse_pure

        source = """
            function test::greet(name: String[1]): String[1] { 'Hello, ' + $name }
        """
        elements = [e for e in parse_pure(source) if isinstance(e, PackageableElement)]
        compiler = PureCompiler()
        compiler.compile(elements)
        funcs = compiler.model.get_functions("test::greet")
        func = funcs[0]
        mult = pure_function_return_multiplicity(func)
        assert mult.lower_bound == 1
        assert mult.upper_bound == 1
