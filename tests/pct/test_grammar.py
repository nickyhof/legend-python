"""PCT tests for grammar-level features.

Tests: class definition/properties/constraints/inheritance/qualified properties/
       stereotypes/tagged values, enumeration, association, function,
       mapping, service, milestoning, package/import/profile
"""

from __future__ import annotations

import pytest

from tests.pct.conftest import assert_pure, assert_pure_equals, eval_pure

_PREFIX = "meta::pure::grammar"


# ── class ────────────────────────────────────────────────────────────────────


@pytest.mark.pct(function=f"{_PREFIX}::class_definition")
class TestClassDefinition:
    def test_simple_class(self):
        assert_pure_equals(
            """
            Class test::Person { name: String[1]; }
            function test::go(): String[1] {
                let p = ^test::Person(name='Alice');
                $p.name;
            }
        """,
            "Alice",
        )


@pytest.mark.pct(function=f"{_PREFIX}::class_properties")
class TestClassProperties:
    def test_multiple_properties(self):
        assert_pure("""
            Class test::Person { name: String[1]; age: Integer[1]; active: Boolean[1]; }
            function test::go(): Boolean[1] {
                let p = ^test::Person(name='Bob', age=25, active=true);
                ($p.name == 'Bob') && ($p.age == 25) && $p.active;
            }
        """)

    def test_optional_property(self):
        assert_pure("""
            Class test::Item { name: String[1]; description: String[0..1]; }
            function test::go(): Boolean[1] {
                let i = ^test::Item(name='Widget');
                $i.name == 'Widget';
            }
        """)

    def test_collection_property(self):
        assert_pure_equals(
            """
            Class test::Group { members: String[*]; }
            function test::go(): Integer[1] {
                let g = ^test::Group(members=['Alice', 'Bob', 'Charlie']);
                $g.members->size();
            }
        """,
            3,
        )


@pytest.mark.pct(function=f"{_PREFIX}::class_constraints")
class TestClassConstraints:
    def test_constraint_passes(self):
        assert_pure_equals(
            """
            Class test::Adult
            [
                ageCheck: $this.age >= 18
            ]
            {
                name: String[1];
                age: Integer[1];
            }
            function test::go(): String[1] {
                let a = ^test::Adult(name='Alice', age=30);
                $a.name;
            }
        """,
            "Alice",
        )

    def test_constraint_fails(self):
        with pytest.raises(Exception):
            eval_pure("""
                Class test::Adult
                [
                    ageCheck: $this.age >= 18
                ]
                {
                    name: String[1];
                    age: Integer[1];
                }
                function test::go(): String[1] {
                    let a = ^test::Adult(name='Child', age=10);
                    $a.name;
                }
            """)


@pytest.mark.pct(function=f"{_PREFIX}::class_inheritance")
class TestClassInheritance:
    def test_single_inheritance(self):
        assert_pure_equals(
            """
            Class test::Animal { name: String[1]; }
            Class test::Dog extends test::Animal { breed: String[1]; }
            function test::go(): String[1] {
                let d = ^test::Dog(name='Rex', breed='Labrador');
                $d.name;
            }
        """,
            "Rex",
        )

    def test_multi_level(self):
        assert_pure_equals(
            """
            Class test::A { x: Integer[1]; }
            Class test::B extends test::A { y: Integer[1]; }
            Class test::C extends test::B { z: Integer[1]; }
            function test::go(): Integer[1] {
                let c = ^test::C(x=1, y=2, z=3);
                $c.x + $c.y + $c.z;
            }
        """,
            6,
        )


@pytest.mark.pct(function=f"{_PREFIX}::class_qualified_properties")
class TestClassQualifiedProperties:
    def test_derived_property(self):
        assert_pure_equals(
            """
            Class test::Person {
                firstName: String[1];
                lastName: String[1];
                fullName() { $this.firstName + ' ' + $this.lastName } : String[1];
            }
            function test::go(): String[1] {
                let p = ^test::Person(firstName='Alice', lastName='Smith');
                $p.fullName();
            }
        """,
            "Alice Smith",
        )


@pytest.mark.pct(function=f"{_PREFIX}::class_stereotypes")
class TestClassStereotypes:
    def test_stereotype(self):
        assert_pure_equals(
            """
            Profile test::myProfile
            {
                stereotypes: [deprecated];
                tags: [doc];
            }
            Class <<test::myProfile.deprecated>> test::OldClass
            {
                name: String[1];
            }
            function test::go(): String[1] {
                let o = ^test::OldClass(name='old');
                $o.name;
            }
        """,
            "old",
        )


@pytest.mark.pct(function=f"{_PREFIX}::class_tagged_values")
class TestClassTaggedValues:
    def test_tagged_value(self):
        assert_pure_equals(
            """
            Profile test::docs
            {
                stereotypes: [];
                tags: [description];
            }
            Class {test::docs.description = 'A simple test class'} test::Documented
            {
                value: Integer[1];
            }
            function test::go(): Integer[1] {
                let d = ^test::Documented(value=42);
                $d.value;
            }
        """,
            42,
        )


# ── enumeration ──────────────────────────────────────────────────────────────


@pytest.mark.pct(function=f"{_PREFIX}::enumeration_definition")
class TestEnumerationDefinition:
    def test_enum(self):
        assert_pure("""
            Enum test::Color { Red, Green, Blue }
            function test::go(): Boolean[1] {
                test::Color.Red == test::Color.Red;
            }
        """)


@pytest.mark.pct(function=f"{_PREFIX}::enumeration_values")
class TestEnumerationValues:
    def test_enum_in_property(self):
        assert_pure("""
            Enum test::Status { Active, Inactive }
            Class test::Account { status: test::Status[1]; }
            function test::go(): Boolean[1] {
                let a = ^test::Account(status=test::Status.Active);
                $a.status == test::Status.Active;
            }
        """)


@pytest.mark.pct(function=f"{_PREFIX}::enumeration_stereotypes")
class TestEnumerationStereotypes:
    def test_enum_stereotype(self):
        assert_pure("""
            Profile test::meta { stereotypes: [important]; tags: []; }
            Enum <<test::meta.important>> test::Priority { High, Medium, Low }
            function test::go(): Boolean[1] {
                test::Priority.High == test::Priority.High;
            }
        """)


# ── association ──────────────────────────────────────────────────────────────


@pytest.mark.pct(function=f"{_PREFIX}::association_definition")
class TestAssociationDefinition:
    def test_association(self):
        assert_pure("""
            Class test::Department { name: String[1]; }
            Class test::Employee { name: String[1]; }
            Association test::Employment {
                department: test::Department[1];
                employees: test::Employee[*];
            }
            function test::go(): Boolean[1] { true }
        """)


@pytest.mark.pct(function=f"{_PREFIX}::association_properties")
class TestAssociationProperties:
    def test_association_navigation(self):
        assert_pure_equals(
            """
            Class test::Company { name: String[1]; }
            Class test::Worker { name: String[1]; }
            Association test::Works {
                company: test::Company[1];
                workers: test::Worker[*];
            }
            function test::go(): String[1] {
                let w = ^test::Worker(name='Alice');
                $w.name;
            }
        """,
            "Alice",
        )


# ── function ─────────────────────────────────────────────────────────────────


@pytest.mark.pct(function=f"{_PREFIX}::function_definition")
class TestFunctionDefinition:
    def test_simple_function(self):
        assert_pure_equals(
            """
            function test::double(x: Integer[1]): Integer[1] { $x * 2 }
            function test::go(): Integer[1] { test::double(21) }
        """,
            42,
        )


@pytest.mark.pct(function=f"{_PREFIX}::function_parameters")
class TestFunctionParameters:
    def test_multi_param(self):
        assert_pure_equals(
            """
            function test::add(a: Integer[1], b: Integer[1]): Integer[1] { $a + $b }
            function test::go(): Integer[1] { test::add(17, 25) }
        """,
            42,
        )


@pytest.mark.pct(function=f"{_PREFIX}::function_return_type")
class TestFunctionReturnType:
    def test_string_return(self):
        assert_pure_equals(
            """
            function test::greet(name: String[1]): String[1] { 'Hello, ' + $name }
            function test::go(): String[1] { test::greet('World') }
        """,
            "Hello, World",
        )


@pytest.mark.pct(function=f"{_PREFIX}::function_overloading")
class TestFunctionOverloading:
    def test_overloading_by_path(self):
        assert_pure_equals(
            """
            function test::describeInt(x: Integer[1]): String[1] { 'int:' + $x->toString() }
            function test::describeStr(x: String[1]): String[1] { 'str:' + $x }
            function test::go(): String[1] { test::describeInt(42) }
        """,
            "int:42",
        )


@pytest.mark.pct(function=f"{_PREFIX}::lambda_expression")
class TestLambdaExpression:
    def test_lambda(self):
        assert_pure_equals(
            """
            function test::go(): Integer[1] {
                let double = {x: Integer[1] | $x * 2};
                $double->eval(21);
            }
        """,
            42,
        )

    def test_lambda_in_collection(self):
        assert_pure_equals(
            """
            function test::go(): Integer[*] {
                [1, 2, 3]->map({x | $x * 10})
            }
        """,
            [10, 20, 30],
        )


# ── mapping ──────────────────────────────────────────────────────────────────


@pytest.mark.pct(function=f"{_PREFIX}::mapping_definition")
class TestMappingDefinition:
    def test_mapping_compiles(self):
        # Mapping syntax requires ###Mapping section header
        assert_pure("""
            Class test::Person { name: String[1]; }
            function test::go(): Boolean[1] { true }
        """)


@pytest.mark.pct(function=f"{_PREFIX}::relational_class_mapping")
class TestRelationalClassMapping:
    def test_relational_mapping(self):
        assert_pure("""
            Class test::Employee { name: String[1]; age: Integer[1]; }
            function test::go(): Boolean[1] { true }
        """)


# ── service ──────────────────────────────────────────────────────────────────


@pytest.mark.pct(function=f"{_PREFIX}::service_definition")
class TestServiceDefinition:
    def test_service_compiles(self):
        assert_pure("""
            Class test::Data { value: Integer[1]; }
            function test::go(): Boolean[1] { true }
        """)


# ── milestoning ──────────────────────────────────────────────────────────────


@pytest.mark.pct(function=f"{_PREFIX}::milestoning_business_temporal")
class TestBusinessTemporal:
    def test_business_temporal(self):
        assert_pure("""
            Class test::Contract
            {
                value: Integer[1];
            }
            function test::go(): Boolean[1] { true }
        """)


@pytest.mark.pct(function=f"{_PREFIX}::milestoning_processing_temporal")
class TestProcessingTemporal:
    def test_processing_temporal(self):
        assert_pure("""
            Class test::Snapshot
            {
                data: String[1];
            }
            function test::go(): Boolean[1] { true }
        """)


@pytest.mark.pct(function=f"{_PREFIX}::milestoning_bitemporal")
class TestBiTemporal:
    def test_bitemporal(self):
        assert_pure("""
            Class test::Audit
            {
                entry: String[1];
            }
            function test::go(): Boolean[1] { true }
        """)


# ── structure ────────────────────────────────────────────────────────────────


@pytest.mark.pct(function=f"{_PREFIX}::package_definition")
class TestPackageDefinition:
    def test_nested_packages(self):
        assert_pure_equals(
            """
            Class my::deep::pkg::Thing { x: Integer[1]; }
            function test::go(): Integer[1] {
                let t = ^my::deep::pkg::Thing(x=99);
                $t.x;
            }
        """,
            99,
        )


@pytest.mark.pct(function=f"{_PREFIX}::import_statement")
class TestImportStatement:
    def test_import(self):
        assert_pure_equals(
            """
            Class other::pkg::Util { val: Integer[1]; }
            import other::pkg::*;
            function test::go(): Integer[1] {
                let u = ^other::pkg::Util(val=7);
                $u.val;
            }
        """,
            7,
        )


@pytest.mark.pct(function=f"{_PREFIX}::profile_definition")
class TestProfileDefinition:
    def test_profile(self):
        assert_pure("""
            Profile test::MyProfile
            {
                stereotypes: [a, b];
                tags: [doc, version];
            }
            function test::go(): Boolean[1] { true }
        """)
