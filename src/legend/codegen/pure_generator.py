"""Generates Pure source text from the Python metamodel."""

from __future__ import annotations

from legend.codegen.expression_generator import generate_expression
from legend.core.m3.associations import Association
from legend.core.m3.functions import ConcreteFunctionDefinition
from legend.core.m3.generic_types import GenericType
from legend.core.m3.graph import PureModel
from legend.core.m3.mapping import Mapping, RelationalClassMapping
from legend.core.m3.multiplicity import Multiplicity
from legend.core.m3.packages import PackageableElement
from legend.core.m3.profiles import Profile
from legend.core.m3.properties import Property, QualifiedProperty
from legend.core.m3.service import (
    PureMultiExecution,
    PureSingleExecution,
    Service,
)
from legend.core.m3.types import Class, Enumeration, StereotypePtr
from legend.core.m3.values import Constraint
from legend.language.unresolved import UnresolvedGenericType


def format_multiplicity(m: Multiplicity) -> str:
    """Format a Multiplicity as Pure syntax: [1], [0..1], [*], etc."""
    return str(m)


def format_type(gt: GenericType) -> str:
    """Format a GenericType as Pure type syntax."""
    if isinstance(gt, UnresolvedGenericType):
        base = gt.type_path or "<unresolved>"
        if gt.type_arguments:
            args = ", ".join(format_type(a) for a in gt.type_arguments)
            return f"{base}<{args}>"
        return base
    if gt.type_parameter is not None:
        return gt.type_parameter.name
    if gt.raw_type is None:
        return "<unresolved>"
    base = gt.raw_type.path
    # Use simple name for primitives and built-in types (no package)
    if gt.raw_type.package is None or gt.raw_type.package.name == "Root":
        base = gt.raw_type.name
    if gt.type_arguments:
        args = ", ".join(format_type(a) for a in gt.type_arguments)
        return f"{base}<{args}>"
    return base


class PureCodeGenerator:
    """Generates Pure source text from the Python metamodel."""

    def __init__(self, indent: str = "    ") -> None:
        self._indent = indent
        # Properties that belong to associations (should be excluded from class output)
        self._association_properties: set[int] = set()

    def generate_model(self, model: PureModel) -> str:
        """Generate complete Pure source for all elements in the model."""
        parts: list[str] = []

        # Collect association-owned properties so we can skip them in classes
        self._association_properties = set()
        for assoc in model._associations.values():
            for prop in assoc.properties:
                self._association_properties.add(id(prop))

        # Profiles first (they may be referenced by stereotypes)
        for profile in model._profiles.values():
            parts.append(self.generate_profile(profile))

        # Enumerations
        for enum in model._enumerations.values():
            parts.append(self.generate_enumeration(enum))

        # Classes
        for cls in model._classes.values():
            parts.append(self.generate_class(cls))

        # Associations
        for assoc in model._associations.values():
            parts.append(self.generate_association(assoc))

        # Functions
        for func_list in model._functions.values():
            for func in func_list:
                parts.append(self.generate_function(func))

        # Mappings
        for mapping in model._mappings.values():
            parts.append(self.generate_mapping(mapping))

        # Services
        for service in model._services.values():
            parts.append(self.generate_service(service))

        return "\n\n".join(parts)

    def generate_element(self, element: PackageableElement) -> str:
        """Generate Pure source for a single element."""
        if isinstance(element, Class):
            return self.generate_class(element)
        if isinstance(element, Enumeration):
            return self.generate_enumeration(element)
        if isinstance(element, Association):
            return self.generate_association(element)
        if isinstance(element, ConcreteFunctionDefinition):
            return self.generate_function(element)
        if isinstance(element, Profile):
            return self.generate_profile(element)
        if isinstance(element, Mapping):
            return self.generate_mapping(element)
        if isinstance(element, Service):
            return self.generate_service(element)
        raise ValueError(f"Unsupported element type: {type(element).__name__}")

    def generate_class(self, cls: Class) -> str:
        """Generate a Class definition."""
        lines: list[str] = []

        # Stereotype annotations
        if cls.stereotypes:
            stereo_str = self._format_stereotypes(cls.stereotypes)
            lines.append(stereo_str)

        # Class header
        header = f"Class {cls.path}"

        # Type parameters
        if cls.type_parameters:
            tp_parts: list[str] = []
            for tp in cls.type_parameters:
                if tp.upper_bound is not None:
                    tp_parts.append(f"{tp.name} extends {format_type(tp.upper_bound)}")
                else:
                    tp_parts.append(tp.name)
            header += f"<{', '.join(tp_parts)}>"

        # Generalizations (extends)
        if cls.generalizations:
            supers: list[str] = []
            for gen in cls.generalizations:
                supers.append(format_type(gen.general))
            header += " extends " + ", ".join(supers)

        lines.append(header)
        lines.append("{")

        # Properties
        for prop in cls.properties:
            # Skip milestoning-generated properties
            if cls.milestoning and prop in cls.milestoning.generated_properties:
                continue
            # Skip association-injected properties
            if id(prop) in self._association_properties:
                continue
            lines.append(f"{self._indent}{self._format_property(prop)}")

        # Qualified (derived) properties
        for qp in cls.qualified_properties:
            lines.append(f"{self._indent}{self._format_qualified_property(qp)}")

        # Constraints
        for constraint in cls.constraints:
            lines.append(f"{self._indent}{self._format_constraint(constraint)}")

        lines.append("}")
        return "\n".join(lines)

    def generate_enumeration(self, enum: Enumeration) -> str:
        """Generate an Enumeration definition."""
        lines: list[str] = []

        if enum.stereotypes:
            lines.append(self._format_stereotypes(enum.stereotypes))

        lines.append(f"Enum {enum.path}")
        lines.append("{")

        val_names = [v.name for v in enum.values]
        for i, name in enumerate(val_names):
            suffix = "," if i < len(val_names) - 1 else ""
            lines.append(f"{self._indent}{name}{suffix}")

        lines.append("}")
        return "\n".join(lines)

    def generate_association(self, assoc: Association) -> str:
        """Generate an Association definition."""
        lines: list[str] = []

        if assoc.stereotypes:
            lines.append(self._format_stereotypes(assoc.stereotypes))

        lines.append(f"Association {assoc.path}")
        lines.append("{")

        for prop in assoc.properties:
            lines.append(f"{self._indent}{self._format_property(prop)}")

        lines.append("}")
        return "\n".join(lines)

    def generate_function(self, func: ConcreteFunctionDefinition) -> str:
        """Generate a function definition."""
        ft = func.function_type

        # Parameters
        params_parts: list[str] = []
        for p in ft.parameters:
            p_type = format_type(p.generic_type)
            p_mult = format_multiplicity(p.multiplicity)
            params_parts.append(f"{p.name}: {p_type}{p_mult}")
        params_str = ", ".join(params_parts)

        # Return type
        ret_type = format_type(ft.return_type)
        ret_mult = format_multiplicity(ft.return_multiplicity)

        lines: list[str] = []
        lines.append(f"function {func.path}({params_str}): {ret_type}{ret_mult}")
        lines.append("{")

        # Body
        for expr in func.expression_sequence:
            lines.append(f"{self._indent}{generate_expression(expr)}")

        lines.append("}")
        return "\n".join(lines)

    def generate_profile(self, profile: Profile) -> str:
        """Generate a Profile definition."""
        lines: list[str] = []
        lines.append(f"Profile {profile.path}")
        lines.append("{")

        if profile.stereotypes:
            stereo_names = ", ".join(s.value for s in profile.stereotypes)
            lines.append(f"{self._indent}stereotypes: [{stereo_names}];")

        if profile.tags:
            tag_names = ", ".join(t.value for t in profile.tags)
            lines.append(f"{self._indent}tags: [{tag_names}];")

        lines.append("}")
        return "\n".join(lines)

    def generate_mapping(self, mapping: Mapping) -> str:
        """Generate a Mapping definition."""
        lines: list[str] = []
        lines.append(f"Mapping {mapping.path}")
        lines.append("(")

        for cm in mapping.class_mappings:
            # Get class name
            class_name = format_type(cm.target_class)
            lines.append(f"{self._indent}{class_name}: {cm.mapping_class}")
            lines.append(f"{self._indent}{{")

            if isinstance(cm, RelationalClassMapping):
                # ~mainTable directive
                if cm.table_name:
                    if cm.schema_name:
                        lines.append(f"{self._indent}{self._indent}~mainTable {cm.schema_name}.{cm.table_name}")
                    else:
                        lines.append(f"{self._indent}{self._indent}~mainTable {cm.table_name}")

                # Property mappings
                pm_lines: list[str] = []
                ind2 = self._indent * 2
                for pm in cm.property_mappings:
                    col = f"{cm.table_name}.{pm.column_name}" if cm.table_name else pm.column_name
                    pm_lines.append(f"{ind2}{pm.property_name}: {col}")

                for i, pm_line in enumerate(pm_lines):
                    suffix = "," if i < len(pm_lines) - 1 else ""
                    lines.append(f"{pm_line}{suffix}")

            lines.append(f"{self._indent}}}")

        lines.append(")")
        return "\n".join(lines)

    def generate_service(self, service: Service) -> str:
        """Generate a Service definition."""
        lines: list[str] = []
        lines.append(f"Service {service.path}")
        lines.append("{")

        if service.pattern:
            lines.append(f"{self._indent}pattern: '{service.pattern}';")

        if service.documentation:
            lines.append(f"{self._indent}documentation: '{service.documentation}';")

        # Execution
        exec_ = service.execution
        if isinstance(exec_, PureSingleExecution):
            lines.append(f"{self._indent}execution: Single")
            lines.append(f"{self._indent}{{")
            if exec_.function_path:
                lines.append(f"{self._indent}{self._indent}function: {exec_.function_path};")
            if exec_.mapping_path:
                lines.append(f"{self._indent}{self._indent}mapping: {exec_.mapping_path};")
            if exec_.runtime_path:
                lines.append(f"{self._indent}{self._indent}runtime: {exec_.runtime_path};")
            lines.append(f"{self._indent}}}")
        elif isinstance(exec_, PureMultiExecution):
            lines.append(f"{self._indent}execution: Multi")
            lines.append(f"{self._indent}{{")
            if exec_.function_path:
                lines.append(f"{self._indent}{self._indent}function: {exec_.function_path};")
            if exec_.execution_key:
                lines.append(f"{self._indent}{self._indent}key: {exec_.execution_key};")
            if exec_.executions:
                lines.append(f"{self._indent}{self._indent}executions:")
                lines.append(f"{self._indent}{self._indent}{{")
                ind3 = self._indent * 3
                ind4 = self._indent * 4
                for ke in exec_.executions:
                    lines.append(f"{ind3}{ke.key}:")
                    lines.append(f"{ind3}{{")
                    if ke.mapping_path:
                        lines.append(f"{ind4}mapping: {ke.mapping_path};")
                    if ke.runtime_path:
                        lines.append(f"{ind4}runtime: {ke.runtime_path};")
                    lines.append(f"{ind3}}}")
                lines.append(f"{self._indent}{self._indent}}}")
            lines.append(f"{self._indent}}}")

        # Parameters
        if service.parameters:
            lines.append(f"{self._indent}parameters:")
            lines.append(f"{self._indent}{{")
            for param in service.parameters:
                p_type = format_type(param.type)
                p_mult = format_multiplicity(param.multiplicity)
                lines.append(f"{self._indent}{self._indent}{param.name}: {p_type}{p_mult};")
            lines.append(f"{self._indent}}}")

        lines.append("}")
        return "\n".join(lines)

    # --- Helpers ---

    def _format_stereotypes(self, stereotypes: list[StereotypePtr]) -> str:
        """Format stereotype annotations as <<profile.stereotype>>."""
        parts = [f"{s.profile}.{s.value}" for s in stereotypes]
        return f"<<{', '.join(parts)}>>"

    def _format_property(self, prop: Property) -> str:
        """Format a property declaration: name: Type[mult];"""
        type_str = format_type(prop.generic_type)
        mult_str = format_multiplicity(prop.multiplicity)
        return f"{prop.name}: {type_str}{mult_str};"

    def _format_qualified_property(self, qp: QualifiedProperty) -> str:
        """Format a derived property: name() {body}: Type[mult];"""
        type_str = format_type(qp.generic_type)
        mult_str = format_multiplicity(qp.multiplicity)

        # Generate expression body
        if qp.expression_sequence:
            body_parts = [generate_expression(e) for e in qp.expression_sequence]
            body = "; ".join(body_parts)
        else:
            body = ""

        return f"{qp.name}() {{{body}}}: {type_str}{mult_str};"

    def _format_constraint(self, constraint: Constraint) -> str:
        """Format a constraint: constraint name: expr;"""
        if constraint.function_definition and constraint.function_definition.expression_sequence:
            body = generate_expression(constraint.function_definition.expression_sequence[0])
        else:
            body = "true"
        return f"constraint {constraint.name}: {body};"
