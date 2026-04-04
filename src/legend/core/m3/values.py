from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from legend.core.m3.generic_types import GenericType
from legend.core.m3.multiplicity import Multiplicity

if TYPE_CHECKING:
    from legend.core.m3.functions import Function, FunctionType
    from legend.core.m4.source_information import SourceInformation


@dataclass
class ValueSpecification:
    """Base for all Pure expressions / value specifications."""

    generic_type: GenericType
    multiplicity: Multiplicity
    source_information: SourceInformation | None = field(default=None, repr=False)


@dataclass
class InstanceValue(ValueSpecification):
    """A literal value or collection of literal values."""

    values: list[Any] = field(default_factory=list)

    def __str__(self) -> str:
        if len(self.values) == 1:
            v = self.values[0]
            if isinstance(v, str):
                return f"'{v}'"
            return str(v)
        return str(self.values)


@dataclass
class VariableExpression(ValueSpecification):
    """A reference to a variable: $varName."""

    name: str = ""

    def __str__(self) -> str:
        return f"${self.name}"


@dataclass
class FunctionExpression(ValueSpecification):
    """A function call expression (possibly unresolved)."""

    function_name: str = ""
    resolved_function: Function | None = None
    parameter_values: list[ValueSpecification] = field(default_factory=list)

    def __str__(self) -> str:
        params = ", ".join(str(p) for p in self.parameter_values)
        return f"{self.function_name}({params})"


@dataclass
class SimpleFunctionExpression(FunctionExpression):
    """A fully resolved function call expression."""

    pass


@dataclass
class LambdaFunction:
    """A lambda expression: {params | body}."""

    function_type: FunctionType | None = None
    expression_sequence: list[ValueSpecification] = field(default_factory=list)
    source_information: SourceInformation | None = field(default=None, repr=False)

    def __str__(self) -> str:
        if self.function_type and self.function_type.parameters:
            params = ", ".join(p.name for p in self.function_type.parameters)
        else:
            params = ""
        body = "; ".join(str(e) for e in self.expression_sequence)
        return f"{{{params} | {body}}}"


@dataclass
class Constraint:
    """A constraint on a Class."""

    name: str
    function_definition: LambdaFunction | None = None
    message_function: LambdaFunction | None = None
    enforcement_level: str | None = None  # "Error" or "Warn"
    source_information: SourceInformation | None = field(default=None, repr=False)
