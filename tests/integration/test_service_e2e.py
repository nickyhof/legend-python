"""End-to-end integration tests for the Service feature.

Full pipeline: define class + function + service -> compile -> execute service with params -> get results.
"""

from __future__ import annotations

import pytest

from legend.compiler.compiler import PureCompiler
from legend.language.parser import parse_pure
from legend.service.executor import ServiceExecutionError, ServiceExecutor


class TestServiceEndToEnd:
    def test_class_function_service_pipeline(self):
        """Full pipeline: class + function + service -> compile -> execute."""
        source = """\
Class my::Person
{
    firstName: String[1];
    lastName: String[1];
    age: Integer[1];
}

function my::getGreeting(name: String[1]): String[1]
{
    'Hello ' + $name
}

Service my::GreetingService
{
    pattern: '/api/greeting/{name}';
    documentation: 'Returns a greeting for the given name';
    execution: Single
    {
        function: my::getGreeting;
    }
    parameters:
    {
        name: String[1];
    }
}
"""
        elements = parse_pure(source)
        compiler = PureCompiler()
        model = compiler.compile(elements)

        # Verify the model has all elements
        cls = model.get_class("my::Person")
        assert cls.name == "Person"
        assert len(cls.properties) == 3

        svc = model.get_service("my::GreetingService")
        assert svc.pattern == "/api/greeting/{name}"
        assert svc.documentation == "Returns a greeting for the given name"

        # Execute the service
        executor = ServiceExecutor(model)
        result = executor.execute("my::GreetingService", {"name": "World"})
        assert result == "Hello World"

    def test_multiple_services_in_model(self):
        """Multiple services coexisting in the same model."""
        source = """\
function my::add(a: Integer[1], b: Integer[1]): Integer[1]
{
    $a + $b
}

function my::greet(name: String[1]): String[1]
{
    'Hi ' + $name
}

Service my::AddService
{
    pattern: '/api/add';
    execution: Single
    {
        function: my::add;
    }
    parameters:
    {
        a: Integer[1];
        b: Integer[1];
    }
}

Service my::GreetService
{
    pattern: '/api/greet/{name}';
    execution: Single
    {
        function: my::greet;
    }
    parameters:
    {
        name: String[1];
    }
}
"""
        elements = parse_pure(source)
        compiler = PureCompiler()
        model = compiler.compile(elements)
        executor = ServiceExecutor(model)

        result_add = executor.execute("my::AddService", {"a": 3, "b": 7})
        assert result_add == 10

        result_greet = executor.execute("my::GreetService", {"name": "Bob"})
        assert result_greet == "Hi Bob"

    def test_service_with_class_and_function(self):
        """Service referencing a function that uses class-typed logic."""
        source = """\
Class my::Trade
{
    ticker: String[1];
    quantity: Integer[1];
}

function my::describeTrade(ticker: String[1], qty: Integer[1]): String[1]
{
    $ticker + ' x ' + $qty
}

Service my::TradeService
{
    pattern: '/api/trade/{ticker}/{qty}';
    documentation: 'Describe a trade';
    execution: Single
    {
        function: my::describeTrade;
    }
    parameters:
    {
        ticker: String[1];
        qty: Integer[1];
    }
}
"""
        elements = parse_pure(source)
        compiler = PureCompiler()
        model = compiler.compile(elements)
        executor = ServiceExecutor(model)

        result = executor.execute("my::TradeService", {"ticker": "AAPL", "qty": 100})
        assert result == "AAPL x 100"

    def test_service_parameter_validation_in_pipeline(self):
        """Parameter validation catches type mismatches in the full pipeline."""
        source = """\
function my::process(count: Integer[1]): Integer[1]
{
    $count + 1
}

Service my::ProcessService
{
    pattern: '/api/process';
    execution: Single
    {
        function: my::process;
    }
    parameters:
    {
        count: Integer[1];
    }
}
"""
        elements = parse_pure(source)
        compiler = PureCompiler()
        model = compiler.compile(elements)
        executor = ServiceExecutor(model)

        # Correct usage
        assert executor.execute("my::ProcessService", {"count": 5}) == 6

        # Wrong type
        with pytest.raises(ServiceExecutionError, match="expected Integer"):
            executor.execute("my::ProcessService", {"count": "five"})

        # Missing required param
        with pytest.raises(ServiceExecutionError, match="Missing required"):
            executor.execute("my::ProcessService", {})

    def test_service_with_boolean_param(self):
        """Service with a boolean parameter."""
        source = """\
function my::check(flag: Boolean[1]): Boolean[1]
{
    $flag
}

Service my::CheckService
{
    pattern: '/api/check';
    execution: Single
    {
        function: my::check;
    }
    parameters:
    {
        flag: Boolean[1];
    }
}
"""
        elements = parse_pure(source)
        compiler = PureCompiler()
        model = compiler.compile(elements)
        executor = ServiceExecutor(model)

        assert executor.execute("my::CheckService", {"flag": True}) is True
        assert executor.execute("my::CheckService", {"flag": False}) is False

    def test_service_alongside_other_elements(self):
        """Service compiles correctly alongside classes, enums, functions."""
        source = """\
Enum my::Status
{
    Active,
    Inactive
}

Class my::Item
{
    name: String[1];
}

function my::getName(n: String[1]): String[1]
{
    $n
}

Service my::ItemService
{
    pattern: '/api/item/{n}';
    execution: Single
    {
        function: my::getName;
    }
    parameters:
    {
        n: String[1];
    }
}
"""
        elements = parse_pure(source)
        compiler = PureCompiler()
        model = compiler.compile(elements)

        # All elements registered
        assert model.get_enumeration("my::Status") is not None
        assert model.get_class("my::Item") is not None
        assert model.get_functions("my::getName") is not None
        assert model.get_service("my::ItemService") is not None

        executor = ServiceExecutor(model)
        assert executor.execute("my::ItemService", {"n": "Widget"}) == "Widget"
