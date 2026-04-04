"""Tests for Service definitions: parsing, compilation, and execution."""

from __future__ import annotations

import pytest

from legend.compiler.compiler import PureCompiler
from legend.compiler.errors import PureCompilationException
from legend.core.m3.multiplicity import Multiplicity
from legend.core.m3.service import (
    PureMultiExecution,
    PureSingleExecution,
    Service,
)
from legend.language.parser import parse_pure
from legend.service.executor import ServiceExecutionError, ServiceExecutor

# ---------------------------------------------------------------------------
# Parsing
# ---------------------------------------------------------------------------


class TestServiceParsing:
    def test_parse_basic_service(self):
        source = """\
Service my::TradeService
{
    pattern: '/api/trades/{ticker}';
    documentation: 'Get trades by ticker';
    execution: Single
    {
        function: my::getTradesByTicker;
    }
    parameters:
    {
        ticker: String[1];
    }
}
"""
        elements = parse_pure(source)
        assert len(elements) == 1
        svc = elements[0]
        assert isinstance(svc, Service)
        assert svc.name == "TradeService"
        assert svc.pattern == "/api/trades/{ticker}"
        assert svc.documentation == "Get trades by ticker"

    def test_parse_service_parameters(self):
        source = """\
Service my::Svc
{
    pattern: '/api/test';
    execution: Single
    {
        function: my::testFunc;
    }
    parameters:
    {
        name: String[1];
        age: Integer[0..1];
        tags: String[*];
    }
}
"""
        elements = parse_pure(source)
        svc = elements[0]
        assert isinstance(svc, Service)
        assert len(svc.parameters) == 3
        assert svc.parameters[0].name == "name"
        assert svc.parameters[0].multiplicity == Multiplicity(1, 1)
        assert svc.parameters[1].name == "age"
        assert svc.parameters[1].multiplicity == Multiplicity(0, 1)
        assert svc.parameters[2].name == "tags"
        assert svc.parameters[2].multiplicity == Multiplicity(0, None)

    def test_parse_single_execution_with_mapping(self):
        source = """\
Service my::Svc
{
    pattern: '/api/test';
    execution: Single
    {
        function: my::queryFunc;
        mapping: my::TradeMapping;
        runtime: my::TradeRuntime;
    }
}
"""
        elements = parse_pure(source)
        svc = elements[0]
        assert isinstance(svc, Service)
        exec_ = svc.execution
        assert isinstance(exec_, PureSingleExecution)
        assert exec_.function_path == "my::queryFunc"
        assert exec_.mapping_path == "my::TradeMapping"
        assert exec_.runtime_path == "my::TradeRuntime"

    def test_parse_multi_execution(self):
        source = """\
Service my::Svc
{
    pattern: '/api/test';
    execution: Multi
    {
        function: my::queryFunc;
        key: env;
        executions:
        {
            prod:
            {
                mapping: my::ProdMapping;
                runtime: my::ProdRuntime;
            }
            dev:
            {
                mapping: my::DevMapping;
            }
        }
    }
}
"""
        elements = parse_pure(source)
        svc = elements[0]
        assert isinstance(svc, Service)
        exec_ = svc.execution
        assert isinstance(exec_, PureMultiExecution)
        assert exec_.function_path == "my::queryFunc"
        assert exec_.execution_key == "env"
        assert len(exec_.executions) == 2
        assert exec_.executions[0].key == "prod"
        assert exec_.executions[0].mapping_path == "my::ProdMapping"
        assert exec_.executions[0].runtime_path == "my::ProdRuntime"
        assert exec_.executions[1].key == "dev"
        assert exec_.executions[1].mapping_path == "my::DevMapping"
        assert exec_.executions[1].runtime_path == ""

    def test_parse_service_with_documentation(self):
        source = """\
Service my::DocService
{
    pattern: '/api/docs';
    documentation: 'This service provides documentation endpoints';
    execution: Single
    {
        function: my::getDocs;
    }
}
"""
        elements = parse_pure(source)
        svc = elements[0]
        assert isinstance(svc, Service)
        assert svc.documentation == "This service provides documentation endpoints"

    def test_parse_service_no_parameters(self):
        source = """\
Service my::SimpleService
{
    pattern: '/api/all';
    execution: Single
    {
        function: my::getAll;
    }
}
"""
        elements = parse_pure(source)
        svc = elements[0]
        assert isinstance(svc, Service)
        assert svc.parameters == []
        assert svc.documentation == ""


# ---------------------------------------------------------------------------
# Compilation
# ---------------------------------------------------------------------------


class TestServiceCompilation:
    def test_compile_service_with_function(self):
        source = """\
function my::greet(name: String[1]): String[1]
{
    $name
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
        svc = model.get_service("my::GreetService")
        assert svc.name == "GreetService"
        assert svc.pattern == "/api/greet/{name}"
        # Parameter type should be resolved
        assert len(svc.parameters) == 1
        assert svc.parameters[0].type.raw_type is not None
        assert svc.parameters[0].type.raw_type.name == "String"

    def test_compile_service_missing_function(self):
        source = """\
Service my::BadService
{
    pattern: '/api/bad';
    execution: Single
    {
        function: my::nonExistent;
    }
}
"""
        elements = parse_pure(source)
        compiler = PureCompiler()
        with pytest.raises(PureCompilationException):
            compiler.compile(elements)

    def test_compile_service_parameter_type_resolution(self):
        source = """\
function my::search(name: String[1], count: Integer[1]): String[1]
{
    $name
}

Service my::SearchService
{
    pattern: '/api/search';
    execution: Single
    {
        function: my::search;
    }
    parameters:
    {
        name: String[1];
        count: Integer[1];
    }
}
"""
        elements = parse_pure(source)
        compiler = PureCompiler()
        model = compiler.compile(elements)
        svc = model.get_service("my::SearchService")
        assert svc.parameters[0].type.raw_type.name == "String"
        assert svc.parameters[1].type.raw_type.name == "Integer"

    def test_compile_service_registered_in_model(self):
        source = """\
function my::hello(): String[1]
{
    'hello'
}

Service my::HelloService
{
    pattern: '/api/hello';
    execution: Single
    {
        function: my::hello;
    }
}
"""
        elements = parse_pure(source)
        compiler = PureCompiler()
        model = compiler.compile(elements)
        # get_service should work
        svc = model.get_service("my::HelloService")
        assert svc is not None
        # get_element should also find it
        elem = model.get_element("my::HelloService")
        assert elem is svc

    def test_compile_service_not_found_raises(self):
        source = """\
function my::hello(): String[1]
{
    'hello'
}
"""
        elements = parse_pure(source)
        compiler = PureCompiler()
        model = compiler.compile(elements)
        with pytest.raises(KeyError, match="Service not found"):
            model.get_service("my::NonExistent")


# ---------------------------------------------------------------------------
# Execution
# ---------------------------------------------------------------------------


class TestServiceExecution:
    def test_execute_service_with_parameters(self):
        source = """\
function my::greet(name: String[1]): String[1]
{
    $name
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
        result = executor.execute("my::GreetService", {"name": "Alice"})
        assert result == "Alice"

    def test_execute_service_missing_required_parameter(self):
        source = """\
function my::greet(name: String[1]): String[1]
{
    $name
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
        with pytest.raises(ServiceExecutionError, match="Missing required parameter"):
            executor.execute("my::GreetService", {})

    def test_execute_service_wrong_parameter_type(self):
        source = """\
function my::count(n: Integer[1]): Integer[1]
{
    $n
}

Service my::CountService
{
    pattern: '/api/count';
    execution: Single
    {
        function: my::count;
    }
    parameters:
    {
        n: Integer[1];
    }
}
"""
        elements = parse_pure(source)
        compiler = PureCompiler()
        model = compiler.compile(elements)
        executor = ServiceExecutor(model)
        with pytest.raises(ServiceExecutionError, match="expected Integer"):
            executor.execute("my::CountService", {"n": "not_a_number"})

    def test_execute_service_not_found(self):
        source = """\
function my::hello(): String[1]
{
    'hello'
}
"""
        elements = parse_pure(source)
        compiler = PureCompiler()
        model = compiler.compile(elements)
        executor = ServiceExecutor(model)
        with pytest.raises(ServiceExecutionError, match="Service not found"):
            executor.execute("my::NonExistent", {})

    def test_execute_service_no_params(self):
        source = """\
function my::hello(): String[1]
{
    'hello'
}

Service my::HelloService
{
    pattern: '/api/hello';
    execution: Single
    {
        function: my::hello;
    }
}
"""
        elements = parse_pure(source)
        compiler = PureCompiler()
        model = compiler.compile(elements)
        executor = ServiceExecutor(model)
        result = executor.execute("my::HelloService")
        assert result == "hello"

    def test_execute_service_with_integer_param(self):
        source = """\
function my::double(n: Integer[1]): Integer[1]
{
    $n + $n
}

Service my::DoubleService
{
    pattern: '/api/double';
    execution: Single
    {
        function: my::double;
    }
    parameters:
    {
        n: Integer[1];
    }
}
"""
        elements = parse_pure(source)
        compiler = PureCompiler()
        model = compiler.compile(elements)
        executor = ServiceExecutor(model)
        result = executor.execute("my::DoubleService", {"n": 5})
        assert result == 10
