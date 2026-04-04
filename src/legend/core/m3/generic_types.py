from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from legend.core.m3.multiplicity import Multiplicity

if TYPE_CHECKING:
    from legend.core.m3.types import Type


@dataclass
class TypeParameter:
    """A type variable in a generic class or function definition."""

    name: str
    upper_bound: GenericType | None = None

    def __str__(self) -> str:
        return self.name


@dataclass
class GenericType:
    """A type reference that may include type arguments (generics)."""

    raw_type: Type | None = None
    type_arguments: list[GenericType] = field(default_factory=list)
    multiplicities: list[Multiplicity] = field(default_factory=list)
    type_parameter: TypeParameter | None = None

    @property
    def is_resolved(self) -> bool:
        return self.raw_type is not None

    def __str__(self) -> str:
        if self.type_parameter is not None:
            return self.type_parameter.name
        if self.raw_type is None:
            return "<unresolved>"
        base = self.raw_type.name
        if self.type_arguments:
            args = ", ".join(str(a) for a in self.type_arguments)
            return f"{base}<{args}>"
        return base


@dataclass
class Generalization:
    """A supertype link from a subtype to a generic supertype."""

    general: GenericType
    specific: Type | None = None
