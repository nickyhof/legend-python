"""Integration tests: roundtrip Pure source -> parse -> compile -> generate -> parse -> compile -> verify."""

from __future__ import annotations

from legend.codegen.pure_generator import PureCodeGenerator
from legend.compiler import PureCompiler
from legend.core.m3.graph import PureModel
from legend.core.m3.mapping import RelationalClassMapping
from legend.core.m3.packages import PackageableElement
from legend.core.m3.service import PureSingleExecution
from legend.language.parser import parse_pure


def _compile_source(source: str) -> PureModel:
    """Parse and compile Pure source, returning the model."""
    elements = parse_pure(source)
    packageable = [e for e in elements if isinstance(e, PackageableElement)]
    compiler = PureCompiler()
    compiler.compile(packageable)
    return compiler.model


def _roundtrip(source: str) -> tuple[PureModel, str, PureModel]:
    """Parse -> compile -> generate -> parse -> compile. Returns (model1, generated, model2)."""
    model1 = _compile_source(source)
    generated = PureCodeGenerator().generate_model(model1)
    model2 = _compile_source(generated)
    return model1, generated, model2


class TestTradeModelRoundtrip:
    """Roundtrip test with a Trade class model similar to TDS milestone tests."""

    SOURCE = """
    Class my::Trade
    {
        id: Integer[1];
        ticker: String[1];
        quantity: Float[1];
        price: Float[1];
    }

    Mapping my::TradeMapping
    (
        my::Trade: Relational
        {
            ~mainTable trade_table
            id: trade_table.trade_id,
            ticker: trade_table.ticker_symbol,
            quantity: trade_table.qty,
            price: trade_table.price
        }
    )

    function my::getTradeValue(t: my::Trade[1]): Float[1]
    {
        $t.quantity * $t.price
    }
    """

    def test_roundtrip_class(self):
        model1, generated, model2 = _roundtrip(self.SOURCE)

        cls1 = model1.get_class("my::Trade")
        cls2 = model2.get_class("my::Trade")

        assert cls1.name == cls2.name
        assert cls1.path == cls2.path

        props1 = [(p.name, p.generic_type.raw_type.name, str(p.multiplicity)) for p in cls1.properties]
        props2 = [(p.name, p.generic_type.raw_type.name, str(p.multiplicity)) for p in cls2.properties]
        assert props1 == props2

    def test_roundtrip_mapping(self):
        model1, generated, model2 = _roundtrip(self.SOURCE)

        m1 = model1.get_mapping("my::TradeMapping")
        m2 = model2.get_mapping("my::TradeMapping")

        assert m1.name == m2.name
        assert len(m1.class_mappings) == len(m2.class_mappings)

        cm1 = m1.class_mappings[0]
        cm2 = m2.class_mappings[0]
        assert isinstance(cm1, RelationalClassMapping)
        assert isinstance(cm2, RelationalClassMapping)
        assert cm1.table_name == cm2.table_name
        assert len(cm1.property_mappings) == len(cm2.property_mappings)

        # Check property mapping names
        pm_names1 = [(pm.property_name, pm.column_name) for pm in cm1.property_mappings]
        pm_names2 = [(pm.property_name, pm.column_name) for pm in cm2.property_mappings]
        assert pm_names1 == pm_names2

    def test_roundtrip_function(self):
        model1, generated, model2 = _roundtrip(self.SOURCE)

        funcs1 = model1.get_functions("my::getTradeValue")
        funcs2 = model2.get_functions("my::getTradeValue")

        assert len(funcs1) == len(funcs2)
        f1 = funcs1[0]
        f2 = funcs2[0]

        assert f1.name == f2.name
        assert len(f1.function_type.parameters) == len(f2.function_type.parameters)
        assert f1.function_type.parameters[0].name == f2.function_type.parameters[0].name


class TestComplexModelRoundtrip:
    """Roundtrip test with a complex model containing classes, enums, associations, functions."""

    SOURCE = """
    Enum my::Status
    {
        ACTIVE,
        INACTIVE,
        PENDING
    }

    Class my::Address
    {
        street: String[1];
        city: String[1];
        state: String[0..1];
    }

    Class my::Person
    {
        firstName: String[1];
        lastName: String[1];
        age: Integer[1];
        status: my::Status[1];
        address: my::Address[0..1];
        fullName() {$this.firstName + ' ' + $this.lastName}: String[1];
        constraint validAge: $this.age >= 0;
    }

    Class my::Employee extends my::Person
    {
        employeeId: String[1];
        salary: Float[1];
    }

    Association my::PersonAddress
    {
        person: my::Person[1];
        addresses: my::Address[*];
    }

    function my::greetPerson(p: my::Person[1]): String[1]
    {
        'Hello, ' + $p.firstName + ' ' + $p.lastName
    }

    function my::isAdult(p: my::Person[1]): Boolean[1]
    {
        $p.age >= 18
    }
    """

    def test_roundtrip_preserves_all_elements(self):
        model1, generated, model2 = _roundtrip(self.SOURCE)

        # All elements exist
        assert model2.get_enumeration("my::Status")
        assert model2.get_class("my::Address")
        assert model2.get_class("my::Person")
        assert model2.get_class("my::Employee")
        assert model2.get_association("my::PersonAddress")
        assert model2.get_functions("my::greetPerson")
        assert model2.get_functions("my::isAdult")

    def test_roundtrip_enum_values(self):
        model1, _, model2 = _roundtrip(self.SOURCE)

        enum1 = model1.get_enumeration("my::Status")
        enum2 = model2.get_enumeration("my::Status")
        assert [v.name for v in enum1.values] == [v.name for v in enum2.values]

    def test_roundtrip_class_properties(self):
        model1, _, model2 = _roundtrip(self.SOURCE)

        person1 = model1.get_class("my::Person")
        person2 = model2.get_class("my::Person")

        assert [p.name for p in person1.properties] == [p.name for p in person2.properties]
        assert [qp.name for qp in person1.qualified_properties] == [qp.name for qp in person2.qualified_properties]
        assert [c.name for c in person1.constraints] == [c.name for c in person2.constraints]

    def test_roundtrip_generalization(self):
        model1, _, model2 = _roundtrip(self.SOURCE)

        emp1 = model1.get_class("my::Employee")
        emp2 = model2.get_class("my::Employee")

        assert len(emp1.generalizations) == len(emp2.generalizations)
        # Both should extend Person
        assert emp1.generalizations[0].general.raw_type.path == "my::Person"
        assert emp2.generalizations[0].general.raw_type.path == "my::Person"

    def test_roundtrip_association(self):
        model1, _, model2 = _roundtrip(self.SOURCE)

        a1 = model1.get_association("my::PersonAddress")
        a2 = model2.get_association("my::PersonAddress")

        assert len(a1.properties) == len(a2.properties)
        assert [p.name for p in a1.properties] == [p.name for p in a2.properties]

    def test_roundtrip_function_params(self):
        model1, _, model2 = _roundtrip(self.SOURCE)

        funcs1 = model1.get_functions("my::greetPerson")
        funcs2 = model2.get_functions("my::greetPerson")

        params1 = funcs1[0].function_type.parameters
        params2 = funcs2[0].function_type.parameters
        assert len(params1) == len(params2)
        assert params1[0].name == params2[0].name


class TestServiceRoundtrip:
    """Roundtrip test for Service definitions."""

    SOURCE = """
    Class my::Trade
    {
        ticker: String[1];
    }

    function my::getTrades(ticker: String[1]): my::Trade[*]
    {
        my::Trade
    }

    Mapping my::TM
    (
        my::Trade: Relational
        {
            ~mainTable trades
            ticker: trades.ticker
        }
    )

    Service my::TradeService
    {
        pattern: '/api/trades';
        documentation: 'Get trades by ticker';
        execution: Single
        {
            function: my::getTrades;
            mapping: my::TM;
        }
        parameters:
        {
            ticker: String[1];
        }
    }
    """

    def test_roundtrip_service(self):
        model1, _, model2 = _roundtrip(self.SOURCE)

        svc1 = model1.get_service("my::TradeService")
        svc2 = model2.get_service("my::TradeService")

        assert svc1.name == svc2.name
        assert svc1.pattern == svc2.pattern
        assert svc1.documentation == svc2.documentation
        assert len(svc1.parameters) == len(svc2.parameters)
        assert svc1.parameters[0].name == svc2.parameters[0].name

        assert isinstance(svc1.execution, PureSingleExecution)
        assert isinstance(svc2.execution, PureSingleExecution)
        assert svc1.execution.function_path == svc2.execution.function_path
        assert svc1.execution.mapping_path == svc2.execution.mapping_path


class TestArithmeticExpressionRoundtrip:
    """Test that arithmetic expressions survive roundtrip."""

    def test_addition(self):
        source = """
        function my::add(a: Integer[1], b: Integer[1]): Integer[1]
        {
            $a + $b
        }
        """
        model1, generated, model2 = _roundtrip(source)
        assert model2.get_functions("my::add")

    def test_multiplication(self):
        source = """
        function my::mul(a: Integer[1], b: Integer[1]): Integer[1]
        {
            $a * $b
        }
        """
        model1, generated, model2 = _roundtrip(source)
        assert model2.get_functions("my::mul")

    def test_comparison(self):
        source = """
        function my::isPositive(x: Integer[1]): Boolean[1]
        {
            $x > 0
        }
        """
        model1, generated, model2 = _roundtrip(source)
        assert model2.get_functions("my::isPositive")

    def test_boolean_logic(self):
        source = """
        function my::check(a: Boolean[1], b: Boolean[1]): Boolean[1]
        {
            $a && $b
        }
        """
        model1, generated, model2 = _roundtrip(source)
        assert model2.get_functions("my::check")

    def test_string_concat(self):
        source = """
        function my::greet(name: String[1]): String[1]
        {
            'Hello, ' + $name
        }
        """
        model1, generated, model2 = _roundtrip(source)
        assert model2.get_functions("my::greet")

    def test_property_access(self):
        source = """
        Class my::Person
        {
            firstName: String[1];
            lastName: String[1];
        }

        function my::getName(p: my::Person[1]): String[1]
        {
            $p.firstName + ' ' + $p.lastName
        }
        """
        model1, generated, model2 = _roundtrip(source)
        funcs = model2.get_functions("my::getName")
        assert len(funcs) == 1
