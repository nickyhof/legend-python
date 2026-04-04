"""Service metamodel: named, parameterized query endpoints."""

from __future__ import annotations

from dataclasses import dataclass, field

from legend.core.m3.generic_types import GenericType
from legend.core.m3.multiplicity import Multiplicity
from legend.core.m3.packages import PackageableElement


@dataclass
class ServiceParameter:
    """A parameter of a Service, with a name, type, and multiplicity."""

    name: str
    type: GenericType = field(default_factory=GenericType)
    multiplicity: Multiplicity = field(default_factory=lambda: Multiplicity(1, 1))


@dataclass
class ServiceExecution:
    """Base for execution types."""

    pass


@dataclass
class KeyedExecution:
    """A single keyed execution within a PureMultiExecution."""

    key: str
    mapping_path: str
    runtime_path: str = ""


@dataclass
class PureSingleExecution(ServiceExecution):
    """Single execution: one function + optional mapping/runtime."""

    function_path: str = ""
    mapping_path: str = ""
    runtime_path: str = ""


@dataclass
class PureMultiExecution(ServiceExecution):
    """Multi execution: dispatches based on a key parameter."""

    function_path: str = ""
    execution_key: str = ""
    executions: list[KeyedExecution] = field(default_factory=list)


@dataclass
class Service(PackageableElement):
    """A Service definition: a named endpoint wrapping a Pure function/query."""

    pattern: str = ""
    parameters: list[ServiceParameter] = field(default_factory=list)
    execution: ServiceExecution = field(default_factory=ServiceExecution)
    documentation: str = ""
