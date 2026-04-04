"""Tests for source location tracking in parser and compiler errors."""

from __future__ import annotations

import pytest

from legend.compiler.compiler import PureCompiler
from legend.compiler.errors import PureCompilationException
from legend.core.m3.types import Class, Enumeration
from legend.language.parser import parse_pure


class TestParserSourceInformation:
    """Verify that the parser attaches correct source_information to elements."""

    def test_class_source_information(self) -> None:
        source = "Class my::Person\n{\n  name: String[1];\n}"
        elements = parse_pure(source, source_id="test.pure")
        assert len(elements) == 1
        cls = elements[0]
        assert isinstance(cls, Class)
        si = cls.source_information
        assert si is not None
        assert si.source_id == "test.pure"
        assert si.start_line == 1
        assert si.start_column == 1
        assert si.end_line == 4
        assert si.end_column == 1

    def test_property_source_information(self) -> None:
        source = "Class Foo\n{\n  name: String[1];\n}"
        elements = parse_pure(source, source_id="test.pure")
        cls = elements[0]
        assert isinstance(cls, Class)
        assert len(cls.properties) == 1
        prop = cls.properties[0]
        si = prop.source_information
        assert si is not None
        assert si.start_line == 3
        assert si.start_column == 3

    def test_enum_source_information(self) -> None:
        source = "Enum my::Color\n{\n  Red,\n  Blue\n}"
        elements = parse_pure(source, source_id="test.pure")
        assert len(elements) == 1
        enum = elements[0]
        assert isinstance(enum, Enumeration)
        si = enum.source_information
        assert si is not None
        assert si.source_id == "test.pure"
        assert si.start_line == 1
        assert si.start_column == 1
        assert si.end_line == 5
        assert si.end_column == 1

    def test_function_source_information(self) -> None:
        from legend.core.m3.functions import ConcreteFunctionDefinition

        source = "function greet(name: String[1]): String[1]\n{\n  'hello'\n}"
        elements = parse_pure(source, source_id="test.pure")
        assert len(elements) == 1
        func = elements[0]
        assert isinstance(func, ConcreteFunctionDefinition)
        si = func.source_information
        assert si is not None
        assert si.start_line == 1
        assert si.start_column == 1

    def test_association_source_information(self) -> None:
        from legend.core.m3.associations import Association

        source = "Association my::AB\n{\n  a: ClassA[1];\n  b: ClassB[1];\n}"
        elements = parse_pure(source, source_id="test.pure")
        assert len(elements) == 1
        assoc = elements[0]
        assert isinstance(assoc, Association)
        si = assoc.source_information
        assert si is not None
        assert si.start_line == 1
        assert si.start_column == 1
        assert si.end_line == 5
        assert si.end_column == 1

    def test_multi_element_line_offsets(self) -> None:
        source = "Class Alpha\n{\n  x: Integer[1];\n}\n\nClass Beta\n{\n  y: String[1];\n}\n"
        elements = parse_pure(source, source_id="multi.pure")
        assert len(elements) == 2

        alpha = elements[0]
        assert isinstance(alpha, Class)
        assert alpha.source_information is not None
        assert alpha.source_information.start_line == 1
        assert alpha.source_information.end_line == 4

        beta = elements[1]
        assert isinstance(beta, Class)
        assert beta.source_information is not None
        assert beta.source_information.start_line == 6
        assert beta.source_information.end_line == 9

    def test_source_information_str_format(self) -> None:
        source = "Class Foo\n{\n}"
        elements = parse_pure(source, source_id="test.pure")
        cls = elements[0]
        assert isinstance(cls, Class)
        si = cls.source_information
        assert si is not None
        s = str(si)
        assert "test.pure" in s
        assert "1:1" in s


class TestCompilerErrorSourceLocation:
    """Verify that compiler errors include source location."""

    def test_unresolved_type_error_has_location(self) -> None:
        source = "Class my::Person\n{\n  pet: UnknownType[1];\n}"
        elements = parse_pure(source, source_id="test.pure")
        compiler = PureCompiler()
        with pytest.raises(PureCompilationException) as exc_info:
            compiler.compile(elements)
        error_str = str(exc_info.value)
        assert "Cannot resolve type 'UnknownType'" in error_str
        # The error should include source location from the property
        errors = exc_info.value.errors
        found = [e for e in errors if "UnknownType" in e.message]
        assert len(found) == 1
        assert found[0].source_information is not None
        assert found[0].source_information.source_id == "test.pure"

    def test_duplicate_element_error_has_location(self) -> None:
        source = "Class my::Dup\n{\n}\nClass my::Dup\n{\n}\n"
        elements = parse_pure(source, source_id="dup.pure")
        compiler = PureCompiler()
        with pytest.raises(PureCompilationException) as exc_info:
            compiler.compile(elements)
        errors = exc_info.value.errors
        dup_errors = [e for e in errors if "Duplicate" in e.message]
        assert len(dup_errors) >= 1
        assert dup_errors[0].source_information is not None
        assert dup_errors[0].source_information.source_id == "dup.pure"

    def test_error_str_includes_location(self) -> None:
        source = "Class Bad\n{\n  x: NoSuchType[1];\n}"
        elements = parse_pure(source, source_id="err.pure")
        compiler = PureCompiler()
        with pytest.raises(PureCompilationException) as exc_info:
            compiler.compile(elements)
        errors = exc_info.value.errors
        type_errors = [e for e in errors if "NoSuchType" in e.message]
        assert len(type_errors) == 1
        error_str = str(type_errors[0])
        # Error string should include the source id and location
        assert "err.pure" in error_str

    def test_multi_element_error_locations_differ(self) -> None:
        source = "Class First\n{\n  a: Missing1[1];\n}\n\nClass Second\n{\n  b: Missing2[1];\n}\n"
        elements = parse_pure(source, source_id="multi.pure")
        compiler = PureCompiler()
        with pytest.raises(PureCompilationException) as exc_info:
            compiler.compile(elements)
        errors = exc_info.value.errors
        missing1 = [e for e in errors if "Missing1" in e.message]
        missing2 = [e for e in errors if "Missing2" in e.message]
        assert len(missing1) == 1
        assert len(missing2) == 1
        # They should have different line numbers
        si1 = missing1[0].source_information
        si2 = missing2[0].source_information
        assert si1 is not None
        assert si2 is not None
        assert si1.start_line != si2.start_line
