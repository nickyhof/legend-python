from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from legend.core.m3.packages import PackageableElement

if TYPE_CHECKING:
    from legend.core.m3.properties import Property
    from legend.core.m3.types import StereotypePtr, TaggedValue
    from legend.core.m4.source_information import SourceInformation


@dataclass
class Association(PackageableElement):
    """A Pure Association defining a bidirectional relationship between two classes."""

    properties: list[Property] = field(default_factory=list)
    stereotypes: list[StereotypePtr] = field(default_factory=list)
    tagged_values: list[TaggedValue] = field(default_factory=list)
    source_information: SourceInformation | None = field(default=None, repr=False)
