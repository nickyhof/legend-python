"""Pass 2: Resolve type references, link generalizations, process associations."""

from __future__ import annotations

from legend.compiler.errors import PureCompilationError
from legend.core.m3.associations import Association
from legend.core.m3.functions import ConcreteFunctionDefinition
from legend.core.m3.generic_types import Generalization, GenericType, TypeParameter
from legend.core.m3.graph import PureModel
from legend.core.m3.mapping import Mapping, RelationalClassMapping
from legend.core.m3.packages import PackageableElement
from legend.core.m3.properties import Property
from legend.core.m3.service import PureMultiExecution, PureSingleExecution, Service
from legend.core.m3.types import Class, Enumeration
from legend.core.m4.source_information import SourceInformation
from legend.language.unresolved import UnresolvedGenericType


def post_process(
    elements: list[PackageableElement],
    model: PureModel,
    import_map: dict[str, str] | None = None,
) -> list[PureCompilationError]:
    """Resolve all type references and link the model graph."""
    errors: list[PureCompilationError] = []
    imap = import_map or {}

    for element in elements:
        if isinstance(element, Class):
            errors.extend(_process_class(element, model, imap))
        elif isinstance(element, Enumeration):
            errors.extend(_process_enumeration(element, model, imap))
        elif isinstance(element, ConcreteFunctionDefinition):
            errors.extend(_process_function(element, model, imap))
        elif isinstance(element, Association):
            errors.extend(_process_association(element, model, imap))
        elif isinstance(element, Mapping):
            errors.extend(_process_mapping(element, model, imap))
        elif isinstance(element, Service):
            errors.extend(_process_service(element, model, imap))

    return errors


def _resolve_generic_type(
    gt: GenericType,
    model: PureModel,
    context: str,
    source_information: SourceInformation | None = None,
    type_params: dict[str, TypeParameter] | None = None,
    import_map: dict[str, str] | None = None,
) -> tuple[GenericType, list[PureCompilationError]]:
    """Resolve an UnresolvedGenericType, returning the resolved type and any errors.

    *type_params* maps type-parameter names (e.g. ``"T"``) to their
    :class:`TypeParameter` objects so that property types referencing a
    type variable can be resolved without hitting the model registry.

    *import_map* maps simple (unqualified) names to fully-qualified paths,
    populated from ``import`` statements.
    """
    errors: list[PureCompilationError] = []

    if isinstance(gt, UnresolvedGenericType):
        # Check if the type path refers to a type parameter
        if type_params and gt.type_path in type_params:
            tp = type_params[gt.type_path]
            resolved_gt = GenericType(type_parameter=tp)
            return resolved_gt, errors

        resolved_type = model.resolve_type(gt.type_path)

        # If not found and the name is unqualified, try the import map
        if resolved_type is None and "::" not in gt.type_path and import_map:
            qualified = import_map.get(gt.type_path)
            if qualified is not None:
                resolved_type = model.resolve_type(qualified)

        if resolved_type is None:
            errors.append(
                PureCompilationError(
                    f"Cannot resolve type '{gt.type_path}' in {context}",
                    source_information=source_information,
                )
            )
            return gt, errors

        # Recursively resolve type arguments on the unresolved type
        resolved_args: list[GenericType] = []
        for arg in gt.type_arguments:
            resolved_arg, arg_errors = _resolve_generic_type(
                arg,
                model,
                context,
                source_information,
                type_params,
                import_map=import_map,
            )
            errors.extend(arg_errors)
            resolved_args.append(resolved_arg)

        resolved_gt = GenericType(
            raw_type=resolved_type,
            type_arguments=resolved_args,
        )
        return resolved_gt, errors

    # Already resolved -- recursively resolve type arguments
    if gt.type_arguments:
        new_args: list[GenericType] = []
        for arg in gt.type_arguments:
            resolved_arg, arg_errors = _resolve_generic_type(
                arg,
                model,
                context,
                source_information,
                type_params,
                import_map=import_map,
            )
            errors.extend(arg_errors)
            new_args.append(resolved_arg)
        gt.type_arguments = new_args

    return gt, errors


def _process_class(
    cls: Class,
    model: PureModel,
    import_map: dict[str, str],
) -> list[PureCompilationError]:
    """Resolve generalizations and property types for a class."""
    errors: list[PureCompilationError] = []

    # Build a lookup of type parameter names -> TypeParameter objects
    tp_map: dict[str, TypeParameter] | None = None
    if cls.type_parameters:
        tp_map = {tp.name: tp for tp in cls.type_parameters}

        # Resolve upper bounds of type parameters
        for tp in cls.type_parameters:
            if tp.upper_bound is not None:
                resolved_ub, ub_errors = _resolve_generic_type(
                    tp.upper_bound,
                    model,
                    f"upper bound of type parameter '{tp.name}' of '{cls.path}'",
                    source_information=cls.source_information,
                    type_params=tp_map,
                    import_map=import_map,
                )
                errors.extend(ub_errors)
                tp.upper_bound = resolved_ub

    # Resolve generalizations
    new_generalizations: list[Generalization] = []
    for gen in cls.generalizations:
        resolved_gt, gen_errors = _resolve_generic_type(
            gen.general,
            model,
            f"generalization of '{cls.path}'",
            source_information=cls.source_information,
            type_params=tp_map,
            import_map=import_map,
        )
        errors.extend(gen_errors)
        gen.general = resolved_gt
        gen.specific = cls
        new_generalizations.append(gen)
    cls.generalizations = new_generalizations

    # Resolve property types
    for prop in cls.properties:
        resolved_gt, prop_errors = _resolve_generic_type(
            prop.generic_type,
            model,
            f"property '{prop.name}' of '{cls.path}'",
            source_information=prop.source_information,
            type_params=tp_map,
            import_map=import_map,
        )
        errors.extend(prop_errors)
        prop.generic_type = resolved_gt
        if prop.owner is None:
            prop.owner = cls

    return errors


def _process_enumeration(
    enum: Enumeration,
    model: PureModel,
    import_map: dict[str, str],
) -> list[PureCompilationError]:
    """Resolve generalizations for an enumeration."""
    errors: list[PureCompilationError] = []

    for gen in enum.generalizations:
        resolved_gt, gen_errors = _resolve_generic_type(
            gen.general,
            model,
            f"generalization of '{enum.path}'",
            source_information=enum.source_information,
            import_map=import_map,
        )
        errors.extend(gen_errors)
        gen.general = resolved_gt
        gen.specific = enum

    # Set owner on enum values
    for val in enum.values:
        if val.owner is None:
            val.owner = enum

    return errors


def _process_function(
    func: ConcreteFunctionDefinition,
    model: PureModel,
    import_map: dict[str, str],
) -> list[PureCompilationError]:
    """Resolve return type and parameter types for a function."""
    errors: list[PureCompilationError] = []
    ft = func.function_type

    # Resolve return type
    resolved_rt, rt_errors = _resolve_generic_type(
        ft.return_type,
        model,
        f"return type of function '{func.path}'",
        source_information=func.source_information,
        import_map=import_map,
    )
    errors.extend(rt_errors)
    ft.return_type = resolved_rt

    # Resolve parameter types
    for param in ft.parameters:
        resolved_pt, pt_errors = _resolve_generic_type(
            param.generic_type,
            model,
            f"parameter '{param.name}' of function '{func.path}'",
            source_information=param.source_information or func.source_information,
            import_map=import_map,
        )
        errors.extend(pt_errors)
        param.generic_type = resolved_pt

    return errors


def _process_association(
    assoc: Association,
    model: PureModel,
    import_map: dict[str, str],
) -> list[PureCompilationError]:
    """Resolve association property types and inject properties into referenced classes."""
    errors: list[PureCompilationError] = []

    if len(assoc.properties) != 2:
        errors.append(
            PureCompilationError(
                f"Association '{assoc.path}' must have exactly 2 properties, found {len(assoc.properties)}",
                source_information=assoc.source_information,
            )
        )
        return errors

    # Resolve the types of both association properties
    resolved_properties: list[Property] = []
    for prop in assoc.properties:
        resolved_gt, prop_errors = _resolve_generic_type(
            prop.generic_type,
            model,
            f"property '{prop.name}' of association '{assoc.path}'",
            source_information=prop.source_information or assoc.source_information,
            import_map=import_map,
        )
        errors.extend(prop_errors)
        prop.generic_type = resolved_gt
        resolved_properties.append(prop)

    if errors:
        return errors

    # Each association property's type points to one class.
    # The property is injected into the OTHER class.
    # prop[0] has type ClassB -> inject prop[0] into ClassB? No:
    # In Pure, association prop[0] has type ClassB, and it gets injected into ClassA.
    # prop[0].generic_type.raw_type = ClassB, prop[1].generic_type.raw_type = ClassA
    # prop[0] (navigable from ClassA to ClassB) is added to ClassA
    # prop[1] (navigable from ClassB to ClassA) is added to ClassB
    #
    # Convention: prop[0]'s type is the target of the navigation from the owner.
    # The owner of prop[0] is the class referenced by prop[1]'s type, and vice versa.
    prop0, prop1 = resolved_properties

    type0 = prop0.generic_type.raw_type
    type1 = prop1.generic_type.raw_type

    if type0 is None or type1 is None:
        # Type resolution failed above; errors already captured
        return errors

    if not isinstance(type1, Class):
        errors.append(
            PureCompilationError(
                f"Association '{assoc.path}' property '{prop1.name}' type '{type1.path}' is not a Class",
                source_information=prop1.source_information or assoc.source_information,
            )
        )
    if not isinstance(type0, Class):
        errors.append(
            PureCompilationError(
                f"Association '{assoc.path}' property '{prop0.name}' type '{type0.path}' is not a Class",
                source_information=prop0.source_information or assoc.source_information,
            )
        )

    if errors:
        return errors

    assert isinstance(type0, Class)
    assert isinstance(type1, Class)

    # prop0 has type ClassB -> inject into ClassA (= type1)
    # prop1 has type ClassA -> inject into ClassB (= type0)
    prop0.owner = type1
    type1.properties.append(prop0)

    prop1.owner = type0
    type0.properties.append(prop1)

    return errors


def _process_mapping(
    mapping: Mapping,
    model: PureModel,
    import_map: dict[str, str],
) -> list[PureCompilationError]:
    """Resolve target class references in class mappings and validate property names."""
    errors: list[PureCompilationError] = []

    # Build an augmented import map that includes the mapping's own package
    mapping_import_map = dict(import_map)
    if mapping.package is not None and mapping.package.path != "Root":
        pkg_path = mapping.package.path
        # Add all classes in the same package to the import map
        _add_package_children_to_import_map(mapping.package, pkg_path, mapping_import_map, model)

    for cm in mapping.class_mappings:
        # Resolve the target class GenericType
        resolved_gt, gt_errors = _resolve_generic_type(
            cm.target_class,
            model,
            f"class mapping in '{mapping.path}'",
            source_information=cm.source_information or mapping.source_information,
            import_map=mapping_import_map,
        )
        errors.extend(gt_errors)
        cm.target_class = resolved_gt

        # Validate property names if target class resolved and it's a relational mapping
        if isinstance(cm, RelationalClassMapping) and resolved_gt.raw_type is not None:
            target = resolved_gt.raw_type
            if isinstance(target, Class):
                for pm in cm.property_mappings:
                    prop = target.get_property(pm.property_name)
                    if prop is None:
                        errors.append(
                            PureCompilationError(
                                f"Property '{pm.property_name}' not found on class "
                                f"'{target.path}' in mapping '{mapping.path}'",
                                source_information=cm.source_information or mapping.source_information,
                            )
                        )

    return errors


def _add_package_children_to_import_map(
    package: PackageableElement,
    pkg_path: str,
    import_map: dict[str, str],
    model: PureModel,
) -> None:
    """Add children of a package to the import map for same-package resolution."""
    from legend.core.m3.packages import Package

    if isinstance(package, Package):
        for child_name, child in package.children.items():
            if not isinstance(child, Package):
                qualified = f"{pkg_path}::{child_name}" if pkg_path != "Root" else child_name
                if child_name not in import_map:
                    import_map[child_name] = qualified


def _process_service(
    service: Service,
    model: PureModel,
    import_map: dict[str, str],
) -> list[PureCompilationError]:
    """Resolve parameter types and validate function/mapping references for a service."""
    errors: list[PureCompilationError] = []

    # Resolve parameter types
    for param in service.parameters:
        resolved_gt, param_errors = _resolve_generic_type(
            param.type,
            model,
            f"parameter '{param.name}' of service '{service.path}'",
            source_information=service.source_information,
            import_map=import_map,
        )
        errors.extend(param_errors)
        param.type = resolved_gt

    # Validate execution function/mapping references
    execution = service.execution
    if isinstance(execution, PureSingleExecution):
        if execution.function_path:
            try:
                model.get_functions(execution.function_path)
            except KeyError:
                errors.append(
                    PureCompilationError(
                        f"Function '{execution.function_path}' referenced by service '{service.path}' not found",
                        source_information=service.source_information,
                    )
                )
        if execution.mapping_path:
            try:
                model.get_mapping(execution.mapping_path)
            except KeyError:
                errors.append(
                    PureCompilationError(
                        f"Mapping '{execution.mapping_path}' referenced by service '{service.path}' not found",
                        source_information=service.source_information,
                    )
                )
    elif isinstance(execution, PureMultiExecution):
        if execution.function_path:
            try:
                model.get_functions(execution.function_path)
            except KeyError:
                errors.append(
                    PureCompilationError(
                        f"Function '{execution.function_path}' referenced by service '{service.path}' not found",
                        source_information=service.source_information,
                    )
                )
        for keyed in execution.executions:
            if keyed.mapping_path:
                try:
                    model.get_mapping(keyed.mapping_path)
                except KeyError:
                    errors.append(
                        PureCompilationError(
                            f"Mapping '{keyed.mapping_path}' referenced by "
                            f"keyed execution '{keyed.key}' in service "
                            f"'{service.path}' not found",
                            source_information=service.source_information,
                        )
                    )

    return errors
