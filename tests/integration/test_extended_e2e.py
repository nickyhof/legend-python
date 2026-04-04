"""Extended end-to-end integration tests: Pure source -> parse -> compile -> interpret."""

from __future__ import annotations

from legend.compiler import PureCompiler
from legend.core.m3.packages import PackageableElement
from legend.interpreter.interpreter import PureInterpreter
from legend.language.parser import parse_pure


def _compile_and_interpret(source: str) -> tuple[PureCompiler, PureInterpreter]:
    elements = [e for e in parse_pure(source) if isinstance(e, PackageableElement)]
    compiler = PureCompiler()
    compiler.compile(elements)
    return compiler, PureInterpreter(compiler.model)


class TestLetBindingsE2E:
    """End-to-end tests for let bindings in multi-expression function bodies."""

    SOURCE = """
    function my::computeArea(length: Integer[1], width: Integer[1]): Integer[1]
    {
        let area = $length * $width;
        $area
    }
    """

    def test_let_binding_e2e(self):
        _, interp = _compile_and_interpret(self.SOURCE)
        result = interp.execute("my::computeArea", [5, 3])
        assert result == 15


class TestMultiLetE2E:
    """End-to-end tests for chained let bindings."""

    SOURCE = """
    function my::tripleCalc(n: Integer[1]): Integer[1]
    {
        let doubled = $n * 2;
        let tripled = $n * 3;
        $doubled + $tripled
    }
    """

    def test_chained_lets(self):
        _, interp = _compile_and_interpret(self.SOURCE)
        result = interp.execute("my::tripleCalc", [4])
        assert result == 20  # 4*2 + 4*3 = 8 + 12


class TestIfE2E:
    """End-to-end tests for if expression."""

    SOURCE = """
    function my::classify(n: Integer[1]): String[1]
    {
        if($n > 0, | 'positive', | 'non-positive')
    }
    """

    def test_if_positive(self):
        _, interp = _compile_and_interpret(self.SOURCE)
        assert interp.execute("my::classify", [5]) == "positive"

    def test_if_zero(self):
        _, interp = _compile_and_interpret(self.SOURCE)
        assert interp.execute("my::classify", [0]) == "non-positive"

    def test_if_negative(self):
        _, interp = _compile_and_interpret(self.SOURCE)
        assert interp.execute("my::classify", [-3]) == "non-positive"


class TestMultiExpressionFunctionE2E:
    """End-to-end tests for functions with multiple expressions."""

    SOURCE = """
    function my::buildGreeting(first: String[1], last: String[1]): String[1]
    {
        let full = $first + ' ' + $last;
        'Hello, ' + $full + '!'
    }
    """

    def test_multi_expr_greeting(self):
        _, interp = _compile_and_interpret(self.SOURCE)
        result = interp.execute("my::buildGreeting", ["Alice", "Smith"])
        assert result == "Hello, Alice Smith!"


class TestPropertyAccessE2E:
    """End-to-end tests for class property access."""

    SOURCE = """
    Class my::Person
    {
        firstName: String[1];
        lastName: String[1];
        age: Integer[1];
    }

    function my::fullName(p: my::Person[1]): String[1]
    {
        $p.firstName + ' ' + $p.lastName
    }

    function my::isAdult(p: my::Person[1]): Boolean[1]
    {
        $p.age >= 18
    }
    """

    def test_full_name(self):
        _, interp = _compile_and_interpret(self.SOURCE)
        person = interp.create_instance(
            "my::Person",
            {
                "firstName": "Bob",
                "lastName": "Jones",
                "age": 25,
            },
        )
        assert interp.execute("my::fullName", [person]) == "Bob Jones"

    def test_is_adult_true(self):
        _, interp = _compile_and_interpret(self.SOURCE)
        person = interp.create_instance(
            "my::Person",
            {
                "firstName": "Alice",
                "lastName": "Smith",
                "age": 30,
            },
        )
        assert interp.execute("my::isAdult", [person]) is True

    def test_is_adult_false(self):
        _, interp = _compile_and_interpret(self.SOURCE)
        person = interp.create_instance(
            "my::Person",
            {
                "firstName": "Child",
                "lastName": "Doe",
                "age": 10,
            },
        )
        assert interp.execute("my::isAdult", [person]) is False


class TestLetWithIfE2E:
    """End-to-end test combining let bindings with if expressions."""

    SOURCE = """
    function my::describe(age: Integer[1]): String[1]
    {
        let category = if($age >= 18, | 'adult', | 'minor');
        'You are a ' + $category
    }
    """

    def test_describe_adult(self):
        _, interp = _compile_and_interpret(self.SOURCE)
        assert interp.execute("my::describe", [21]) == "You are a adult"

    def test_describe_minor(self):
        _, interp = _compile_and_interpret(self.SOURCE)
        assert interp.execute("my::describe", [15]) == "You are a minor"


class TestComplexFunctionE2E:
    """End-to-end test with class, multiple lets, if, and string building."""

    SOURCE = """
    Class my::Employee
    {
        name: String[1];
        salary: Integer[1];
    }

    function my::evaluateEmployee(e: my::Employee[1]): String[1]
    {
        let name = $e.name;
        let salary = $e.salary;
        let level = if($salary > 100000, | 'senior', | 'junior');
        $name + ' is ' + $level
    }
    """

    def test_senior_employee(self):
        _, interp = _compile_and_interpret(self.SOURCE)
        emp = interp.create_instance("my::Employee", {"name": "Alice", "salary": 150000})
        assert interp.execute("my::evaluateEmployee", [emp]) == "Alice is senior"

    def test_junior_employee(self):
        _, interp = _compile_and_interpret(self.SOURCE)
        emp = interp.create_instance("my::Employee", {"name": "Bob", "salary": 50000})
        assert interp.execute("my::evaluateEmployee", [emp]) == "Bob is junior"


class TestFunctionCallingFunction:
    """End-to-end test: one function calling another."""

    SOURCE = """
    function my::double(n: Integer[1]): Integer[1]
    {
        $n * 2
    }

    function my::quadruple(n: Integer[1]): Integer[1]
    {
        my::double(my::double($n))
    }
    """

    def test_quadruple(self):
        _, interp = _compile_and_interpret(self.SOURCE)
        assert interp.execute("my::quadruple", [3]) == 12


class TestArithmeticSequenceE2E:
    """End-to-end test for arithmetic with let bindings."""

    SOURCE = """
    function my::sumOfSquares(a: Integer[1], b: Integer[1]): Integer[1]
    {
        let a2 = $a * $a;
        let b2 = $b * $b;
        $a2 + $b2
    }
    """

    def test_sum_of_squares(self):
        _, interp = _compile_and_interpret(self.SOURCE)
        assert interp.execute("my::sumOfSquares", [3, 4]) == 25
