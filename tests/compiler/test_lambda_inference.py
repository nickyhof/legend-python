"""Tests for lambda parameter type inference in collection operations."""

from __future__ import annotations

from legend.compiler.lambda_inference import infer_lambda_types
from legend.compiler.type_inference import TypeInferenceContext
from legend.core.m3.functions import FunctionType
from legend.core.m3.generic_types import GenericType
from legend.core.m3.graph import PureModel
from legend.core.m3.multiplicity import PURE_ONE, ZERO_MANY
from legend.core.m3.properties import Property
from legend.core.m3.types import Class, make_generic_type
from legend.core.m3.values import (
    FunctionExpression,
    InstanceValue,
    LambdaFunction,
    ValueSpecification,
    VariableExpression,
)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _model_with_person() -> tuple[PureModel, Class]:
    """Create a model with a Person class having name:String and age:Integer."""
    model = PureModel()
    person = Class(
        name="Person",
        properties=[
            Property(
                name="name",
                generic_type=make_generic_type(model.get_primitive_type("String")),
                multiplicity=PURE_ONE,
            ),
            Property(
                name="age",
                generic_type=make_generic_type(model.get_primitive_type("Integer")),
                multiplicity=PURE_ONE,
            ),
        ],
    )
    model.add_class(person)
    return model, person


def _make_collection_var(name: str, element_type: GenericType) -> VariableExpression:
    """Create a variable expression representing a collection of the given type."""
    return VariableExpression(
        name=name,
        generic_type=element_type,
        multiplicity=ZERO_MANY,
    )


def _make_lambda(
    param_name: str,
    body: list[ValueSpecification],
    param_type: GenericType | None = None,
) -> InstanceValue:
    """Create an InstanceValue wrapping a LambdaFunction."""
    param = VariableExpression(
        name=param_name,
        generic_type=param_type or GenericType(),
        multiplicity=PURE_ONE,
    )
    ft = FunctionType(
        parameters=[param],
        return_type=GenericType(),
        return_multiplicity=PURE_ONE,
    )
    lf = LambdaFunction(
        function_type=ft,
        expression_sequence=body,
    )
    return InstanceValue(
        generic_type=GenericType(),
        multiplicity=PURE_ONE,
        values=[lf],
    )


def _make_property_access(
    obj_expr: ValueSpecification,
    prop_name: str,
    result_type: GenericType | None = None,
) -> FunctionExpression:
    """Create a property access expression like $x.propName."""
    return FunctionExpression(
        function_name="property",
        parameter_values=[
            obj_expr,
            InstanceValue(
                generic_type=GenericType(),
                multiplicity=PURE_ONE,
                values=[prop_name],
            ),
        ],
        generic_type=result_type or GenericType(),
        multiplicity=PURE_ONE,
    )


def _make_collection_op(
    func_name: str,
    collection: ValueSpecification,
    lambda_iv: InstanceValue,
) -> FunctionExpression:
    """Create a FunctionExpression for collection->func(lambda)."""
    return FunctionExpression(
        function_name=func_name,
        parameter_values=[collection, lambda_iv],
        generic_type=GenericType(),
        multiplicity=ZERO_MANY,
    )


def _extract_lambda(iv: InstanceValue) -> LambdaFunction:
    """Extract the LambdaFunction from an InstanceValue."""
    for v in iv.values:
        if isinstance(v, LambdaFunction):
            return v
    raise ValueError("No LambdaFunction found")


# ---------------------------------------------------------------------------
# 1. filter on a typed collection infers parameter type
# ---------------------------------------------------------------------------


class TestFilterInference:
    def test_filter_infers_parameter_type(self):
        """$people->filter(p | $p.age > 25) should infer p as Person."""
        model, person = _model_with_person()
        person_gt = make_generic_type(person)

        people_var = _make_collection_var("people", person_gt)

        # Lambda body: placeholder (doesn't matter for param inference)
        body_expr = InstanceValue(
            generic_type=model.boolean_type(),
            multiplicity=PURE_ONE,
            values=[True],
        )
        lambda_iv = _make_lambda("p", [body_expr])
        filter_expr = _make_collection_op("filter", people_var, lambda_iv)

        infer_lambda_types([filter_expr], model)

        lf = _extract_lambda(lambda_iv)
        param = lf.function_type.parameters[0]
        assert param.generic_type.raw_type is person

    def test_filter_return_type_is_element_type(self):
        """filter should infer its return type as the element type."""
        model, person = _model_with_person()
        person_gt = make_generic_type(person)

        people_var = _make_collection_var("people", person_gt)
        body_expr = InstanceValue(
            generic_type=model.boolean_type(),
            multiplicity=PURE_ONE,
            values=[True],
        )
        lambda_iv = _make_lambda("p", [body_expr])
        filter_expr = _make_collection_op("filter", people_var, lambda_iv)

        infer_lambda_types([filter_expr], model)

        assert filter_expr.generic_type.raw_type is person


# ---------------------------------------------------------------------------
# 2. map infers both parameter and return types
# ---------------------------------------------------------------------------


class TestMapInference:
    def test_map_infers_parameter_type(self):
        """$people->map(p | $p.name) should infer p as Person."""
        model, person = _model_with_person()
        person_gt = make_generic_type(person)

        people_var = _make_collection_var("people", person_gt)

        # Lambda body: $p.name -> property access returning String
        p_var = VariableExpression(
            name="p",
            generic_type=GenericType(),
            multiplicity=PURE_ONE,
        )
        prop_access = _make_property_access(
            p_var,
            "name",
            model.string_type(),
        )
        lambda_iv = _make_lambda("p", [prop_access])
        map_expr = _make_collection_op("map", people_var, lambda_iv)

        infer_lambda_types([map_expr], model)

        lf = _extract_lambda(lambda_iv)
        param = lf.function_type.parameters[0]
        assert param.generic_type.raw_type is person

    def test_map_infers_return_type_from_body(self):
        """$people->map(p | $p.name) should set map return type to String."""
        model, person = _model_with_person()
        person_gt = make_generic_type(person)

        people_var = _make_collection_var("people", person_gt)

        # Lambda body returns a String-typed expression
        body_expr = InstanceValue(
            generic_type=model.string_type(),
            multiplicity=PURE_ONE,
            values=["hello"],
        )
        lambda_iv = _make_lambda("p", [body_expr])
        map_expr = _make_collection_op("map", people_var, lambda_iv)

        infer_lambda_types([map_expr], model)

        assert map_expr.generic_type.raw_type is model.get_primitive_type("String")

    def test_map_infers_return_type_from_property_access(self):
        """$people->map(p | $p.age) should set return type to Integer."""
        model, person = _model_with_person()
        person_gt = make_generic_type(person)

        people_var = _make_collection_var("people", person_gt)

        # Lambda body: property access on a Person-typed param
        p_var = VariableExpression(
            name="p",
            generic_type=person_gt,  # already typed
            multiplicity=PURE_ONE,
        )
        prop_access = _make_property_access(p_var, "age")
        lambda_iv = _make_lambda("p", [prop_access])
        map_expr = _make_collection_op("map", people_var, lambda_iv)

        infer_lambda_types([map_expr], model)

        # The property access type should be inferred from Person.age
        assert map_expr.generic_type.raw_type is model.get_primitive_type("Integer")


# ---------------------------------------------------------------------------
# 3. Nested operations (filter then map)
# ---------------------------------------------------------------------------


class TestNestedOperations:
    def test_filter_then_map(self):
        """$people->filter(p | true)->map(p | $p.name) should type both lambdas."""
        model, person = _model_with_person()
        person_gt = make_generic_type(person)

        people_var = _make_collection_var("people", person_gt)

        # filter lambda
        filter_body = InstanceValue(
            generic_type=model.boolean_type(),
            multiplicity=PURE_ONE,
            values=[True],
        )
        filter_lambda_iv = _make_lambda("p", [filter_body])
        filter_expr = _make_collection_op("filter", people_var, filter_lambda_iv)

        # map lambda applied to the result of filter
        map_body = InstanceValue(
            generic_type=model.string_type(),
            multiplicity=PURE_ONE,
            values=["name"],
        )
        map_lambda_iv = _make_lambda("p", [map_body])
        map_expr = _make_collection_op("map", filter_expr, map_lambda_iv)

        infer_lambda_types([map_expr], model)

        # filter's lambda param should be Person
        filter_lf = _extract_lambda(filter_lambda_iv)
        assert filter_lf.function_type.parameters[0].generic_type.raw_type is person

        # map's lambda param should also be Person (filter returns Person)
        map_lf = _extract_lambda(map_lambda_iv)
        assert map_lf.function_type.parameters[0].generic_type.raw_type is person

        # map's return type should be String (from body)
        assert map_expr.generic_type.raw_type is model.get_primitive_type("String")


# ---------------------------------------------------------------------------
# 4. Lambda with explicit type annotation is not overridden
# ---------------------------------------------------------------------------


class TestExplicitTypeNotOverridden:
    def test_explicit_type_preserved(self):
        """If the lambda param has an explicit type, it should not be changed."""
        model, person = _model_with_person()
        person_gt = make_generic_type(person)
        string_gt = model.string_type()

        people_var = _make_collection_var("people", person_gt)

        # Lambda with explicit String type on param (wrong, but explicit)
        body_expr = InstanceValue(
            generic_type=model.boolean_type(),
            multiplicity=PURE_ONE,
            values=[True],
        )
        lambda_iv = _make_lambda("p", [body_expr], param_type=string_gt)
        filter_expr = _make_collection_op("filter", people_var, lambda_iv)

        infer_lambda_types([filter_expr], model)

        lf = _extract_lambda(lambda_iv)
        param = lf.function_type.parameters[0]
        # Should still be String, not Person
        assert param.generic_type.raw_type is model.get_primitive_type("String")


# ---------------------------------------------------------------------------
# 5. exists and forAll infer parameter type
# ---------------------------------------------------------------------------


class TestPredicateOps:
    def test_exists_infers_parameter_type(self):
        model, person = _model_with_person()
        person_gt = make_generic_type(person)

        people_var = _make_collection_var("people", person_gt)
        body = InstanceValue(
            generic_type=model.boolean_type(),
            multiplicity=PURE_ONE,
            values=[True],
        )
        lambda_iv = _make_lambda("p", [body])
        exists_expr = _make_collection_op("exists", people_var, lambda_iv)

        infer_lambda_types([exists_expr], model)

        lf = _extract_lambda(lambda_iv)
        assert lf.function_type.parameters[0].generic_type.raw_type is person

    def test_forAll_infers_parameter_type(self):
        model, person = _model_with_person()
        person_gt = make_generic_type(person)

        people_var = _make_collection_var("people", person_gt)
        body = InstanceValue(
            generic_type=model.boolean_type(),
            multiplicity=PURE_ONE,
            values=[True],
        )
        lambda_iv = _make_lambda("p", [body])
        forall_expr = _make_collection_op("forAll", people_var, lambda_iv)

        infer_lambda_types([forall_expr], model)

        lf = _extract_lambda(lambda_iv)
        assert lf.function_type.parameters[0].generic_type.raw_type is person

    def test_exists_returns_boolean(self):
        model, person = _model_with_person()
        person_gt = make_generic_type(person)

        people_var = _make_collection_var("people", person_gt)
        body = InstanceValue(
            generic_type=model.boolean_type(),
            multiplicity=PURE_ONE,
            values=[True],
        )
        lambda_iv = _make_lambda("p", [body])
        exists_expr = _make_collection_op("exists", people_var, lambda_iv)

        infer_lambda_types([exists_expr], model)

        assert exists_expr.generic_type.raw_type is model.get_primitive_type("Boolean")

    def test_find_infers_parameter_type(self):
        model, person = _model_with_person()
        person_gt = make_generic_type(person)

        people_var = _make_collection_var("people", person_gt)
        body = InstanceValue(
            generic_type=model.boolean_type(),
            multiplicity=PURE_ONE,
            values=[True],
        )
        lambda_iv = _make_lambda("p", [body])
        find_expr = _make_collection_op("find", people_var, lambda_iv)

        infer_lambda_types([find_expr], model)

        lf = _extract_lambda(lambda_iv)
        assert lf.function_type.parameters[0].generic_type.raw_type is person
        # find returns element type
        assert find_expr.generic_type.raw_type is person


# ---------------------------------------------------------------------------
# 6. TypeInferenceContext.infer_lambda_parameter_types
# ---------------------------------------------------------------------------


class TestTypeInferenceContextLambdaMethod:
    def test_infers_untyped_params(self):
        model = PureModel()
        string_gt = model.string_type()
        int_gt = model.integer_type()

        param1 = VariableExpression(
            name="x",
            generic_type=GenericType(),
            multiplicity=PURE_ONE,
        )
        param2 = VariableExpression(
            name="y",
            generic_type=GenericType(),
            multiplicity=PURE_ONE,
        )
        ft = FunctionType(parameters=[param1, param2])
        lf = LambdaFunction(function_type=ft, expression_sequence=[])

        ctx = TypeInferenceContext()
        ctx.infer_lambda_parameter_types(lf, [string_gt, int_gt])

        assert param1.generic_type.raw_type is model.get_primitive_type("String")
        assert param2.generic_type.raw_type is model.get_primitive_type("Integer")

    def test_does_not_override_explicit_type(self):
        model = PureModel()
        string_gt = model.string_type()
        int_gt = model.integer_type()

        # param1 already has a type
        param1 = VariableExpression(
            name="x",
            generic_type=string_gt,
            multiplicity=PURE_ONE,
        )
        ft = FunctionType(parameters=[param1])
        lf = LambdaFunction(function_type=ft, expression_sequence=[])

        ctx = TypeInferenceContext()
        ctx.infer_lambda_parameter_types(lf, [int_gt])

        # Should still be String
        assert param1.generic_type.raw_type is model.get_primitive_type("String")

    def test_handles_no_function_type(self):
        """Lambda with no function_type should not crash."""
        lf = LambdaFunction(function_type=None, expression_sequence=[])

        ctx = TypeInferenceContext()
        ctx.infer_lambda_parameter_types(lf, [GenericType()])
        # No assertion needed - just shouldn't raise

    def test_handles_more_types_than_params(self):
        model = PureModel()
        string_gt = model.string_type()
        int_gt = model.integer_type()

        param = VariableExpression(
            name="x",
            generic_type=GenericType(),
            multiplicity=PURE_ONE,
        )
        ft = FunctionType(parameters=[param])
        lf = LambdaFunction(function_type=ft, expression_sequence=[])

        ctx = TypeInferenceContext()
        ctx.infer_lambda_parameter_types(lf, [string_gt, int_gt])

        assert param.generic_type.raw_type is model.get_primitive_type("String")


# ---------------------------------------------------------------------------
# 7. Qualified function names
# ---------------------------------------------------------------------------


class TestQualifiedNames:
    def test_qualified_filter_name(self):
        """meta::pure::functions::collection::filter should also work."""
        model, person = _model_with_person()
        person_gt = make_generic_type(person)

        people_var = _make_collection_var("people", person_gt)
        body = InstanceValue(
            generic_type=model.boolean_type(),
            multiplicity=PURE_ONE,
            values=[True],
        )
        lambda_iv = _make_lambda("p", [body])
        filter_expr = _make_collection_op(
            "meta::pure::functions::collection::filter",
            people_var,
            lambda_iv,
        )

        infer_lambda_types([filter_expr], model)

        lf = _extract_lambda(lambda_iv)
        assert lf.function_type.parameters[0].generic_type.raw_type is person


# ---------------------------------------------------------------------------
# 8. Primitive collection element types
# ---------------------------------------------------------------------------


class TestPrimitiveCollections:
    def test_filter_on_integer_collection(self):
        model = PureModel()
        int_gt = model.integer_type()

        nums_var = _make_collection_var("nums", int_gt)
        body = InstanceValue(
            generic_type=model.boolean_type(),
            multiplicity=PURE_ONE,
            values=[True],
        )
        lambda_iv = _make_lambda("n", [body])
        filter_expr = _make_collection_op("filter", nums_var, lambda_iv)

        infer_lambda_types([filter_expr], model)

        lf = _extract_lambda(lambda_iv)
        assert lf.function_type.parameters[0].generic_type.raw_type is model.get_primitive_type("Integer")

    def test_map_on_string_collection(self):
        model = PureModel()
        string_gt = model.string_type()

        strs_var = _make_collection_var("strs", string_gt)
        body = InstanceValue(
            generic_type=model.integer_type(),
            multiplicity=PURE_ONE,
            values=[42],
        )
        lambda_iv = _make_lambda("s", [body])
        map_expr = _make_collection_op("map", strs_var, lambda_iv)

        infer_lambda_types([map_expr], model)

        lf = _extract_lambda(lambda_iv)
        assert lf.function_type.parameters[0].generic_type.raw_type is model.get_primitive_type("String")
        assert map_expr.generic_type.raw_type is model.get_primitive_type("Integer")
