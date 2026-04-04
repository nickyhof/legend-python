from __future__ import annotations

from dataclasses import dataclass, field

from legend.core.m3.generic_types import GenericType
from legend.core.m3.multiplicity import Multiplicity
from legend.core.m3.packages import PackageableElement
from legend.core.m3.values import ValueSpecification, VariableExpression


@dataclass
class FunctionType:
    """The type signature of a function: parameter types + return type."""

    parameters: list[VariableExpression] = field(default_factory=list)
    return_type: GenericType = field(default_factory=GenericType)
    return_multiplicity: Multiplicity = field(default_factory=lambda: Multiplicity(1, 1))

    def __str__(self) -> str:
        params = ", ".join(f"{p.name}: {p.generic_type}{p.multiplicity}" for p in self.parameters)
        return f"({params}) -> {self.return_type}{self.return_multiplicity}"


@dataclass
class Function(PackageableElement):
    """Base for all Pure functions."""

    function_type: FunctionType = field(default_factory=FunctionType)


@dataclass
class ConcreteFunctionDefinition(Function):
    """A user-defined Pure function with a body (expression sequence)."""

    expression_sequence: list[ValueSpecification] = field(default_factory=list)


@dataclass
class NativeFunction(Function):
    """A built-in function implemented in Python, not in Pure."""

    pass
