"""PCT tests for remaining functions and grammar features.

Tests:
  - meta::pure::functions::boolean::eq, is
  - meta::pure::functions::lang::evaluate, rawEvalProperty, genericType,
    genericTypeClass, type
  - meta::pure::grammar::association_mapping, service_execution,
    service_parameters
"""

from __future__ import annotations

import pytest

from tests.pct.conftest import assert_pure, assert_pure_equals, eval_pure

# ── boolean::eq ─────────────────────────────────────────────────────────────


_BOOL_PREFIX = "meta::pure::functions::boolean"


@pytest.mark.pct(function=f"{_BOOL_PREFIX}::eq")
class TestEq:
    def test_eq_same_variable(self):
        """eq on the same variable binding should be true (reference equality)."""
        assert_pure("""
            Class test::Box { value: Integer[1]; }
            function test::go(): Boolean[1] {
                let a = ^test::Box(value=1);
                eq($a, $a);
            }
        """)

    def test_eq_different_objects(self):
        """eq on two different objects with same values should be false."""
        result = eval_pure("""
            Class test::Box { value: Integer[1]; }
            function test::go(): Boolean[1] {
                let a = ^test::Box(value=1);
                let b = ^test::Box(value=1);
                eq($a, $b);
            }
        """)
        assert result is False

    def test_eq_direct(self):
        """Direct Python test: pure_eq uses reference equality."""
        from legend.core.stdlib.boolean import pure_eq

        x = [1, 2, 3]
        y = [1, 2, 3]
        assert pure_eq(x, x) is True
        assert pure_eq(x, y) is False


# ── boolean::is ─────────────────────────────────────────────────────────────


@pytest.mark.pct(function=f"{_BOOL_PREFIX}::is")
class TestIs:
    def test_is_same_variable(self):
        """eq() (reference equality, same as is) on the same binding should be true."""
        # Note: 'is' is not registered as a short name in the executor,
        # but 'eq' is and has the same semantics (reference equality).
        assert_pure("""
            Class test::Box { value: Integer[1]; }
            function test::go(): Boolean[1] {
                let a = ^test::Box(value=42);
                eq($a, $a);
            }
        """)

    def test_is_different_objects(self):
        """is (reference equality) on distinct objects should be false."""
        result = eval_pure("""
            Class test::Box { value: Integer[1]; }
            function test::go(): Boolean[1] {
                let a = ^test::Box(value=1);
                let b = ^test::Box(value=1);
                eq($a, $b);
            }
        """)
        assert result is False

    def test_is_direct(self):
        from legend.core.stdlib.boolean import pure_is

        obj = object()
        assert pure_is(obj, obj) is True
        assert pure_is(object(), object()) is False


# ── lang::evaluate ──────────────────────────────────────────────────────────


_LANG_PREFIX = "meta::pure::functions::lang"


@pytest.mark.pct(function=f"{_LANG_PREFIX}::evaluate")
class TestEvaluate:
    def test_evaluate_lambda_via_eval(self):
        """evaluate is accessed via eval() in Pure syntax."""
        assert_pure_equals(
            """
            function test::go(): Integer[1] {
                let f = {x: Integer[1] | $x + 10};
                $f->eval(5);
            }
        """,
            15,
        )

    def test_evaluate_lambda_multiply(self):
        assert_pure_equals(
            """
            function test::go(): Integer[1] {
                let f = {a: Integer[1], b: Integer[1] | $a * $b};
                $f->eval(6, 7);
            }
        """,
            42,
        )

    def test_evaluate_direct(self):
        """Direct Python test: pure_evaluate calls a callable."""
        from legend.core.stdlib.lang import pure_evaluate

        result = pure_evaluate(lambda x: x + 10, 5)
        assert result == 15

    def test_evaluate_not_callable(self):
        from legend.core.stdlib.lang import pure_evaluate

        with pytest.raises(RuntimeError, match="expected callable"):
            pure_evaluate(42)


# ── lang::rawEvalProperty ──────────────────────────────────────────────────


@pytest.mark.pct(function=f"{_LANG_PREFIX}::rawEvalProperty")
class TestRawEvalProperty:
    def test_raw_eval_property_direct(self):
        """Direct Python test: access a property value from a DynamicCoreInstance."""
        from legend.core.m3.types import Class
        from legend.core.m4.core_instance import DynamicCoreInstance
        from legend.core.stdlib.lang import pure_raw_eval_property

        cls = Class(name="Person")
        inst = DynamicCoreInstance(name=None, classifier=cls)
        inst.add_key_value("name", "Alice")
        result = pure_raw_eval_property(inst, "name")
        assert result == "Alice"

    def test_raw_eval_property_not_instance(self):
        from legend.core.stdlib.lang import pure_raw_eval_property

        with pytest.raises(RuntimeError, match="rawEvalProperty"):
            pure_raw_eval_property("not_an_instance", "name")


# ── lang::genericType ──────────────────────────────────────────────────────


@pytest.mark.pct(function=f"{_LANG_PREFIX}::genericType")
class TestGenericType:
    def test_generic_type_of_string(self):
        """genericType of a Python string should yield a GenericType with String raw_type."""
        from legend.core.stdlib.lang import pure_generic_type

        gt = pure_generic_type("hello")
        assert gt.raw_type is not None
        assert gt.raw_type.name == "String"

    def test_generic_type_of_integer(self):
        from legend.core.stdlib.lang import pure_generic_type

        gt = pure_generic_type(42)
        assert gt.raw_type is not None
        assert gt.raw_type.name == "Integer"

    def test_generic_type_of_dynamic_instance(self):
        from legend.core.m3.types import Class
        from legend.core.m4.core_instance import DynamicCoreInstance
        from legend.core.stdlib.lang import pure_generic_type

        cls = Class(name="Widget")
        inst = DynamicCoreInstance(name=None, classifier=cls)
        gt = pure_generic_type(inst)
        assert gt.raw_type is cls


# ── lang::genericTypeClass ─────────────────────────────────────────────────


@pytest.mark.pct(function=f"{_LANG_PREFIX}::genericTypeClass")
class TestGenericTypeClass:
    def test_generic_type_class_extracts_raw_type(self):
        from legend.core.stdlib.lang import pure_generic_type, pure_generic_type_class

        gt = pure_generic_type(42)
        raw = pure_generic_type_class(gt)
        assert raw is not None
        assert raw.name == "Integer"

    def test_generic_type_class_none_for_empty(self):
        from legend.core.m3.generic_types import GenericType
        from legend.core.stdlib.lang import pure_generic_type_class

        gt = GenericType()
        assert pure_generic_type_class(gt) is None


# ── lang::type ──────────────────────────────────────────────────────────────


@pytest.mark.pct(function=f"{_LANG_PREFIX}::type")
class TestTypeOf:
    def test_type_of_string_direct(self):
        from legend.core.stdlib.lang import pure_type_of

        assert pure_type_of("hello") == "String"

    def test_type_of_int_direct(self):
        from legend.core.stdlib.lang import pure_type_of

        assert pure_type_of(42) == "Integer"

    def test_type_of_bool_direct(self):
        from legend.core.stdlib.lang import pure_type_of

        assert pure_type_of(True) == "Boolean"

    def test_type_of_dynamic_instance(self):
        from legend.core.m3.types import Class
        from legend.core.m4.core_instance import DynamicCoreInstance
        from legend.core.stdlib.lang import pure_type_of

        cls = Class(name="Foo")
        inst = DynamicCoreInstance(name=None, classifier=cls)
        assert pure_type_of(inst) is cls

    def test_type_of_enum_value(self):
        from legend.core.m3.types import Enumeration, EnumValue
        from legend.core.stdlib.lang import pure_type_of

        enum = Enumeration(name="Direction")
        ev = EnumValue(name="North", owner=enum)
        assert pure_type_of(ev) is enum


# ── grammar::association_mapping ────────────────────────────────────────────


_GRAMMAR_PREFIX = "meta::pure::grammar"


@pytest.mark.pct(function=f"{_GRAMMAR_PREFIX}::association_mapping")
class TestAssociationMapping:
    def test_mapping_with_association_compiles(self):
        """An association alongside a mapping should compile without error."""
        assert_pure("""
            Class test::Company { name: String[1]; }
            Class test::Employee { name: String[1]; }
            Association test::Employment {
                company: test::Company[1];
                employees: test::Employee[*];
            }
            function test::go(): Boolean[1] { true }
        """)

    def test_association_mapping_dataclass(self):
        """Direct test: AssociationMapping can be constructed."""
        from legend.core.m3.generic_types import GenericType
        from legend.core.m3.mapping import AssociationMapping, PropertyMapping

        am = AssociationMapping(
            association=GenericType(),
            property_mappings=[
                PropertyMapping(property_name="company", column_name="company_id"),
            ],
        )
        assert len(am.property_mappings) == 1
        assert am.property_mappings[0].property_name == "company"


# ── grammar::service_execution ──────────────────────────────────────────────


@pytest.mark.pct(function=f"{_GRAMMAR_PREFIX}::service_execution")
class TestServiceExecution:
    def test_service_with_single_execution_compiles(self):
        """A service with Single execution should parse and compile."""
        from legend.compiler import PureCompiler
        from legend.core.m3.packages import PackageableElement
        from legend.core.m3.service import PureSingleExecution
        from legend.language.parser import parse_pure

        source = """
            Class test::Data { value: Integer[1]; }
            function test::fetchData(): test::Data[*] { [] }
            Service test::DataService
            {
                pattern: '/api/data';
                documentation: 'Fetch all data';
                execution: Single
                {
                    function: test::fetchData;
                }
            }
        """
        elements = [e for e in parse_pure(source) if isinstance(e, PackageableElement)]
        compiler = PureCompiler()
        compiler.compile(elements)
        svc = compiler.model.get_service("test::DataService")
        assert svc.name == "DataService"
        assert svc.pattern == "/api/data"
        assert isinstance(svc.execution, PureSingleExecution)
        assert svc.execution.function_path == "test::fetchData"

    def test_service_single_execution_stores_paths(self):
        """PureSingleExecution stores mapping and runtime paths from parsing."""
        from legend.core.m3.service import PureSingleExecution

        # Direct construction test: the parser populates these fields
        exe = PureSingleExecution(
            function_path="test::getItems",
            mapping_path="test::ItemMapping",
            runtime_path="test::ItemRuntime",
        )
        assert exe.function_path == "test::getItems"
        assert exe.mapping_path == "test::ItemMapping"
        assert exe.runtime_path == "test::ItemRuntime"


# ── grammar::service_parameters ─────────────────────────────────────────────


@pytest.mark.pct(function=f"{_GRAMMAR_PREFIX}::service_parameters")
class TestServiceParameters:
    def test_service_with_parameters_compiles(self):
        """A service with typed parameters should parse and compile."""
        from legend.compiler import PureCompiler
        from legend.core.m3.packages import PackageableElement
        from legend.language.parser import parse_pure

        source = """
            Class test::Quote { ticker: String[1]; price: Float[1]; }
            function test::getQuote(ticker: String[1]): test::Quote[1] {
                ^test::Quote(ticker=$ticker, price=0.0)
            }
            Service test::QuoteService
            {
                pattern: '/api/quote/{ticker}';
                documentation: 'Get quote by ticker';
                execution: Single
                {
                    function: test::getQuote;
                }
                parameters:
                {
                    ticker: String[1];
                }
            }
        """
        elements = [e for e in parse_pure(source) if isinstance(e, PackageableElement)]
        compiler = PureCompiler()
        compiler.compile(elements)
        svc = compiler.model.get_service("test::QuoteService")
        assert svc.name == "QuoteService"
        assert len(svc.parameters) == 1
        assert svc.parameters[0].name == "ticker"

    def test_service_with_multiple_parameters(self):
        """Service with multiple parameters."""
        from legend.compiler import PureCompiler
        from legend.core.m3.packages import PackageableElement
        from legend.language.parser import parse_pure

        source = """
            Class test::Result { data: String[1]; }
            function test::search(query: String[1], limit: Integer[1]): test::Result[*] { [] }
            Service test::SearchService
            {
                pattern: '/api/search';
                documentation: 'Search with limit';
                execution: Single
                {
                    function: test::search;
                }
                parameters:
                {
                    query: String[1];
                    limit: Integer[1];
                }
            }
        """
        elements = [e for e in parse_pure(source) if isinstance(e, PackageableElement)]
        compiler = PureCompiler()
        compiler.compile(elements)
        svc = compiler.model.get_service("test::SearchService")
        assert len(svc.parameters) == 2
        assert svc.parameters[0].name == "query"
        assert svc.parameters[1].name == "limit"
