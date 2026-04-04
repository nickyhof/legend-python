"""Pure-to-relational mapping metamodel.

Defines how Pure classes map to relational database tables, enabling
automatic SQL generation from model-level queries.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from legend.core.m3.generic_types import GenericType
from legend.core.m3.packages import PackageableElement

if TYPE_CHECKING:
    from legend.core.m4.source_information import SourceInformation


@dataclass
class PropertyMapping:
    """Maps a Pure property name to a database column name."""

    property_name: str  # Pure property name
    column_name: str  # Database column name
    transform: str | None = None  # optional SQL transform expression


@dataclass
class ClassMapping:
    """Base class for class mappings within a Mapping element."""

    target_class: GenericType  # The Pure class being mapped (unresolved initially)
    mapping_class: str  # discriminator for type of mapping (e.g. "Relational")
    root: bool = True  # is this the root mapping for the class?
    source_information: SourceInformation | None = field(default=None, repr=False)


@dataclass
class RelationalClassMapping(ClassMapping):
    """Maps a Pure class to a relational database table."""

    table_name: str = ""  # The database table
    schema_name: str = ""  # optional schema
    property_mappings: list[PropertyMapping] = field(default_factory=list)


@dataclass
class AssociationMapping:
    """Maps a Pure association to relational join conditions."""

    association: GenericType
    property_mappings: list[PropertyMapping] = field(default_factory=list)
    source_information: SourceInformation | None = field(default=None, repr=False)


@dataclass
class Mapping(PackageableElement):
    """A Pure Mapping element defining class-to-table mappings."""

    class_mappings: list[ClassMapping] = field(default_factory=list)
    association_mappings: list[AssociationMapping] = field(default_factory=list)

    def get_class_mapping(self, class_name: str) -> ClassMapping | None:
        """Find the root class mapping for a given class name (simple or qualified)."""
        for cm in self.class_mappings:
            if cm.root:
                # Check by raw_type name or path if resolved
                if cm.target_class.raw_type is not None:
                    rt = cm.target_class.raw_type
                    if rt.name == class_name or rt.path == class_name:
                        return cm
                # Check by unresolved type path
                from legend.language.unresolved import UnresolvedGenericType

                if isinstance(cm.target_class, UnresolvedGenericType):
                    tp = cm.target_class.type_path
                    if tp == class_name or tp.split("::")[-1] == class_name:
                        return cm
        return None
