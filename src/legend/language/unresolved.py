from __future__ import annotations

from dataclasses import dataclass, field

from legend.core.m3.generic_types import GenericType


@dataclass
class UnresolvedGenericType(GenericType):
    """A GenericType whose raw_type has not yet been resolved.

    Carries the textual type path (e.g. ``"my::domain::Person"``) so
    a later compiler phase can look it up and set ``raw_type``.
    """

    type_path: str = ""
    type_arguments: list[GenericType] = field(default_factory=list)
