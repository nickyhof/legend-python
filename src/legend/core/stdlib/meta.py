"""Pure native functions: meta::pure::functions::meta::*

Metamodel introspection functions for runtime type/element access.
"""

from __future__ import annotations

from typing import Any


def pure_id(instance: Any) -> int:
    """Return a unique identifier for the instance."""
    return id(instance)


def pure_type(value: Any) -> Any:
    """Return the Pure type of a value."""
    from legend.core.m4.core_instance import DynamicCoreInstance

    if isinstance(value, DynamicCoreInstance):
        return value.classifier
    # For enum values, return the owner enumeration
    from legend.core.m3.types import EnumValue

    if isinstance(value, EnumValue):
        return value.owner
    # Return the Python type name as a string for primitives
    _PY_TO_PURE = {int: "Integer", float: "Float", str: "String", bool: "Boolean"}
    return _PY_TO_PURE.get(type(value), type(value).__name__)


def pure_instance_of(value: Any, type_name: str) -> bool:
    """Check if value is an instance of the named type."""
    from legend.core.m3.types import EnumValue
    from legend.core.m4.core_instance import DynamicCoreInstance

    _PURE_TYPE_TO_PYTHON: dict[str, type | tuple[type, ...]] = {
        "String": str,
        "Integer": int,
        "Float": float,
        "Decimal": float,
        "Boolean": bool,
        "Number": (int, float),
    }
    py_type = _PURE_TYPE_TO_PYTHON.get(type_name)
    if py_type is not None:
        return isinstance(value, py_type)
    if isinstance(value, DynamicCoreInstance):
        cls = value.classifier
        if hasattr(cls, "name") and cls.name == type_name:
            return True
        if hasattr(cls, "_full_path") and cls._full_path == type_name:
            return True
    if isinstance(value, EnumValue) and value.owner is not None:
        if value.owner.name == type_name or getattr(value.owner, "_full_path", "") == type_name:
            return True
    return False


def pure_can_resolve_service(model: Any, path: str) -> bool:
    """Check if a service can be resolved by path."""
    try:
        model.get_service(path)
        return True
    except KeyError:
        return False


def pure_enum_name(enum_value: Any) -> str:
    """Return the name of an enum value."""
    return enum_value.name


def pure_enum_values(model_or_enum: Any, enum_path: Any = None) -> list[Any]:
    """Return all values of an enumeration."""
    if enum_path is not None:
        # Called with (model, enum_path_string)
        enum = model_or_enum.get_enumeration(enum_path)
        return list(enum.values)
    # Called with (enumeration_object)
    return list(model_or_enum.values)


def pure_extract_enum_value(model_or_enum: Any, name_or_path: str, name: str | None = None) -> Any:
    """Extract an enum value by name."""
    if name is not None:
        # Called with (model, enum_path, value_name)
        enum = model_or_enum.get_enumeration(name_or_path)
        val = enum.get_value(name)
    else:
        val = model_or_enum.get_value(name_or_path)
    if val is None:
        raise ValueError("Enum value not found")
    return val


def pure_stereotype(element: Any) -> list[Any]:
    """Return the stereotypes of an element."""
    return list(getattr(element, "stereotypes", []))


def pure_tag(element: Any) -> list[Any]:
    """Return the tagged values of an element."""
    return list(getattr(element, "tagged_values", []))


def pure_profile(model: Any, path: str) -> Any:
    """Resolve a profile by path."""
    return model.get_profile(path)


def pure_element_to_path(element: Any) -> str:
    """Convert an element to its qualified path."""
    if hasattr(element, "_full_path"):
        return element._full_path
    if hasattr(element, "path"):
        return element.path
    if hasattr(element, "name"):
        return element.name
    return str(element)


def pure_path_to_element(model: Any, path: str) -> Any:
    """Resolve a path to a model element."""
    elem = model.get_element(path)
    if elem is None:
        raise KeyError(f"Element not found: {path}")
    return elem


def pure_function_return_type(func: Any) -> Any:
    """Get the return type of a function."""
    return func.function_type.return_type


def pure_function_return_multiplicity(func: Any) -> Any:
    """Get the return multiplicity of a function."""
    return func.function_type.return_multiplicity
