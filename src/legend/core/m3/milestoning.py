"""Milestoning metamodel — temporal/bitemporal support for Pure Classes."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from legend.core.m3.properties import Property


class MilestoningType(Enum):
    """The kind of temporal milestoning applied to a class."""

    NONE = "none"
    BUSINESS_TEMPORAL = "businessTemporal"
    PROCESSING_TEMPORAL = "processingTemporal"
    BITEMPORAL = "biTemporal"


# The well-known profile and stereotype names that Legend uses for milestoning.
MILESTONING_PROFILE = "temporal"
MILESTONING_STEREOTYPES: dict[str, MilestoningType] = {
    "businessTemporal": MilestoningType.BUSINESS_TEMPORAL,
    "processingTemporal": MilestoningType.PROCESSING_TEMPORAL,
    "biTemporal": MilestoningType.BITEMPORAL,
}

# Auto-injected property definitions per milestoning type.
# Each entry maps the milestoning type to a list of (from_name, thru_name) pairs.
MILESTONING_PROPERTIES: dict[MilestoningType, list[tuple[str, str]]] = {
    MilestoningType.BUSINESS_TEMPORAL: [
        ("businessDate_from", "businessDate_thru"),
    ],
    MilestoningType.PROCESSING_TEMPORAL: [
        ("processingDate_from", "processingDate_thru"),
    ],
    MilestoningType.BITEMPORAL: [
        ("businessDate_from", "businessDate_thru"),
        ("processingDate_from", "processingDate_thru"),
    ],
}


@dataclass
class MilestoningSpecification:
    """Records the milestoning configuration for a class."""

    type: MilestoningType
    generated_properties: list[Property] = field(default_factory=list)

    @property
    def is_temporal(self) -> bool:
        return self.type != MilestoningType.NONE

    @property
    def is_business_temporal(self) -> bool:
        return self.type in (MilestoningType.BUSINESS_TEMPORAL, MilestoningType.BITEMPORAL)

    @property
    def is_processing_temporal(self) -> bool:
        return self.type in (MilestoningType.PROCESSING_TEMPORAL, MilestoningType.BITEMPORAL)

    @property
    def is_bitemporal(self) -> bool:
        return self.type == MilestoningType.BITEMPORAL
