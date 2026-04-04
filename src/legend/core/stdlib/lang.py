"""Pure native functions: meta::pure::functions::lang::*

Core language functions: let, if, match, cast, new, toOne, toOneMany.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any


def pure_if(condition: bool, then_fn: Callable[[], Any], else_fn: Callable[[], Any]) -> Any:
    """if(condition, | thenExpr, | elseExpr)"""
    if condition:
        return then_fn()
    return else_fn()


def pure_let(value: Any) -> Any:
    """let(name, value) — the executor handles the variable binding; this just returns the value."""
    return value


def pure_match(value: Any, functions: list[Callable[[Any], Any]]) -> Any:
    """match(value, [lambdas]) — tries each lambda; first one whose parameter type matches wins."""
    for fn in functions:
        try:
            return fn(value)
        except TypeError:
            continue
    raise ValueError(f"No matching function for value: {value}")


def pure_cast(value: Any, target_type: type) -> Any:
    """cast(value, @Type)"""
    if not isinstance(value, target_type):
        raise TypeError(f"Cannot cast {type(value).__name__} to {target_type.__name__}")
    return value


def pure_to_one(collection: Any) -> Any:
    """toOne(collection) — asserts exactly one element."""
    if isinstance(collection, list):
        if len(collection) != 1:
            raise ValueError(f"Expected exactly one element, got {len(collection)}")
        return collection[0]
    # Single value — already "one"
    return collection


def pure_to_one_many(collection: Any) -> list[Any]:
    """toOneMany(collection) — asserts at least one element."""
    if isinstance(collection, list):
        if len(collection) == 0:
            raise ValueError("Expected at least one element, got 0")
        return collection
    # Single value — wrap in list
    return [collection]


def pure_equal(a: Any, b: Any) -> bool:
    """equal(a, b) — structural equality."""
    return bool(a == b)


def pure_compare(a: Any, b: Any) -> int:
    """compare(a, b) — returns -1, 0, or 1."""
    if a < b:
        return -1
    if a > b:
        return 1
    return 0


def pure_is_empty_optional(value: Any) -> bool:
    """isEmpty for optional values — None or empty list."""
    if value is None:
        return True
    if isinstance(value, list):
        return len(value) == 0
    return False


def pure_is_not_empty_optional(value: Any) -> bool:
    """isNotEmpty for optional values."""
    return not pure_is_empty_optional(value)


def pure_evaluate(func: Any, *args: Any) -> Any:
    """Evaluate a function/lambda dynamically with arguments."""
    if callable(func):
        return func(*args)
    raise RuntimeError(f"evaluate: expected callable, got {type(func).__name__}")


def pure_raw_eval_property(instance: Any, property_name: str) -> Any:
    """Access a property value directly without constraint evaluation."""
    from legend.core.m4.core_instance import DynamicCoreInstance

    if isinstance(instance, DynamicCoreInstance):
        return instance.get_property_value(property_name)
    raise RuntimeError(f"rawEvalProperty: expected instance, got {type(instance).__name__}")


def pure_generic_type(value: Any) -> Any:
    """Get the GenericType of a runtime value."""
    from legend.core.m3.generic_types import GenericType
    from legend.core.m4.core_instance import DynamicCoreInstance

    if isinstance(value, DynamicCoreInstance):
        classifier = value.classifier
        return GenericType(raw_type=classifier)
    # Primitives
    from legend.core.m3.types import PrimitiveType

    _PY_TO_PURE = {int: "Integer", float: "Float", str: "String", bool: "Boolean"}
    type_name = _PY_TO_PURE.get(type(value))
    if type_name:
        return GenericType(raw_type=PrimitiveType(name=type_name))
    return GenericType()


def pure_generic_type_class(generic_type: Any) -> Any:
    """Get the raw type (Class) from a GenericType."""
    if hasattr(generic_type, "raw_type"):
        return generic_type.raw_type
    return None


def pure_type_of(value: Any) -> Any:
    """Return the Pure type of a value (same as meta::type)."""
    from legend.core.m3.types import EnumValue
    from legend.core.m4.core_instance import DynamicCoreInstance

    if isinstance(value, DynamicCoreInstance):
        return value.classifier
    if isinstance(value, EnumValue):
        return value.owner
    _PY_TO_PURE = {int: "Integer", float: "Float", str: "String", bool: "Boolean"}
    return _PY_TO_PURE.get(type(value), type(value).__name__)
