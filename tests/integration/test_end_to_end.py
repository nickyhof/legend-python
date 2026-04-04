"""End-to-end integration tests: Pure source text → parse → compile → interpret."""

from __future__ import annotations

from legend.compiler import PureCompiler
from legend.core.m3.packages import PackageableElement
from legend.interpreter.interpreter import PureInterpreter
from legend.language.parser import parse_pure


def _compile_source(source: str) -> PureCompiler:
    elements = [e for e in parse_pure(source) if isinstance(e, PackageableElement)]
    compiler = PureCompiler()
    compiler.compile(elements)
    return compiler


class TestHelloWorld:
    """The Hello World milestone from the plan."""

    SOURCE = """
    Class my::Person
    {
        firstName: String[1];
        lastName: String[1];
        age: Integer[1];
    }

    function my::greet(p: my::Person[1]): String[1]
    {
        'Hello, ' + $p.firstName + ' ' + $p.lastName
    }
    """

    def test_class_compiled(self):
        compiler = _compile_source(self.SOURCE)
        model = compiler.model
        person = model.get_class("my::Person")
        assert person.name == "Person"
        assert len(person.properties) == 3
        prop_names = [p.name for p in person.properties]
        assert prop_names == ["firstName", "lastName", "age"]

    def test_property_types_resolved(self):
        compiler = _compile_source(self.SOURCE)
        model = compiler.model
        person = model.get_class("my::Person")
        assert person.get_property("firstName").generic_type.raw_type is model.get_primitive_type("String")
        assert person.get_property("age").generic_type.raw_type is model.get_primitive_type("Integer")

    def test_function_compiled(self):
        compiler = _compile_source(self.SOURCE)
        model = compiler.model
        funcs = model.get_functions("my::greet")
        assert len(funcs) == 1
        assert funcs[0].name == "greet"

    def test_greet_execution(self):
        compiler = _compile_source(self.SOURCE)
        model = compiler.model
        interp = PureInterpreter(model)
        person = interp.create_instance(
            "my::Person",
            {
                "firstName": "Alice",
                "lastName": "Smith",
                "age": 30,
            },
        )
        result = interp.execute("my::greet", [person])
        assert result == "Hello, Alice Smith"


class TestArithmeticFunction:
    SOURCE = """
    function my::add(a: Integer[1], b: Integer[1]): Integer[1]
    {
        $a + $b
    }
    """

    def test_add(self):
        compiler = _compile_source(self.SOURCE)
        interp = PureInterpreter(compiler.model)
        assert interp.execute("my::add", [3, 4]) == 7

    def test_add_large(self):
        compiler = _compile_source(self.SOURCE)
        interp = PureInterpreter(compiler.model)
        assert interp.execute("my::add", [1000000, 2000000]) == 3000000


class TestMultipleClasses:
    SOURCE = """
    Class my::Address
    {
        street: String[1];
        city: String[1];
    }

    Class my::Person
    {
        name: String[1];
        age: Integer[1];
    }

    function my::describe(p: my::Person[1]): String[1]
    {
        $p.name + ' is ' + $p.age + ' years old'
    }
    """

    def test_both_classes_compiled(self):
        compiler = _compile_source(self.SOURCE)
        model = compiler.model
        assert model.get_class("my::Address") is not None
        assert model.get_class("my::Person") is not None

    def test_describe(self):
        compiler = _compile_source(self.SOURCE)
        interp = PureInterpreter(compiler.model)
        person = interp.create_instance("my::Person", {"name": "Bob", "age": 25})
        result = interp.execute("my::describe", [person])
        assert result == "Bob is 25 years old"


class TestEnumeration:
    SOURCE = """
    Enum my::Color
    {
        Red,
        Green,
        Blue
    }
    """

    def test_enum_compiled(self):
        compiler = _compile_source(self.SOURCE)
        model = compiler.model
        color = model.get_enumeration("my::Color")
        assert color.name == "Color"
        values = [v.name for v in color.values]
        assert values == ["Red", "Green", "Blue"]


class TestClassInheritance:
    SOURCE = """
    Class my::Animal
    {
        name: String[1];
    }

    Class my::Dog extends my::Animal
    {
        breed: String[1];
    }
    """

    def test_inheritance_linked(self):
        compiler = _compile_source(self.SOURCE)
        model = compiler.model
        dog = model.get_class("my::Dog")
        animal = model.get_class("my::Animal")
        assert dog.is_subtype_of(animal)
        assert not animal.is_subtype_of(dog)

    def test_inherited_properties(self):
        compiler = _compile_source(self.SOURCE)
        model = compiler.model
        dog = model.get_class("my::Dog")
        all_props = dog.all_properties()
        prop_names = [p.name for p in all_props]
        assert "breed" in prop_names
        assert "name" in prop_names


class TestAssociation:
    SOURCE = """
    Class my::Person
    {
        name: String[1];
    }

    Class my::Address
    {
        street: String[1];
    }

    Association my::PersonAddress
    {
        person: my::Person[1];
        address: my::Address[*];
    }
    """

    def test_association_injects_properties(self):
        compiler = _compile_source(self.SOURCE)
        model = compiler.model
        person = model.get_class("my::Person")
        address = model.get_class("my::Address")

        person_prop_names = [p.name for p in person.properties]
        address_prop_names = [p.name for p in address.properties]

        # 'address' property should be injected into Person
        assert "address" in person_prop_names
        # 'person' property should be injected into Address
        assert "person" in address_prop_names


class TestStringOperations:
    SOURCE = """
    function my::shout(msg: String[1]): String[1]
    {
        $msg + '!!!'
    }
    """

    def test_string_concat(self):
        compiler = _compile_source(self.SOURCE)
        interp = PureInterpreter(compiler.model)
        assert interp.execute("my::shout", ["Hello"]) == "Hello!!!"


class TestComparisonFunction:
    SOURCE = """
    function my::isAdult(age: Integer[1]): Boolean[1]
    {
        $age >= 18
    }
    """

    def test_comparison(self):
        compiler = _compile_source(self.SOURCE)
        interp = PureInterpreter(compiler.model)
        assert interp.execute("my::isAdult", [21]) is True
        assert interp.execute("my::isAdult", [15]) is False
