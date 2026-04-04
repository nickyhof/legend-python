"""Conversion between compiled PureModel and the Legend protocol format.

Public API:
    to_protocol  — PureModel -> PureModelContextData
    from_protocol — PureModelContextData -> list[PackageableElement]
    to_json      — PureModel -> JSON string
    from_json    — JSON string -> PureModelContextData
    compile_protocol — PureModelContextData -> PureModel (one-step)
    load_model_from_file — JSON file path -> PureModel
    load_model_from_dict — parsed dict -> PureModel
    load_model_from_url  — URL -> PureModel (via urllib)
    merge_models — combine multiple PureModels into one
    from_sdlc_json — JSON string (SDLC format) -> PureModel
    from_depot_entities — list of entity dicts -> PureModel
"""

from __future__ import annotations

import json
import logging
import urllib.request
from typing import TYPE_CHECKING, Any

from legend.core.m3.associations import Association
from legend.core.m3.functions import ConcreteFunctionDefinition, FunctionType
from legend.core.m3.generic_types import Generalization, GenericType
from legend.core.m3.mapping import (
    Mapping,
    PropertyMapping,
    RelationalClassMapping,
)
from legend.core.m3.multiplicity import Multiplicity
from legend.core.m3.packages import PackageableElement
from legend.core.m3.profiles import Profile, Stereotype, Tag
from legend.core.m3.properties import Property
from legend.core.m3.service import (
    PureSingleExecution,
    Service,
    ServiceParameter,
)
from legend.core.m3.types import (
    Class,
    Enumeration,
    EnumValue,
    StereotypePtr,
    TaggedValue,
    TagPtr,
)
from legend.core.m3.values import Constraint, VariableExpression
from legend.language.unresolved import UnresolvedGenericType
from legend.protocol.model import (
    ProtocolAssociation,
    ProtocolClass,
    ProtocolConstraint,
    ProtocolEnumeration,
    ProtocolEnumValue,
    ProtocolFunction,
    ProtocolMainTable,
    ProtocolMapping,
    ProtocolMultiplicity,
    ProtocolPackageableElement,
    ProtocolParameter,
    ProtocolProfile,
    ProtocolProperty,
    ProtocolPropertyMappingRef,
    ProtocolRelationalClassMapping,
    ProtocolRelationalOperation,
    ProtocolRelationalPropertyMapping,
    ProtocolService,
    ProtocolServiceExecution,
    ProtocolStereotypePtr,
    ProtocolTaggedValue,
    ProtocolTagPtr,
    PureModelContextData,
)

if TYPE_CHECKING:
    from legend.core.m3.graph import PureModel

logger = logging.getLogger(__name__)


# ============================================================================
# Helpers — M3 -> Protocol
# ============================================================================


def _package_path(element: PackageableElement) -> str:
    """Return the ``::``-separated package path (empty string for root)."""
    if element.package is None or element.package.path == "Root":
        return ""
    return element.package.path


def _type_path_from_generic(gt: GenericType) -> str:
    """Extract the type path string from a GenericType."""
    if gt.raw_type is not None:
        return gt.raw_type.path
    return ""


def _mult_to_protocol(m: Multiplicity) -> ProtocolMultiplicity:
    return ProtocolMultiplicity(lowerBound=m.lower_bound, upperBound=m.upper_bound)


def _stereotype_ptr_to_protocol(sp: StereotypePtr) -> ProtocolStereotypePtr:
    return ProtocolStereotypePtr(profile=sp.profile, value=sp.value)


def _tagged_value_to_protocol(tv: TaggedValue) -> ProtocolTaggedValue:
    return ProtocolTaggedValue(
        tag=ProtocolTagPtr(profile=tv.tag.profile, value=tv.tag.value),
        value=tv.value,
    )


def _property_to_protocol(p: Property) -> ProtocolProperty:
    return ProtocolProperty(
        name=p.name,
        type=_type_path_from_generic(p.generic_type),
        multiplicity=_mult_to_protocol(p.multiplicity),
        stereotypes=[_stereotype_ptr_to_protocol(s) for s in p.stereotypes],
        taggedValues=[_tagged_value_to_protocol(tv) for tv in p.tagged_values],
    )


# ============================================================================
# to_protocol — PureModel -> PureModelContextData
# ============================================================================


def _constraint_to_protocol(c: Constraint) -> ProtocolConstraint:
    return ProtocolConstraint(name=c.name)


def _class_to_protocol(
    cls: Class,
    association_properties: set[int] | None = None,
    milestoning_properties: set[int] | None = None,
) -> ProtocolClass:
    super_types: list[str] = []
    for gen in cls.generalizations:
        if gen.general.raw_type is not None:
            super_types.append(gen.general.raw_type.path)

    # Exclude properties injected by associations — they are serialized
    # on the association element itself.
    # Also exclude milestoning-generated properties — they are auto-injected
    # by the compiler based on stereotypes.
    excluded_ids = set()
    if association_properties:
        excluded_ids.update(association_properties)
    if milestoning_properties:
        excluded_ids.update(milestoning_properties)

    own_props = [p for p in cls.properties if not excluded_ids or id(p) not in excluded_ids]

    return ProtocolClass(
        package=_package_path(cls),
        name=cls.name,
        properties=[_property_to_protocol(p) for p in own_props],
        superTypes=super_types,
        stereotypes=[_stereotype_ptr_to_protocol(s) for s in cls.stereotypes],
        taggedValues=[_tagged_value_to_protocol(tv) for tv in cls.tagged_values],
        constraints=[_constraint_to_protocol(c) for c in cls.constraints],
    )


def _enumeration_to_protocol(enum: Enumeration) -> ProtocolEnumeration:
    return ProtocolEnumeration(
        package=_package_path(enum),
        name=enum.name,
        values=[
            ProtocolEnumValue(
                value=v.name,
                stereotypes=[_stereotype_ptr_to_protocol(s) for s in v.stereotypes],
                taggedValues=[_tagged_value_to_protocol(tv) for tv in v.tagged_values],
            )
            for v in enum.values
        ],
        stereotypes=[_stereotype_ptr_to_protocol(s) for s in enum.stereotypes],
        taggedValues=[_tagged_value_to_protocol(tv) for tv in enum.tagged_values],
    )


def _association_to_protocol(assoc: Association) -> ProtocolAssociation:
    return ProtocolAssociation(
        package=_package_path(assoc),
        name=assoc.name,
        properties=[_property_to_protocol(p) for p in assoc.properties],
        stereotypes=[_stereotype_ptr_to_protocol(s) for s in assoc.stereotypes],
        taggedValues=[_tagged_value_to_protocol(tv) for tv in assoc.tagged_values],
    )


def _function_to_protocol(func: ConcreteFunctionDefinition) -> ProtocolFunction:
    ft = func.function_type
    params = [
        ProtocolParameter(
            name=p.name,
            type=_type_path_from_generic(p.generic_type),
            multiplicity=_mult_to_protocol(p.multiplicity),
        )
        for p in ft.parameters
    ]
    return ProtocolFunction(
        package=_package_path(func),
        name=func.name,
        parameters=params,
        returnType=_type_path_from_generic(ft.return_type),
        returnMultiplicity=_mult_to_protocol(ft.return_multiplicity),
    )


def _profile_to_protocol(prof: Profile) -> ProtocolProfile:
    return ProtocolProfile(
        package=_package_path(prof),
        name=prof.name,
        stereotypes=[s.value for s in prof.stereotypes],
        tags=[t.value for t in prof.tags],
    )


def _mapping_to_protocol(mapping: Mapping) -> ProtocolMapping:
    class_mappings: list[ProtocolRelationalClassMapping] = []
    for cm in mapping.class_mappings:
        if isinstance(cm, RelationalClassMapping):
            # Determine class path
            class_path = ""
            if cm.target_class.raw_type is not None:
                class_path = cm.target_class.raw_type.path
            elif hasattr(cm.target_class, "type_path"):
                class_path = cm.target_class.type_path  # type: ignore[attr-defined]

            prop_mappings = [
                ProtocolRelationalPropertyMapping(
                    property=ProtocolPropertyMappingRef(property=pm.property_name),
                    relationalOperation=ProtocolRelationalOperation(column=pm.column_name),
                )
                for pm in cm.property_mappings
            ]
            class_mappings.append(
                ProtocolRelationalClassMapping(
                    class_=class_path,
                    root=cm.root,
                    mainTable=ProtocolMainTable(schema_=cm.schema_name, table=cm.table_name),
                    propertyMappings=prop_mappings,
                )
            )
    return ProtocolMapping(
        package=_package_path(mapping),
        name=mapping.name,
        classMappings=class_mappings,
    )


def _service_to_protocol(svc: Service) -> ProtocolService:
    exec_proto = ProtocolServiceExecution()
    if isinstance(svc.execution, PureSingleExecution):
        exec_proto = ProtocolServiceExecution(
            _type="pureSingleExecution",
            func=svc.execution.function_path,
            mapping=svc.execution.mapping_path,
            runtime=svc.execution.runtime_path,
        )
    params = [
        ProtocolParameter(
            name=p.name,
            type=_type_path_from_generic(p.type),
            multiplicity=_mult_to_protocol(p.multiplicity),
        )
        for p in svc.parameters
    ]
    return ProtocolService(
        package=_package_path(svc),
        name=svc.name,
        pattern=svc.pattern,
        documentation=svc.documentation,
        execution=exec_proto,
        parameters=params,
    )


def to_protocol(model: PureModel) -> PureModelContextData:
    """Convert a compiled ``PureModel`` to the protocol ``PureModelContextData``."""
    elements: list[ProtocolPackageableElement] = []

    # Collect property ids that belong to associations so we can exclude them
    # from class serialization (they live on the association element instead).
    assoc_prop_ids: set[int] = set()
    for assoc in model._associations.values():
        for p in assoc.properties:
            assoc_prop_ids.add(id(p))

    # Collect milestoning-generated property ids so we can exclude them too
    # (they are auto-injected by the compiler based on stereotypes).
    milestoning_prop_ids: set[int] = set()
    for cls in model._classes.values():
        if cls.milestoning is not None:
            for p in cls.milestoning.generated_properties:
                milestoning_prop_ids.add(id(p))

    for cls in model._classes.values():
        elements.append(_class_to_protocol(cls, assoc_prop_ids, milestoning_prop_ids))

    for enum in model._enumerations.values():
        elements.append(_enumeration_to_protocol(enum))

    for assoc in model._associations.values():
        elements.append(_association_to_protocol(assoc))

    for func_list in model._functions.values():
        for func in func_list:
            elements.append(_function_to_protocol(func))

    for prof in model._profiles.values():
        elements.append(_profile_to_protocol(prof))

    for mapping in model._mappings.values():
        elements.append(_mapping_to_protocol(mapping))

    for svc in model._services.values():
        elements.append(_service_to_protocol(svc))

    return PureModelContextData(elements=elements)


# ============================================================================
# Helpers — Protocol -> M3 (unlinked elements for the compiler)
# ============================================================================


def _mult_from_protocol(pm: ProtocolMultiplicity) -> Multiplicity:
    return Multiplicity(lower_bound=pm.lowerBound, upper_bound=pm.upperBound)


def _stereotype_ptr_from_protocol(sp: ProtocolStereotypePtr) -> StereotypePtr:
    return StereotypePtr(profile=sp.profile, value=sp.value)


def _tagged_value_from_protocol(tv: ProtocolTaggedValue) -> TaggedValue:
    return TaggedValue(
        tag=TagPtr(profile=tv.tag.profile, value=tv.tag.value),
        value=tv.value,
    )


def _full_path(package: str, name: str) -> str:
    """Re-create the full ``package::name`` path from protocol fields."""
    if package:
        return f"{package}::{name}"
    return name


def _property_from_protocol(pp: ProtocolProperty) -> Property:
    return Property(
        name=pp.name,
        generic_type=UnresolvedGenericType(type_path=pp.type),
        multiplicity=_mult_from_protocol(pp.multiplicity),
        stereotypes=[_stereotype_ptr_from_protocol(s) for s in pp.stereotypes],
        tagged_values=[_tagged_value_from_protocol(tv) for tv in pp.taggedValues],
    )


# ============================================================================
# from_protocol — PureModelContextData -> list[PackageableElement]
# ============================================================================


def _class_from_protocol(pc: ProtocolClass) -> Class:
    generalizations = [Generalization(general=UnresolvedGenericType(type_path=st)) for st in pc.superTypes]
    constraints = [Constraint(name=c.name) for c in pc.constraints]
    return Class(
        name=_full_path(pc.package, pc.name),
        properties=[_property_from_protocol(p) for p in pc.properties],
        generalizations=generalizations,
        stereotypes=[_stereotype_ptr_from_protocol(s) for s in pc.stereotypes],
        tagged_values=[_tagged_value_from_protocol(tv) for tv in pc.taggedValues],
        constraints=constraints,
    )


def _enumeration_from_protocol(pe: ProtocolEnumeration) -> Enumeration:
    return Enumeration(
        name=_full_path(pe.package, pe.name),
        values=[
            EnumValue(
                name=v.value,
                stereotypes=[_stereotype_ptr_from_protocol(s) for s in v.stereotypes],
                tagged_values=[_tagged_value_from_protocol(tv) for tv in v.taggedValues],
            )
            for v in pe.values
        ],
        stereotypes=[_stereotype_ptr_from_protocol(s) for s in pe.stereotypes],
        tagged_values=[_tagged_value_from_protocol(tv) for tv in pe.taggedValues],
    )


def _association_from_protocol(pa: ProtocolAssociation) -> Association:
    return Association(
        name=_full_path(pa.package, pa.name),
        properties=[_property_from_protocol(p) for p in pa.properties],
        stereotypes=[_stereotype_ptr_from_protocol(s) for s in pa.stereotypes],
        tagged_values=[_tagged_value_from_protocol(tv) for tv in pa.taggedValues],
    )


def _function_from_protocol(pf: ProtocolFunction) -> ConcreteFunctionDefinition:
    params = [
        VariableExpression(
            name=p.name,
            generic_type=UnresolvedGenericType(type_path=p.type),
            multiplicity=_mult_from_protocol(p.multiplicity),
        )
        for p in pf.parameters
    ]
    return ConcreteFunctionDefinition(
        name=_full_path(pf.package, pf.name),
        function_type=FunctionType(
            parameters=params,
            return_type=UnresolvedGenericType(type_path=pf.returnType),
            return_multiplicity=_mult_from_protocol(pf.returnMultiplicity),
        ),
    )


def _profile_from_protocol(pp: ProtocolProfile) -> Profile:
    prof = Profile(
        name=_full_path(pp.package, pp.name),
        stereotypes=[Stereotype(value=s) for s in pp.stereotypes],
        tags=[Tag(value=t) for t in pp.tags],
    )
    # Link owners
    for s in prof.stereotypes:
        s.owner = prof
    for t in prof.tags:
        t.owner = prof
    return prof


def _mapping_from_protocol(pm: ProtocolMapping) -> Mapping:
    class_mappings = []
    for pcm in pm.classMappings:
        prop_mappings = [
            PropertyMapping(
                property_name=rpm.property.property,
                column_name=rpm.relationalOperation.column,
            )
            for rpm in pcm.propertyMappings
        ]
        class_mappings.append(
            RelationalClassMapping(
                target_class=UnresolvedGenericType(type_path=pcm.class_),
                mapping_class="Relational",
                root=pcm.root,
                table_name=pcm.mainTable.table,
                schema_name=pcm.mainTable.schema_,
                property_mappings=prop_mappings,
            )
        )
    return Mapping(
        name=_full_path(pm.package, pm.name),
        class_mappings=class_mappings,
    )


def _service_from_protocol(ps: ProtocolService) -> Service:
    execution = PureSingleExecution(
        function_path=ps.execution.func,
        mapping_path=ps.execution.mapping,
        runtime_path=ps.execution.runtime,
    )
    params = [
        ServiceParameter(
            name=p.name,
            type=UnresolvedGenericType(type_path=p.type),
            multiplicity=_mult_from_protocol(p.multiplicity),
        )
        for p in ps.parameters
    ]
    return Service(
        name=_full_path(ps.package, ps.name),
        pattern=ps.pattern,
        documentation=ps.documentation,
        execution=execution,
        parameters=params,
    )


def from_protocol(data: PureModelContextData) -> list[PackageableElement]:
    """Convert protocol ``PureModelContextData`` back to unlinked elements.

    The returned elements use ``UnresolvedGenericType`` for type references,
    making them suitable as input to ``PureCompiler.compile()``.

    Unknown element types are silently skipped with a warning log.
    """
    elements: list[PackageableElement] = []
    for pe in data.elements:
        if isinstance(pe, ProtocolClass):
            elements.append(_class_from_protocol(pe))
        elif isinstance(pe, ProtocolEnumeration):
            elements.append(_enumeration_from_protocol(pe))
        elif isinstance(pe, ProtocolAssociation):
            elements.append(_association_from_protocol(pe))
        elif isinstance(pe, ProtocolFunction):
            elements.append(_function_from_protocol(pe))
        elif isinstance(pe, ProtocolProfile):
            elements.append(_profile_from_protocol(pe))
        elif isinstance(pe, ProtocolMapping):
            elements.append(_mapping_from_protocol(pe))
        elif isinstance(pe, ProtocolService):
            elements.append(_service_from_protocol(pe))
        else:
            logger.warning(
                "Skipping unknown protocol element type: %s (name=%s)",
                pe._type,
                pe.name,
            )
    return elements


# ============================================================================
# JSON convenience functions
# ============================================================================


def to_json(model: PureModel, *, indent: int | None = 2) -> str:
    """Serialize a compiled ``PureModel`` to a JSON string."""
    pmcd = to_protocol(model)
    return json.dumps(pmcd.to_dict(), indent=indent)


def from_json(json_str: str) -> PureModelContextData:
    """Deserialize a JSON string into a ``PureModelContextData``."""
    raw = json.loads(json_str)
    return PureModelContextData.from_dict(raw)


# ============================================================================
# High-level loading / compilation helpers
# ============================================================================


def compile_protocol(data: PureModelContextData) -> PureModel:
    """Convert protocol data to M3 elements and compile in one step.

    This is a convenience wrapper combining ``from_protocol`` and
    ``PureCompiler.compile``.
    """
    from legend.compiler.compiler import PureCompiler

    elements = from_protocol(data)
    return PureCompiler().compile(elements)


def load_model_from_dict(data: dict[str, Any]) -> PureModel:
    """Deserialize a raw JSON dict to ``PureModelContextData`` and compile.

    Args:
        data: A dict matching the Legend protocol JSON structure (with
            ``_type``, ``serializer``, ``elements`` keys).

    Returns:
        A fully compiled ``PureModel``.
    """
    pmcd = PureModelContextData.from_dict(data)
    return compile_protocol(pmcd)


def load_model_from_file(path: str) -> PureModel:
    """Read a Legend protocol JSON file and compile it to a ``PureModel``.

    Args:
        path: Filesystem path to a JSON file.

    Returns:
        A fully compiled ``PureModel``.

    Raises:
        FileNotFoundError: If *path* does not exist.
        json.JSONDecodeError: If the file is not valid JSON.
    """
    with open(path, encoding="utf-8") as fh:
        raw = json.load(fh)
    return load_model_from_dict(raw)


def load_model_from_url(url: str) -> PureModel:
    """Fetch Legend protocol JSON from a URL and compile it.

    Uses :mod:`urllib` so no extra dependencies are required.  This is
    handy for loading models directly from the Legend SDLC API.

    Args:
        url: HTTP(S) URL that returns protocol JSON.

    Returns:
        A fully compiled ``PureModel``.

    Raises:
        urllib.error.URLError: On network errors.
        json.JSONDecodeError: If the response is not valid JSON.
    """
    with urllib.request.urlopen(url) as resp:  # noqa: S310
        raw = json.loads(resp.read().decode("utf-8"))
    return load_model_from_dict(raw)


def merge_models(*models: PureModel) -> PureModel:
    """Merge multiple compiled ``PureModel`` instances into one.

    Each input model is serialized to protocol form, then all elements are
    combined into a single ``PureModelContextData`` and compiled together.
    This is useful when you have a base model and extension models that
    should be composed into a single graph.

    Args:
        models: One or more compiled ``PureModel`` instances.

    Returns:
        A new ``PureModel`` containing all elements from every input model.

    Raises:
        ValueError: If no models are provided.
    """
    if not models:
        raise ValueError("merge_models requires at least one model")

    all_elements: list[ProtocolPackageableElement] = []
    for model in models:
        pmcd = to_protocol(model)
        all_elements.extend(pmcd.elements)

    merged_pmcd = PureModelContextData(elements=all_elements)
    return compile_protocol(merged_pmcd)


# ============================================================================
# SDLC / Depot convenience helpers
# ============================================================================


def from_sdlc_json(json_str: str) -> PureModel:
    """Load a PureModel from an SDLC-format JSON string.

    The SDLC format is ``PureModelContextData`` with ``_type``, ``serializer``,
    ``origin``, and ``elements``. Some SDLC endpoints may also wrap elements in
    an ``entities`` key or use slightly different field names. This function
    handles both variants.

    Args:
        json_str: A JSON string in SDLC PureModelContextData format.

    Returns:
        A fully compiled ``PureModel``.

    Raises:
        json.JSONDecodeError: If the string is not valid JSON.
    """
    raw = json.loads(json_str)

    # Some SDLC endpoints return {"entities": [...]} instead of {"elements": [...]}
    if "entities" in raw and "elements" not in raw:
        # Each entity is {"path": "...", "content": {...}} or just a plain element dict
        entities = raw["entities"]
        elements = []
        for entity in entities:
            if isinstance(entity, dict) and "content" in entity:
                elements.append(entity["content"])
            else:
                elements.append(entity)
        raw["elements"] = elements

    pmcd = PureModelContextData.from_dict(raw)
    return compile_protocol(pmcd)


def from_depot_entities(entities: list[dict]) -> PureModel:
    """Load a PureModel from a list of Depot entity dicts.

    Legend Depot returns entities individually, each with structure::

        {"groupId": "...", "artifactId": "...", "versionId": "...",
         "entity": {"path": "my::pkg::MyClass", "content": {...}}}

    Or sometimes just the content dict directly.

    Args:
        entities: A list of entity dicts from the Depot API.

    Returns:
        A fully compiled ``PureModel``.
    """
    elements: list[dict[str, Any]] = []
    for entity in entities:
        if isinstance(entity, dict):
            # Depot wraps: {"entity": {"path": ..., "content": {...}}}
            if "entity" in entity:
                inner = entity["entity"]
                if isinstance(inner, dict) and "content" in inner:
                    elements.append(inner["content"])
                else:
                    elements.append(inner)
            elif "content" in entity:
                elements.append(entity["content"])
            elif "_type" in entity:
                # Already a raw element dict
                elements.append(entity)

    pmcd = PureModelContextData.from_dict({"_type": "data", "serializer": {}, "elements": elements})
    return compile_protocol(pmcd)
