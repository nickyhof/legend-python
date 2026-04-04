"""JSON-serializable dataclass types that mirror the Legend protocol format.

These are *protocol* objects — simple data containers for serialization.
They are distinct from the compiled M3 model objects in ``core.m3``.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

# ---------------------------------------------------------------------------
# Multiplicity
# ---------------------------------------------------------------------------


@dataclass
class ProtocolMultiplicity:
    """Multiplicity in protocol form: ``{"lowerBound": 1, "upperBound": 1}``."""

    lowerBound: int = 1
    upperBound: int | None = 1  # None means unbounded (*)

    def to_dict(self) -> dict[str, Any]:
        d: dict[str, Any] = {"lowerBound": self.lowerBound}
        if self.upperBound is not None:
            d["upperBound"] = self.upperBound
        return d

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> ProtocolMultiplicity:
        return cls(
            lowerBound=d.get("lowerBound", 0),
            upperBound=d.get("upperBound"),
        )


# ---------------------------------------------------------------------------
# Stereotype / Tag pointers
# ---------------------------------------------------------------------------


@dataclass
class ProtocolStereotypePtr:
    profile: str = ""
    value: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {"profile": self.profile, "value": self.value}

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> ProtocolStereotypePtr:
        return cls(profile=d["profile"], value=d["value"])


@dataclass
class ProtocolTaggedValue:
    tag: ProtocolTagPtr = field(default_factory=lambda: ProtocolTagPtr())
    value: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {"tag": self.tag.to_dict(), "value": self.value}

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> ProtocolTaggedValue:
        return cls(tag=ProtocolTagPtr.from_dict(d["tag"]), value=d["value"])


@dataclass
class ProtocolTagPtr:
    profile: str = ""
    value: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {"profile": self.profile, "value": self.value}

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> ProtocolTagPtr:
        return cls(profile=d["profile"], value=d["value"])


# ---------------------------------------------------------------------------
# Property
# ---------------------------------------------------------------------------


@dataclass
class ProtocolProperty:
    """A property in protocol form."""

    name: str = ""
    type: str = ""  # fully-qualified type path (e.g. "String", "my::pkg::Person")
    multiplicity: ProtocolMultiplicity = field(default_factory=ProtocolMultiplicity)
    stereotypes: list[ProtocolStereotypePtr] = field(default_factory=list)
    taggedValues: list[ProtocolTaggedValue] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        d: dict[str, Any] = {
            "name": self.name,
            "type": self.type,
            "multiplicity": self.multiplicity.to_dict(),
        }
        if self.stereotypes:
            d["stereotypes"] = [s.to_dict() for s in self.stereotypes]
        if self.taggedValues:
            d["taggedValues"] = [tv.to_dict() for tv in self.taggedValues]
        return d

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> ProtocolProperty:
        return cls(
            name=d["name"],
            type=d["type"],
            multiplicity=ProtocolMultiplicity.from_dict(d["multiplicity"]),
            stereotypes=[ProtocolStereotypePtr.from_dict(s) for s in d.get("stereotypes", [])],
            taggedValues=[ProtocolTaggedValue.from_dict(tv) for tv in d.get("taggedValues", [])],
        )


# ---------------------------------------------------------------------------
# Enum value
# ---------------------------------------------------------------------------


@dataclass
class ProtocolEnumValue:
    value: str = ""
    stereotypes: list[ProtocolStereotypePtr] = field(default_factory=list)
    taggedValues: list[ProtocolTaggedValue] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        d: dict[str, Any] = {"value": self.value}
        if self.stereotypes:
            d["stereotypes"] = [s.to_dict() for s in self.stereotypes]
        if self.taggedValues:
            d["taggedValues"] = [tv.to_dict() for tv in self.taggedValues]
        return d

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> ProtocolEnumValue:
        return cls(
            value=d["value"],
            stereotypes=[ProtocolStereotypePtr.from_dict(s) for s in d.get("stereotypes", [])],
            taggedValues=[ProtocolTaggedValue.from_dict(tv) for tv in d.get("taggedValues", [])],
        )


# ---------------------------------------------------------------------------
# Function parameter
# ---------------------------------------------------------------------------


@dataclass
class ProtocolParameter:
    name: str = ""
    type: str = ""
    multiplicity: ProtocolMultiplicity = field(default_factory=ProtocolMultiplicity)

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "type": self.type,
            "multiplicity": self.multiplicity.to_dict(),
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> ProtocolParameter:
        return cls(
            name=d["name"],
            type=d["type"],
            multiplicity=ProtocolMultiplicity.from_dict(d["multiplicity"]),
        )


# ---------------------------------------------------------------------------
# Packageable elements (polymorphic via _type)
# ---------------------------------------------------------------------------


@dataclass
class ProtocolPackageableElement:
    """Base for all protocol elements. Subclasses set ``_type``."""

    _type: str = ""
    package: str = ""  # e.g. "my::pkg"
    name: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {"_type": self._type, "package": self.package, "name": self.name}

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> ProtocolPackageableElement:
        _type = d.get("_type", "")
        builder = _ELEMENT_DESERIALIZERS.get(_type)
        if builder is not None:
            return builder(d)
        return cls(_type=_type, package=d.get("package", ""), name=d.get("name", ""))


@dataclass
class ProtocolClass(ProtocolPackageableElement):
    properties: list[ProtocolProperty] = field(default_factory=list)
    superTypes: list[str] = field(default_factory=list)
    stereotypes: list[ProtocolStereotypePtr] = field(default_factory=list)
    taggedValues: list[ProtocolTaggedValue] = field(default_factory=list)
    constraints: list[ProtocolConstraint] = field(default_factory=list)

    def __post_init__(self) -> None:
        self._type = "class"

    def to_dict(self) -> dict[str, Any]:
        d = super().to_dict()
        d["properties"] = [p.to_dict() for p in self.properties]
        if self.superTypes:
            d["superTypes"] = self.superTypes
        if self.stereotypes:
            d["stereotypes"] = [s.to_dict() for s in self.stereotypes]
        if self.taggedValues:
            d["taggedValues"] = [tv.to_dict() for tv in self.taggedValues]
        if self.constraints:
            d["constraints"] = [c.to_dict() for c in self.constraints]
        return d

    @classmethod
    def _from_dict(cls, d: dict[str, Any]) -> ProtocolClass:
        return cls(
            package=d.get("package", ""),
            name=d["name"],
            properties=[ProtocolProperty.from_dict(p) for p in d.get("properties", [])],
            superTypes=d.get("superTypes", []),
            stereotypes=[ProtocolStereotypePtr.from_dict(s) for s in d.get("stereotypes", [])],
            taggedValues=[ProtocolTaggedValue.from_dict(tv) for tv in d.get("taggedValues", [])],
            constraints=[ProtocolConstraint.from_dict(c) for c in d.get("constraints", [])],
        )


@dataclass
class ProtocolEnumeration(ProtocolPackageableElement):
    values: list[ProtocolEnumValue] = field(default_factory=list)
    stereotypes: list[ProtocolStereotypePtr] = field(default_factory=list)
    taggedValues: list[ProtocolTaggedValue] = field(default_factory=list)

    def __post_init__(self) -> None:
        self._type = "Enumeration"

    def to_dict(self) -> dict[str, Any]:
        d = super().to_dict()
        d["values"] = [v.to_dict() for v in self.values]
        if self.stereotypes:
            d["stereotypes"] = [s.to_dict() for s in self.stereotypes]
        if self.taggedValues:
            d["taggedValues"] = [tv.to_dict() for tv in self.taggedValues]
        return d

    @classmethod
    def _from_dict(cls, d: dict[str, Any]) -> ProtocolEnumeration:
        return cls(
            package=d.get("package", ""),
            name=d["name"],
            values=[ProtocolEnumValue.from_dict(v) for v in d.get("values", [])],
            stereotypes=[ProtocolStereotypePtr.from_dict(s) for s in d.get("stereotypes", [])],
            taggedValues=[ProtocolTaggedValue.from_dict(tv) for tv in d.get("taggedValues", [])],
        )


@dataclass
class ProtocolAssociation(ProtocolPackageableElement):
    properties: list[ProtocolProperty] = field(default_factory=list)
    stereotypes: list[ProtocolStereotypePtr] = field(default_factory=list)
    taggedValues: list[ProtocolTaggedValue] = field(default_factory=list)

    def __post_init__(self) -> None:
        self._type = "association"

    def to_dict(self) -> dict[str, Any]:
        d = super().to_dict()
        d["properties"] = [p.to_dict() for p in self.properties]
        if self.stereotypes:
            d["stereotypes"] = [s.to_dict() for s in self.stereotypes]
        if self.taggedValues:
            d["taggedValues"] = [tv.to_dict() for tv in self.taggedValues]
        return d

    @classmethod
    def _from_dict(cls, d: dict[str, Any]) -> ProtocolAssociation:
        return cls(
            package=d.get("package", ""),
            name=d["name"],
            properties=[ProtocolProperty.from_dict(p) for p in d.get("properties", [])],
            stereotypes=[ProtocolStereotypePtr.from_dict(s) for s in d.get("stereotypes", [])],
            taggedValues=[ProtocolTaggedValue.from_dict(tv) for tv in d.get("taggedValues", [])],
        )


@dataclass
class ProtocolFunction(ProtocolPackageableElement):
    parameters: list[ProtocolParameter] = field(default_factory=list)
    returnType: str = ""
    returnMultiplicity: ProtocolMultiplicity = field(default_factory=ProtocolMultiplicity)

    def __post_init__(self) -> None:
        self._type = "function"

    def to_dict(self) -> dict[str, Any]:
        d = super().to_dict()
        d["parameters"] = [p.to_dict() for p in self.parameters]
        d["returnType"] = self.returnType
        d["returnMultiplicity"] = self.returnMultiplicity.to_dict()
        return d

    @classmethod
    def _from_dict(cls, d: dict[str, Any]) -> ProtocolFunction:
        return cls(
            package=d.get("package", ""),
            name=d["name"],
            parameters=[ProtocolParameter.from_dict(p) for p in d.get("parameters", [])],
            returnType=d.get("returnType", ""),
            returnMultiplicity=ProtocolMultiplicity.from_dict(
                d.get("returnMultiplicity", {"lowerBound": 1, "upperBound": 1})
            ),
        )


@dataclass
class ProtocolProfile(ProtocolPackageableElement):
    stereotypes: list[str] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        self._type = "profile"

    def to_dict(self) -> dict[str, Any]:
        d = super().to_dict()
        d["stereotypes"] = self.stereotypes
        d["tags"] = self.tags
        return d

    @classmethod
    def _from_dict(cls, d: dict[str, Any]) -> ProtocolProfile:
        return cls(
            package=d.get("package", ""),
            name=d["name"],
            stereotypes=d.get("stereotypes", []),
            tags=d.get("tags", []),
        )


# ---------------------------------------------------------------------------
# Constraint (stored as name only for now)
# ---------------------------------------------------------------------------


@dataclass
class ProtocolConstraint:
    """A constraint on a class — we store the name and raw function definition dict."""

    name: str = ""
    functionDefinition: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        d: dict[str, Any] = {"name": self.name}
        if self.functionDefinition is not None:
            d["functionDefinition"] = self.functionDefinition
        return d

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> ProtocolConstraint:
        return cls(
            name=d.get("name", ""),
            functionDefinition=d.get("functionDefinition"),
        )


# ---------------------------------------------------------------------------
# Mapping protocol types
# ---------------------------------------------------------------------------


@dataclass
class ProtocolPropertyMappingRef:
    """Reference to a property inside a property mapping."""

    property: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {"property": self.property}

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> ProtocolPropertyMappingRef:
        if isinstance(d, str):
            return cls(property=d)
        return cls(property=d.get("property", ""))


@dataclass
class ProtocolRelationalOperation:
    """Column reference in a relational property mapping."""

    column: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {"column": self.column}

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> ProtocolRelationalOperation:
        return cls(column=d.get("column", ""))


@dataclass
class ProtocolRelationalPropertyMapping:
    """Maps a property to a relational column."""

    property: ProtocolPropertyMappingRef = field(default_factory=ProtocolPropertyMappingRef)
    relationalOperation: ProtocolRelationalOperation = field(default_factory=ProtocolRelationalOperation)

    def to_dict(self) -> dict[str, Any]:
        return {
            "property": self.property.to_dict(),
            "relationalOperation": self.relationalOperation.to_dict(),
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> ProtocolRelationalPropertyMapping:
        return cls(
            property=ProtocolPropertyMappingRef.from_dict(d.get("property", {})),
            relationalOperation=ProtocolRelationalOperation.from_dict(d.get("relationalOperation", {})),
        )


@dataclass
class ProtocolMainTable:
    """Table reference with optional schema."""

    schema_: str = ""  # 'schema' is a Python builtin, so use schema_
    table: str = ""

    def to_dict(self) -> dict[str, Any]:
        d: dict[str, Any] = {"table": self.table}
        if self.schema_:
            d["schema"] = self.schema_
        return d

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> ProtocolMainTable:
        return cls(
            schema_=d.get("schema", ""),
            table=d.get("table", ""),
        )


@dataclass
class ProtocolRelationalClassMapping:
    """A relational class mapping within a Mapping element."""

    _type: str = "relational"
    class_: str = ""  # fully qualified class path
    root: bool = True
    mainTable: ProtocolMainTable = field(default_factory=ProtocolMainTable)
    propertyMappings: list[ProtocolRelationalPropertyMapping] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "_type": self._type,
            "class": self.class_,
            "root": self.root,
            "mainTable": self.mainTable.to_dict(),
            "propertyMappings": [pm.to_dict() for pm in self.propertyMappings],
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> ProtocolRelationalClassMapping:
        return cls(
            _type=d.get("_type", "relational"),
            class_=d.get("class", ""),
            root=d.get("root", True),
            mainTable=ProtocolMainTable.from_dict(d.get("mainTable", {})),
            propertyMappings=[ProtocolRelationalPropertyMapping.from_dict(pm) for pm in d.get("propertyMappings", [])],
        )


@dataclass
class ProtocolMapping(ProtocolPackageableElement):
    """A mapping element in protocol form."""

    classMappings: list[ProtocolRelationalClassMapping] = field(default_factory=list)

    def __post_init__(self) -> None:
        self._type = "mapping"

    def to_dict(self) -> dict[str, Any]:
        d = super().to_dict()
        d["classMappings"] = [cm.to_dict() for cm in self.classMappings]
        return d

    @classmethod
    def _from_dict(cls, d: dict[str, Any]) -> ProtocolMapping:
        return cls(
            package=d.get("package", ""),
            name=d["name"],
            classMappings=[ProtocolRelationalClassMapping.from_dict(cm) for cm in d.get("classMappings", [])],
        )


# ---------------------------------------------------------------------------
# Service protocol types
# ---------------------------------------------------------------------------


@dataclass
class ProtocolServiceExecution:
    """Execution definition for a service."""

    _type: str = ""
    func: str = ""
    mapping: str = ""
    runtime: str = ""

    def to_dict(self) -> dict[str, Any]:
        d: dict[str, Any] = {"_type": self._type}
        if self.func:
            d["func"] = self.func
        if self.mapping:
            d["mapping"] = self.mapping
        if self.runtime:
            d["runtime"] = self.runtime
        return d

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> ProtocolServiceExecution:
        return cls(
            _type=d.get("_type", ""),
            func=d.get("func", ""),
            mapping=d.get("mapping", ""),
            runtime=d.get("runtime", ""),
        )


@dataclass
class ProtocolService(ProtocolPackageableElement):
    """A service element in protocol form."""

    pattern: str = ""
    documentation: str = ""
    execution: ProtocolServiceExecution = field(default_factory=ProtocolServiceExecution)
    parameters: list[ProtocolParameter] = field(default_factory=list)

    def __post_init__(self) -> None:
        self._type = "service"

    def to_dict(self) -> dict[str, Any]:
        d = super().to_dict()
        d["pattern"] = self.pattern
        if self.documentation:
            d["documentation"] = self.documentation
        d["execution"] = self.execution.to_dict()
        if self.parameters:
            d["parameters"] = [p.to_dict() for p in self.parameters]
        return d

    @classmethod
    def _from_dict(cls, d: dict[str, Any]) -> ProtocolService:
        return cls(
            package=d.get("package", ""),
            name=d["name"],
            pattern=d.get("pattern", ""),
            documentation=d.get("documentation", ""),
            execution=ProtocolServiceExecution.from_dict(d.get("execution", {})),
            parameters=[ProtocolParameter.from_dict(p) for p in d.get("parameters", [])],
        )


# ---------------------------------------------------------------------------
# Serializer / Origin / SdlcInfo
# ---------------------------------------------------------------------------


@dataclass
class ProtocolSerializer:
    """Protocol serializer metadata."""

    name: str = "pure"
    version: str = "vX_X_X"

    def to_dict(self) -> dict[str, Any]:
        return {"name": self.name, "version": self.version}

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> ProtocolSerializer:
        return cls(name=d.get("name", "pure"), version=d.get("version", "vX_X_X"))


@dataclass
class ProtocolSdlcInfo:
    """SDLC info within an origin pointer."""

    _type: str = "alloy"
    project: str = ""
    version: str = ""

    def to_dict(self) -> dict[str, Any]:
        d: dict[str, Any] = {"_type": self._type}
        if self.project:
            d["project"] = self.project
        if self.version:
            d["version"] = self.version
        return d

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> ProtocolSdlcInfo:
        return cls(
            _type=d.get("_type", "alloy"),
            project=d.get("project", ""),
            version=d.get("version", ""),
        )


@dataclass
class ProtocolOrigin:
    """Origin pointer in PureModelContextData."""

    _type: str = "pointer"
    sdlcInfo: ProtocolSdlcInfo | None = None

    def to_dict(self) -> dict[str, Any]:
        d: dict[str, Any] = {"_type": self._type}
        if self.sdlcInfo is not None:
            d["sdlcInfo"] = self.sdlcInfo.to_dict()
        return d

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> ProtocolOrigin:
        sdlc = d.get("sdlcInfo")
        return cls(
            _type=d.get("_type", "pointer"),
            sdlcInfo=ProtocolSdlcInfo.from_dict(sdlc) if sdlc else None,
        )


# ---------------------------------------------------------------------------
# Dispatch table for deserialization
# ---------------------------------------------------------------------------

_ElementBuilder = Callable[[dict[str, Any]], ProtocolPackageableElement]

_ELEMENT_DESERIALIZERS: dict[str, _ElementBuilder] = {
    "class": ProtocolClass._from_dict,
    "Enumeration": ProtocolEnumeration._from_dict,
    "association": ProtocolAssociation._from_dict,
    "function": ProtocolFunction._from_dict,
    "profile": ProtocolProfile._from_dict,
    "mapping": ProtocolMapping._from_dict,
    "service": ProtocolService._from_dict,
}


# ---------------------------------------------------------------------------
# Top-level container
# ---------------------------------------------------------------------------


@dataclass
class PureModelContextData:
    """Top-level container — mirrors Legend's ``PureModelContextData`` JSON."""

    _type: str = "data"
    serializer: dict[str, Any] = field(default_factory=lambda: {"name": "pure", "version": "vX_X_X"})
    origin: dict[str, Any] = field(default_factory=dict)
    elements: list[ProtocolPackageableElement] = field(default_factory=list)
    # Typed alternatives (populated from from_dict, but the raw dicts are kept for
    # backward compatibility with existing code that accesses .serializer / .origin)
    serializer_obj: ProtocolSerializer | None = field(default=None, repr=False)
    origin_obj: ProtocolOrigin | None = field(default=None, repr=False)

    def to_dict(self) -> dict[str, Any]:
        return {
            "_type": self._type,
            "serializer": self.serializer,
            "origin": self.origin,
            "elements": [e.to_dict() for e in self.elements],
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> PureModelContextData:
        raw_serializer = d.get("serializer", {"name": "pure", "version": "vX_X_X"})
        raw_origin = d.get("origin", {})
        serializer_obj = ProtocolSerializer.from_dict(raw_serializer) if raw_serializer else None
        origin_obj = ProtocolOrigin.from_dict(raw_origin) if raw_origin else None
        return cls(
            _type=d.get("_type", "data"),
            serializer=raw_serializer,
            origin=raw_origin,
            elements=[ProtocolPackageableElement.from_dict(e) for e in d.get("elements", [])],
            serializer_obj=serializer_obj,
            origin_obj=origin_obj,
        )
