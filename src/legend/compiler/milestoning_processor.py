"""Milestoning post-processor — detects temporal stereotypes and injects date properties."""

from __future__ import annotations

from legend.core.m3.graph import PureModel
from legend.core.m3.milestoning import (
    MILESTONING_PROFILE,
    MILESTONING_PROPERTIES,
    MILESTONING_STEREOTYPES,
    MilestoningSpecification,
    MilestoningType,
)
from legend.core.m3.multiplicity import PURE_ONE
from legend.core.m3.properties import Property
from legend.core.m3.types import Class, make_generic_type


def apply_milestoning(cls: Class, model: PureModel) -> None:
    """Detect milestoning stereotypes on a class and inject temporal properties.

    This should be called after symbol registration and type resolution so that
    the ``Date`` primitive type is available in the model.
    """
    milestoning_type = _detect_milestoning_type(cls)
    if milestoning_type == MilestoningType.NONE:
        return

    date_type = model.get_primitive_type("Date")
    make_generic_type(date_type)

    generated_props: list[Property] = []
    for from_name, thru_name in MILESTONING_PROPERTIES[milestoning_type]:
        from_prop = Property(
            name=from_name,
            generic_type=make_generic_type(date_type),
            multiplicity=PURE_ONE,
            owner=cls,
        )
        thru_prop = Property(
            name=thru_name,
            generic_type=make_generic_type(date_type),
            multiplicity=PURE_ONE,
            owner=cls,
        )
        cls.properties.append(from_prop)
        cls.properties.append(thru_prop)
        generated_props.extend([from_prop, thru_prop])

    cls.milestoning = MilestoningSpecification(
        type=milestoning_type,
        generated_properties=generated_props,
    )


def _detect_milestoning_type(cls: Class) -> MilestoningType:
    """Check the class stereotypes for temporal milestoning markers."""
    for st in cls.stereotypes:
        if st.profile == MILESTONING_PROFILE and st.value in MILESTONING_STEREOTYPES:
            return MILESTONING_STEREOTYPES[st.value]
    return MilestoningType.NONE
