from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from legend.core.m3.generic_types import GenericType
from legend.core.m3.multiplicity import Multiplicity

if TYPE_CHECKING:
    from legend.core.m3.types import Class, StereotypePtr, TaggedValue
    from legend.core.m3.values import ValueSpecification
    from legend.core.m4.source_information import SourceInformation


@dataclass
class Property:
    """A typed property on a Pure Class."""

    name: str
    generic_type: GenericType
    multiplicity: Multiplicity
    owner: Class | None = field(default=None, repr=False)
    stereotypes: list[StereotypePtr] = field(default_factory=list)
    tagged_values: list[TaggedValue] = field(default_factory=list)
    default_value: ValueSpecification | None = None
    source_information: SourceInformation | None = field(default=None, repr=False)

    def __str__(self) -> str:
        return f"{self.name}: {self.generic_type}{self.multiplicity}"


@dataclass
class QualifiedProperty:
    """A derived/computed property on a Pure Class (has parameters and an expression body)."""

    name: str
    generic_type: GenericType
    multiplicity: Multiplicity
    parameters: list[Parameter] = field(default_factory=list)
    expression_sequence: list[ValueSpecification] = field(default_factory=list)
    owner: Class | None = field(default=None, repr=False)
    stereotypes: list[StereotypePtr] = field(default_factory=list)
    tagged_values: list[TaggedValue] = field(default_factory=list)
    source_information: SourceInformation | None = field(default=None, repr=False)

    def __str__(self) -> str:
        params = ", ".join(str(p) for p in self.parameters)
        return f"{self.name}({params}): {self.generic_type}{self.multiplicity}"


@dataclass
class Parameter:
    """A parameter in a qualified property or function."""

    name: str
    generic_type: GenericType
    multiplicity: Multiplicity

    def __str__(self) -> str:
        return f"{self.name}: {self.generic_type}{self.multiplicity}"
