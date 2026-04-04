from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from legend.core.m3.generic_types import Generalization, GenericType, TypeParameter
from legend.core.m3.packages import PackageableElement

if TYPE_CHECKING:
    from legend.core.m3.milestoning import MilestoningSpecification
    from legend.core.m3.properties import Property, QualifiedProperty
    from legend.core.m3.values import Constraint


@dataclass
class Type(PackageableElement):
    """Base for all types in the Pure type system."""

    generalizations: list[Generalization] = field(default_factory=list)

    def all_generalizations(self) -> list[Type]:
        """Walk the generalization hierarchy (breadth-first)."""
        result: list[Type] = []
        seen: set[str] = set()
        queue = list(self.generalizations)
        while queue:
            gen = queue.pop(0)
            if gen.general.raw_type is not None:
                t = gen.general.raw_type
                if t.path not in seen:
                    seen.add(t.path)
                    result.append(t)
                    queue.extend(t.generalizations)
        return result

    def is_subtype_of(self, other: Type) -> bool:
        if self is other or self.path == other.path:
            return True
        return any(t.path == other.path for t in self.all_generalizations())


@dataclass
class PrimitiveType(Type):
    """Built-in primitive types: String, Integer, Float, Decimal, Boolean, Date, etc."""

    pass


@dataclass
class Class(Type):
    """A Pure Class with properties, constraints, and type parameters."""

    properties: list[Property] = field(default_factory=list)
    qualified_properties: list[QualifiedProperty] = field(default_factory=list)
    constraints: list[Constraint] = field(default_factory=list)
    type_parameters: list[TypeParameter] = field(default_factory=list)
    stereotypes: list[StereotypePtr] = field(default_factory=list)
    tagged_values: list[TaggedValue] = field(default_factory=list)
    milestoning: MilestoningSpecification | None = field(default=None, repr=False)

    def all_properties(self) -> list[Property]:
        """All properties including inherited ones."""
        props = list(self.properties)
        seen = {p.name for p in props}
        for gen_type in self.all_generalizations():
            if isinstance(gen_type, Class):
                for p in gen_type.properties:
                    if p.name not in seen:
                        props.append(p)
                        seen.add(p.name)
        return props

    def get_property(self, name: str) -> Property | None:
        for p in self.properties:
            if p.name == name:
                return p
        for gen_type in self.all_generalizations():
            if isinstance(gen_type, Class):
                for p in gen_type.properties:
                    if p.name == name:
                        return p
        return None


@dataclass
class Enumeration(Type):
    """A Pure Enumeration with named values."""

    values: list[EnumValue] = field(default_factory=list)
    stereotypes: list[StereotypePtr] = field(default_factory=list)
    tagged_values: list[TaggedValue] = field(default_factory=list)

    def get_value(self, name: str) -> EnumValue | None:
        for v in self.values:
            if v.name == name:
                return v
        return None


@dataclass
class EnumValue:
    """A named value within an Enumeration."""

    name: str
    owner: Enumeration | None = field(default=None, repr=False)
    stereotypes: list[StereotypePtr] = field(default_factory=list)
    tagged_values: list[TaggedValue] = field(default_factory=list)


@dataclass
class StereotypePtr:
    """Reference to a stereotype in a profile."""

    profile: str  # path to the Profile
    value: str  # stereotype name


@dataclass
class TaggedValue:
    """A tag value annotation."""

    tag: TagPtr
    value: str


@dataclass
class TagPtr:
    """Reference to a tag in a profile."""

    profile: str  # path to the Profile
    value: str  # tag name


# Sentinel types for the top and bottom of the type hierarchy
class AnyType(Type):
    """The root type — all types are subtypes of Any."""

    def __init__(self) -> None:
        super().__init__(name="Any")

    def is_subtype_of(self, other: Type) -> bool:
        return self is other or self.path == other.path


class NilType(Type):
    """The bottom type — subtype of all types. Type of [] and null."""

    def __init__(self) -> None:
        super().__init__(name="Nil")

    def is_subtype_of(self, other: Type) -> bool:
        return True


def make_generic_type(raw_type: Type, type_arguments: list[GenericType] | None = None) -> GenericType:
    return GenericType(raw_type=raw_type, type_arguments=type_arguments or [])
