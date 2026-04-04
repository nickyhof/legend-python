"""Pass 3: Validate the compiled model for consistency."""

from __future__ import annotations

from legend.compiler.errors import PureCompilationError
from legend.core.m3.generic_types import GenericType
from legend.core.m3.graph import PureModel
from legend.core.m3.mapping import Mapping, RelationalClassMapping
from legend.core.m3.packages import PackageableElement
from legend.core.m3.service import PureMultiExecution, PureSingleExecution, Service
from legend.core.m3.types import Class, Enumeration
from legend.language.unresolved import UnresolvedGenericType


def validate(
    elements: list[PackageableElement],
    model: PureModel,
) -> list[PureCompilationError]:
    """Validate the model after post-processing. Returns a list of errors."""
    errors: list[PureCompilationError] = []

    for element in elements:
        if isinstance(element, Class):
            errors.extend(_validate_class(element))
        elif isinstance(element, Enumeration):
            errors.extend(_validate_enumeration(element))
        elif isinstance(element, Mapping):
            errors.extend(_validate_mapping(element))
        elif isinstance(element, Service):
            errors.extend(_validate_service(element))

    return errors


def _has_unresolved(gt: GenericType) -> bool:
    """Check if a GenericType or any of its type arguments is unresolved."""
    if isinstance(gt, UnresolvedGenericType):
        return True
    return any(_has_unresolved(arg) for arg in gt.type_arguments)


def _validate_class(cls: Class) -> list[PureCompilationError]:
    """Validate a class after compilation."""
    errors: list[PureCompilationError] = []

    # Check for unresolved generalizations
    for gen in cls.generalizations:
        if _has_unresolved(gen.general):
            errors.append(
                PureCompilationError(
                    f"Unresolved supertype in class '{cls.path}'",
                    source_information=cls.source_information,
                )
            )

    # Check properties have valid (resolved) types and no duplicates
    seen_names: set[str] = set()
    for prop in cls.properties:
        if prop.name in seen_names:
            errors.append(
                PureCompilationError(
                    f"Duplicate property '{prop.name}' in class '{cls.path}'",
                    source_information=prop.source_information,
                )
            )
        seen_names.add(prop.name)

        if _has_unresolved(prop.generic_type):
            errors.append(
                PureCompilationError(
                    f"Unresolved type for property '{prop.name}' in class '{cls.path}'",
                    source_information=prop.source_information,
                )
            )
        elif prop.generic_type.raw_type is None and prop.generic_type.type_parameter is None:
            errors.append(
                PureCompilationError(
                    f"Property '{prop.name}' in class '{cls.path}' has no type",
                    source_information=prop.source_information,
                )
            )

    return errors


def _validate_enumeration(enum: Enumeration) -> list[PureCompilationError]:
    """Validate an enumeration after compilation."""
    errors: list[PureCompilationError] = []

    # Check for duplicate enum values
    seen_names: set[str] = set()
    for val in enum.values:
        if val.name in seen_names:
            errors.append(
                PureCompilationError(
                    f"Duplicate value '{val.name}' in enumeration '{enum.path}'",
                    source_information=enum.source_information,
                )
            )
        seen_names.add(val.name)

    return errors


def _validate_mapping(mapping: Mapping) -> list[PureCompilationError]:
    """Validate a mapping after compilation."""
    errors: list[PureCompilationError] = []

    for cm in mapping.class_mappings:
        # Check target class is resolved
        if _has_unresolved(cm.target_class):
            errors.append(
                PureCompilationError(
                    f"Unresolved target class in mapping '{mapping.path}'",
                    source_information=cm.source_information or mapping.source_information,
                )
            )

        # Check relational mappings have a table name
        if isinstance(cm, RelationalClassMapping):
            if not cm.table_name:
                errors.append(
                    PureCompilationError(
                        f"Relational class mapping in '{mapping.path}' has no ~mainTable",
                        source_information=cm.source_information or mapping.source_information,
                    )
                )

    return errors


def _validate_service(service: Service) -> list[PureCompilationError]:
    """Validate a service after compilation."""
    errors: list[PureCompilationError] = []

    # Check that the service has an execution with a function path
    execution = service.execution
    if isinstance(execution, PureSingleExecution):
        if not execution.function_path:
            errors.append(
                PureCompilationError(
                    f"Service '{service.path}' has no function in its execution",
                    source_information=service.source_information,
                )
            )
    elif isinstance(execution, PureMultiExecution):
        if not execution.function_path:
            errors.append(
                PureCompilationError(
                    f"Service '{service.path}' has no function in its execution",
                    source_information=service.source_information,
                )
            )
        if not execution.execution_key:
            errors.append(
                PureCompilationError(
                    f"Service '{service.path}' multi-execution has no key",
                    source_information=service.source_information,
                )
            )

    # Check for unresolved parameter types
    for param in service.parameters:
        if _has_unresolved(param.type):
            errors.append(
                PureCompilationError(
                    f"Unresolved type for parameter '{param.name}' in service '{service.path}'",
                    source_information=service.source_information,
                )
            )

    return errors
