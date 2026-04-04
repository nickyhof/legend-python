"""Tests for generic type parameter support in the compiler."""

from __future__ import annotations

from legend.compiler.compiler import PureCompiler
from legend.compiler.type_inference import (
    TypeInferenceContext,
    resolve_generic_type_with_arguments,
)
from legend.core.m3.generic_types import GenericType, TypeParameter
from legend.core.m3.graph import PureModel
from legend.core.m3.multiplicity import PURE_ONE
from legend.core.m3.packages import PackageableElement
from legend.core.m3.properties import Property
from legend.core.m3.types import Class, make_generic_type
from legend.language.parser import parse_pure
from legend.language.unresolved import UnresolvedGenericType

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _compile(elements: list[PackageableElement]) -> PureModel:
    compiler = PureCompiler()
    return compiler.compile(elements)


def _compile_pure(source: str) -> PureModel:
    """Parse Pure source and compile it, filtering out non-elements."""
    parsed = parse_pure(source)
    elements = [e for e in parsed if isinstance(e, PackageableElement)]
    return _compile(elements)


# ---------------------------------------------------------------------------
# 1. Class with type parameters — programmatic construction
# ---------------------------------------------------------------------------


class TestClassWithTypeParameters:
    def test_class_has_type_parameters(self):
        tp_k = TypeParameter(name="K")
        tp_v = TypeParameter(name="V")

        cls = Class(
            name="Pair",
            type_parameters=[tp_k, tp_v],
            properties=[
                Property(
                    name="first",
                    generic_type=UnresolvedGenericType(type_path="K"),
                    multiplicity=PURE_ONE,
                ),
                Property(
                    name="second",
                    generic_type=UnresolvedGenericType(type_path="V"),
                    multiplicity=PURE_ONE,
                ),
            ],
        )

        model = _compile([cls])

        pair = model.get_class("Pair")
        assert len(pair.type_parameters) == 2
        assert pair.type_parameters[0].name == "K"
        assert pair.type_parameters[1].name == "V"

    def test_property_types_resolve_to_type_parameters(self):
        tp_k = TypeParameter(name="K")
        tp_v = TypeParameter(name="V")

        cls = Class(
            name="Pair",
            type_parameters=[tp_k, tp_v],
            properties=[
                Property(
                    name="first",
                    generic_type=UnresolvedGenericType(type_path="K"),
                    multiplicity=PURE_ONE,
                ),
                Property(
                    name="second",
                    generic_type=UnresolvedGenericType(type_path="V"),
                    multiplicity=PURE_ONE,
                ),
            ],
        )

        model = _compile([cls])

        pair = model.get_class("Pair")
        first_prop = pair.get_property("first")
        second_prop = pair.get_property("second")

        assert first_prop is not None
        assert first_prop.generic_type.type_parameter is tp_k
        assert first_prop.generic_type.raw_type is None

        assert second_prop is not None
        assert second_prop.generic_type.type_parameter is tp_v
        assert second_prop.generic_type.raw_type is None

    def test_mixed_type_param_and_concrete_properties(self):
        tp_t = TypeParameter(name="T")

        cls = Class(
            name="Container",
            type_parameters=[tp_t],
            properties=[
                Property(
                    name="value",
                    generic_type=UnresolvedGenericType(type_path="T"),
                    multiplicity=PURE_ONE,
                ),
                Property(
                    name="label",
                    generic_type=UnresolvedGenericType(type_path="String"),
                    multiplicity=PURE_ONE,
                ),
            ],
        )

        model = _compile([cls])

        container = model.get_class("Container")
        value_prop = container.get_property("value")
        label_prop = container.get_property("label")

        assert value_prop.generic_type.type_parameter is tp_t
        assert label_prop.generic_type.raw_type is model.get_primitive_type("String")

    def test_str_representation_of_type_parameter_property(self):
        tp_t = TypeParameter(name="T")

        cls = Class(
            name="Box",
            type_parameters=[tp_t],
            properties=[
                Property(
                    name="item",
                    generic_type=UnresolvedGenericType(type_path="T"),
                    multiplicity=PURE_ONE,
                ),
            ],
        )

        model = _compile([cls])

        box = model.get_class("Box")
        item_prop = box.get_property("item")
        assert str(item_prop.generic_type) == "T"


# ---------------------------------------------------------------------------
# 2. Parser support for type parameters in class definitions
# ---------------------------------------------------------------------------


class TestParserTypeParameters:
    def test_parse_class_with_single_type_param(self):
        source = """
        Class Box<T> {
            item: T[1];
        }
        """
        elements = parse_pure(source)
        cls = elements[0]
        assert isinstance(cls, Class)
        assert len(cls.type_parameters) == 1
        assert cls.type_parameters[0].name == "T"

    def test_parse_class_with_multiple_type_params(self):
        source = """
        Class Pair<K, V> {
            first: K[1];
            second: V[1];
        }
        """
        elements = parse_pure(source)
        cls = elements[0]
        assert isinstance(cls, Class)
        assert len(cls.type_parameters) == 2
        assert cls.type_parameters[0].name == "K"
        assert cls.type_parameters[1].name == "V"

    def test_parse_class_with_bounded_type_param(self):
        source = """
        Class NumberBox<T extends Number> {
            value: T[1];
        }
        """
        elements = parse_pure(source)
        cls = elements[0]
        assert isinstance(cls, Class)
        assert len(cls.type_parameters) == 1
        tp = cls.type_parameters[0]
        assert tp.name == "T"
        assert tp.upper_bound is not None
        assert isinstance(tp.upper_bound, UnresolvedGenericType)
        assert tp.upper_bound.type_path == "Number"

    def test_parse_type_arguments_in_property(self):
        source = """
        Class Container<T> {
            item: T[1];
        }
        Class Wrapper {
            box: Container<String>[1];
        }
        """
        elements = parse_pure(source)
        wrapper = elements[1]
        assert isinstance(wrapper, Class)
        box_prop_type = wrapper.properties[0].generic_type
        assert isinstance(box_prop_type, UnresolvedGenericType)
        assert box_prop_type.type_path == "Container"
        assert len(box_prop_type.type_arguments) == 1

    def test_parse_class_without_type_params_unchanged(self):
        source = """
        Class Simple {
            name: String[1];
        }
        """
        elements = parse_pure(source)
        cls = elements[0]
        assert isinstance(cls, Class)
        assert len(cls.type_parameters) == 0


# ---------------------------------------------------------------------------
# 3. Full compilation of generic classes from source
# ---------------------------------------------------------------------------


class TestCompileGenericClasses:
    def test_compile_pair_class(self):
        source = """
        Class Pair<K, V> {
            first: K[1];
            second: V[1];
        }
        """
        model = _compile_pure(source)

        pair = model.get_class("Pair")
        assert len(pair.type_parameters) == 2

        first_prop = pair.get_property("first")
        assert first_prop.generic_type.type_parameter is not None
        assert first_prop.generic_type.type_parameter.name == "K"

        second_prop = pair.get_property("second")
        assert second_prop.generic_type.type_parameter is not None
        assert second_prop.generic_type.type_parameter.name == "V"

    def test_compile_generic_with_concrete_property_reference(self):
        source = """
        Class Container<T> {
            item: T[1];
        }
        Class Wrapper {
            box: Container<String>[1];
        }
        """
        model = _compile_pure(source)

        wrapper = model.get_class("Wrapper")
        box_prop = wrapper.get_property("box")
        assert box_prop.generic_type.raw_type is model.get_class("Container")
        assert len(box_prop.generic_type.type_arguments) == 1
        assert box_prop.generic_type.type_arguments[0].raw_type is model.get_primitive_type("String")

    def test_compile_bounded_type_parameter(self):
        source = """
        Class NumberBox<T extends Number> {
            value: T[1];
        }
        """
        model = _compile_pure(source)

        nbox = model.get_class("NumberBox")
        assert len(nbox.type_parameters) == 1
        tp = nbox.type_parameters[0]
        assert tp.name == "T"
        assert tp.upper_bound is not None
        assert tp.upper_bound.raw_type is model.get_primitive_type("Number")


# ---------------------------------------------------------------------------
# 4. TypeInferenceContext — binding and resolution
# ---------------------------------------------------------------------------


class TestTypeInferenceContextBinding:
    def test_bind_and_resolve(self):
        model = PureModel()
        tp_t = TypeParameter(name="T")
        string_gt = make_generic_type(model.get_primitive_type("String"))

        ctx = TypeInferenceContext()
        ctx.bind(tp_t, string_gt)

        # A GenericType referencing the type parameter
        param_ref = GenericType(type_parameter=tp_t)
        resolved = ctx.resolve(param_ref)

        assert resolved.raw_type is model.get_primitive_type("String")

    def test_resolve_unbound_returns_same(self):
        tp_t = TypeParameter(name="T")
        param_ref = GenericType(type_parameter=tp_t)

        ctx = TypeInferenceContext()
        resolved = ctx.resolve(param_ref)

        assert resolved.type_parameter is tp_t
        assert resolved.raw_type is None

    def test_resolve_concrete_type_unchanged(self):
        model = PureModel()
        string_gt = make_generic_type(model.get_primitive_type("String"))

        ctx = TypeInferenceContext()
        resolved = ctx.resolve(string_gt)

        assert resolved.raw_type is model.get_primitive_type("String")

    def test_is_bound(self):
        model = PureModel()
        tp_t = TypeParameter(name="T")
        tp_u = TypeParameter(name="U")

        ctx = TypeInferenceContext()
        ctx.bind(tp_t, make_generic_type(model.get_primitive_type("String")))

        assert ctx.is_bound(tp_t) is True
        assert ctx.is_bound(tp_u) is False

    def test_bindings_property(self):
        model = PureModel()
        tp_t = TypeParameter(name="T")
        string_gt = make_generic_type(model.get_primitive_type("String"))

        ctx = TypeInferenceContext()
        ctx.bind(tp_t, string_gt)

        bindings = ctx.bindings
        assert "T" in bindings
        assert bindings["T"] is string_gt


# ---------------------------------------------------------------------------
# 5. TypeInferenceContext — resolution of nested type arguments
# ---------------------------------------------------------------------------


class TestTypeInferenceContextNestedResolution:
    def test_resolve_nested_type_arguments(self):
        model = PureModel()
        tp_t = TypeParameter(name="T")
        string_gt = make_generic_type(model.get_primitive_type("String"))
        int_type = model.get_primitive_type("Integer")

        # Simulate Pair<T, Integer> where T is bound to String
        pair_cls = Class(name="Pair", type_parameters=[tp_t])
        model.add_class(pair_cls)

        pair_gt = GenericType(
            raw_type=pair_cls,
            type_arguments=[
                GenericType(type_parameter=tp_t),
                make_generic_type(int_type),
            ],
        )

        ctx = TypeInferenceContext()
        ctx.bind(tp_t, string_gt)

        resolved = ctx.resolve(pair_gt)
        assert resolved.raw_type is pair_cls
        assert len(resolved.type_arguments) == 2
        assert resolved.type_arguments[0].raw_type is model.get_primitive_type("String")
        assert resolved.type_arguments[1].raw_type is int_type

    def test_resolve_deeply_nested(self):
        """Pair<List<T>, T> with T=String -> Pair<List<String>, String>"""
        model = PureModel()
        tp_t = TypeParameter(name="T")
        string_gt = make_generic_type(model.get_primitive_type("String"))

        list_cls = Class(name="List")
        pair_cls = Class(name="Pair")
        model.add_class(list_cls)
        model.add_class(pair_cls)

        # List<T>
        list_of_t = GenericType(
            raw_type=list_cls,
            type_arguments=[GenericType(type_parameter=tp_t)],
        )
        # Pair<List<T>, T>
        pair_gt = GenericType(
            raw_type=pair_cls,
            type_arguments=[list_of_t, GenericType(type_parameter=tp_t)],
        )

        ctx = TypeInferenceContext()
        ctx.bind(tp_t, string_gt)

        resolved = ctx.resolve(pair_gt)
        assert resolved.type_arguments[0].raw_type is list_cls
        assert resolved.type_arguments[0].type_arguments[0].raw_type is model.get_primitive_type("String")
        assert resolved.type_arguments[1].raw_type is model.get_primitive_type("String")


# ---------------------------------------------------------------------------
# 6. TypeInferenceContext — inference from usage
# ---------------------------------------------------------------------------


class TestTypeInferenceContextInference:
    def test_infer_single_param(self):
        """Infer T=String from matching formal T against actual String."""
        model = PureModel()
        tp_t = TypeParameter(name="T")
        string_gt = make_generic_type(model.get_primitive_type("String"))

        formal = GenericType(type_parameter=tp_t)

        ctx = TypeInferenceContext()
        assert ctx.infer(formal, string_gt) is True
        assert ctx.get_binding(tp_t) is string_gt

    def test_infer_from_nested_type_arguments(self):
        """Infer T=String from List<T> matched against List<String>."""
        model = PureModel()
        tp_t = TypeParameter(name="T")
        string_gt = make_generic_type(model.get_primitive_type("String"))

        list_cls = Class(name="List")
        model.add_class(list_cls)

        formal = GenericType(
            raw_type=list_cls,
            type_arguments=[GenericType(type_parameter=tp_t)],
        )
        actual = GenericType(
            raw_type=list_cls,
            type_arguments=[string_gt],
        )

        ctx = TypeInferenceContext()
        assert ctx.infer(formal, actual) is True
        assert ctx.get_binding(tp_t).raw_type is model.get_primitive_type("String")

    def test_infer_multiple_params(self):
        """Infer K=String, V=Integer from Pair<K,V> matched against Pair<String,Integer>."""
        model = PureModel()
        tp_k = TypeParameter(name="K")
        tp_v = TypeParameter(name="V")
        string_gt = make_generic_type(model.get_primitive_type("String"))
        int_gt = make_generic_type(model.get_primitive_type("Integer"))

        pair_cls = Class(name="Pair")
        model.add_class(pair_cls)

        formal = GenericType(
            raw_type=pair_cls,
            type_arguments=[
                GenericType(type_parameter=tp_k),
                GenericType(type_parameter=tp_v),
            ],
        )
        actual = GenericType(
            raw_type=pair_cls,
            type_arguments=[string_gt, int_gt],
        )

        ctx = TypeInferenceContext()
        assert ctx.infer(formal, actual) is True
        assert ctx.get_binding(tp_k).raw_type is model.get_primitive_type("String")
        assert ctx.get_binding(tp_v).raw_type is model.get_primitive_type("Integer")

    def test_infer_conflict_returns_false(self):
        """If T is already bound to String, matching T against Integer fails."""
        model = PureModel()
        tp_t = TypeParameter(name="T")
        string_gt = make_generic_type(model.get_primitive_type("String"))
        int_gt = make_generic_type(model.get_primitive_type("Integer"))

        ctx = TypeInferenceContext()
        ctx.bind(tp_t, string_gt)

        formal = GenericType(type_parameter=tp_t)
        assert ctx.infer(formal, int_gt) is False

    def test_infer_consistent_binding_succeeds(self):
        """If T is already bound to String, matching T against String succeeds."""
        model = PureModel()
        tp_t = TypeParameter(name="T")
        string_gt = make_generic_type(model.get_primitive_type("String"))

        ctx = TypeInferenceContext()
        ctx.bind(tp_t, string_gt)

        formal = GenericType(type_parameter=tp_t)
        assert ctx.infer(formal, string_gt) is True

    def test_infer_respects_upper_bound(self):
        """T extends Number: T=String should fail, T=Integer should succeed."""
        model = PureModel()
        number_gt = make_generic_type(model.get_primitive_type("Number"))
        tp_t = TypeParameter(name="T", upper_bound=number_gt)

        string_gt = make_generic_type(model.get_primitive_type("String"))
        int_gt = make_generic_type(model.get_primitive_type("Integer"))

        # String is not a subtype of Number
        ctx1 = TypeInferenceContext()
        formal = GenericType(type_parameter=tp_t)
        assert ctx1.infer(formal, string_gt) is False

        # Integer IS a subtype of Number
        ctx2 = TypeInferenceContext()
        assert ctx2.infer(formal, int_gt) is True
        assert ctx2.get_binding(tp_t).raw_type is model.get_primitive_type("Integer")

    def test_infer_type_mismatch_returns_false(self):
        """Matching List<T> against Set<String> fails (different raw types)."""
        model = PureModel()
        tp_t = TypeParameter(name="T")

        list_cls = Class(name="List")
        set_cls = Class(name="Set")
        model.add_class(list_cls)
        model.add_class(set_cls)

        formal = GenericType(
            raw_type=list_cls,
            type_arguments=[GenericType(type_parameter=tp_t)],
        )
        actual = GenericType(
            raw_type=set_cls,
            type_arguments=[make_generic_type(model.get_primitive_type("String"))],
        )

        ctx = TypeInferenceContext()
        assert ctx.infer(formal, actual) is False


# ---------------------------------------------------------------------------
# 7. resolve_generic_type_with_arguments helper
# ---------------------------------------------------------------------------


class TestResolveGenericTypeWithArguments:
    def test_basic(self):
        model = PureModel()
        tp_k = TypeParameter(name="K")
        tp_v = TypeParameter(name="V")

        string_gt = make_generic_type(model.get_primitive_type("String"))
        int_gt = make_generic_type(model.get_primitive_type("Integer"))

        pair_cls = Class(name="Pair", type_parameters=[tp_k, tp_v])
        model.add_class(pair_cls)

        pair_gt = GenericType(raw_type=pair_cls, type_arguments=[string_gt, int_gt])

        ctx = resolve_generic_type_with_arguments(pair_gt, [tp_k, tp_v], [string_gt, int_gt])

        # Resolve property type references
        k_ref = GenericType(type_parameter=tp_k)
        v_ref = GenericType(type_parameter=tp_v)

        assert ctx.resolve(k_ref).raw_type is model.get_primitive_type("String")
        assert ctx.resolve(v_ref).raw_type is model.get_primitive_type("Integer")


# ---------------------------------------------------------------------------
# 8. Instantiation with concrete types — end-to-end from source
# ---------------------------------------------------------------------------


class TestInstantiationWithConcreteTypes:
    def test_generic_class_with_concrete_type_arg(self):
        source = """
        Class Box<T> {
            item: T[1];
        }
        Class Usage {
            myBox: Box<String>[1];
        }
        """
        model = _compile_pure(source)

        usage = model.get_class("Usage")
        my_box_prop = usage.get_property("myBox")
        assert my_box_prop.generic_type.raw_type is model.get_class("Box")
        assert len(my_box_prop.generic_type.type_arguments) == 1
        assert my_box_prop.generic_type.type_arguments[0].raw_type is model.get_primitive_type("String")

    def test_generic_class_with_class_type_arg(self):
        source = """
        Class Item {
            name: String[1];
        }
        Class Box<T> {
            item: T[1];
        }
        Class Usage {
            myBox: Box<Item>[1];
        }
        """
        model = _compile_pure(source)

        usage = model.get_class("Usage")
        my_box_prop = usage.get_property("myBox")
        assert my_box_prop.generic_type.type_arguments[0].raw_type is model.get_class("Item")

    def test_nested_generic_type_arguments(self):
        source = """
        Class Box<T> {
            item: T[1];
        }
        Class Pair<K, V> {
            first: K[1];
            second: V[1];
        }
        Class Usage {
            nested: Pair<Box<String>, Integer>[1];
        }
        """
        model = _compile_pure(source)

        usage = model.get_class("Usage")
        nested_prop = usage.get_property("nested")
        pair_gt = nested_prop.generic_type

        assert pair_gt.raw_type is model.get_class("Pair")
        assert len(pair_gt.type_arguments) == 2

        # First arg: Box<String>
        box_arg = pair_gt.type_arguments[0]
        assert box_arg.raw_type is model.get_class("Box")
        assert len(box_arg.type_arguments) == 1
        assert box_arg.type_arguments[0].raw_type is model.get_primitive_type("String")

        # Second arg: Integer
        int_arg = pair_gt.type_arguments[1]
        assert int_arg.raw_type is model.get_primitive_type("Integer")


# ---------------------------------------------------------------------------
# 9. GenericType __str__ representation
# ---------------------------------------------------------------------------


class TestGenericTypeStr:
    def test_simple_type(self):
        model = PureModel()
        gt = make_generic_type(model.get_primitive_type("String"))
        assert str(gt) == "String"

    def test_type_with_arguments(self):
        model = PureModel()
        pair_cls = Class(name="Pair")
        model.add_class(pair_cls)

        gt = GenericType(
            raw_type=pair_cls,
            type_arguments=[
                make_generic_type(model.get_primitive_type("String")),
                make_generic_type(model.get_primitive_type("Integer")),
            ],
        )
        assert str(gt) == "Pair<String, Integer>"

    def test_type_parameter_reference(self):
        tp = TypeParameter(name="T")
        gt = GenericType(type_parameter=tp)
        assert str(gt) == "T"

    def test_unresolved(self):
        gt = GenericType()
        assert str(gt) == "<unresolved>"


# ---------------------------------------------------------------------------
# 10. Edge cases
# ---------------------------------------------------------------------------


class TestEdgeCases:
    def test_class_without_type_params_still_works(self):
        """Non-generic classes should compile normally."""
        source = """
        Class Simple {
            name: String[1];
            age: Integer[1];
        }
        """
        model = _compile_pure(source)

        simple = model.get_class("Simple")
        assert len(simple.type_parameters) == 0
        assert simple.get_property("name").generic_type.raw_type is model.get_primitive_type("String")

    def test_type_param_name_does_not_shadow_real_type(self):
        """A class type parameter named the same as a primitive should
        be resolved as the type parameter, not the primitive."""
        tp = TypeParameter(name="String")

        cls = Class(
            name="Weird",
            type_parameters=[tp],
            properties=[
                Property(
                    name="val",
                    generic_type=UnresolvedGenericType(type_path="String"),
                    multiplicity=PURE_ONE,
                ),
            ],
        )

        model = _compile([cls])
        weird = model.get_class("Weird")
        val_prop = weird.get_property("val")
        # Should resolve to the type parameter, not the primitive
        assert val_prop.generic_type.type_parameter is tp
        assert val_prop.generic_type.raw_type is None

    def test_multiple_generic_classes(self):
        source = """
        Class Box<T> {
            item: T[1];
        }
        Class Pair<K, V> {
            first: K[1];
            second: V[1];
        }
        """
        model = _compile_pure(source)

        box = model.get_class("Box")
        pair = model.get_class("Pair")

        assert len(box.type_parameters) == 1
        assert len(pair.type_parameters) == 2
        assert box.get_property("item").generic_type.type_parameter.name == "T"
        assert pair.get_property("first").generic_type.type_parameter.name == "K"
        assert pair.get_property("second").generic_type.type_parameter.name == "V"
