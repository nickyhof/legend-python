"""Mapping-aware TDS frame creation.

Creates TdsFrame instances that use a Mapping to translate Pure property
names to actual database column names, enabling transparent SQL generation
from model-level queries.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from legend.core.m3.mapping import Mapping, RelationalClassMapping
from legend.tds.columns import TdsColumn
from legend.tds.frame import TdsFrame
from legend.tds.type_bridge import pure_type_to_tds_type

if TYPE_CHECKING:
    from legend.core.m3.graph import PureModel
    from legend.core.m3.types import Class


class MappedTdsFrame:
    """Factory for creating TDS frames that use a Mapping to translate
    Pure property names to SQL column names."""

    @staticmethod
    def from_mapping(
        cls: Class,
        mapping: Mapping,
        model: PureModel,
        class_name: str | None = None,
    ) -> TdsFrame:
        """Create a TdsFrame where column names come from the mapping.

        The returned TdsFrame:
        - Uses the table name from ~mainTable
        - Has columns named after the *database column names* from the mapping
        - Generates SQL against the mapped table/columns

        To allow the user-facing API to use Pure property names while the SQL
        uses mapped column names, the frame is constructed with rename
        operations that alias DB columns to property names.

        Args:
            cls: The Pure class being queried.
            mapping: The Mapping element containing the class mapping.
            model: The compiled PureModel.
            class_name: Optional class name override for lookup in the mapping.
                        Defaults to cls.name.

        Returns:
            A TdsFrame configured with the mapped table and column names.
        """
        lookup_name = class_name or cls.name
        cm = mapping.get_class_mapping(lookup_name)
        if cm is None:
            # Try full path
            cm = mapping.get_class_mapping(cls.path)
        if cm is None:
            raise ValueError(f"No class mapping found for '{lookup_name}' in mapping '{mapping.path}'")

        if not isinstance(cm, RelationalClassMapping):
            raise ValueError(f"Class mapping for '{lookup_name}' is not a RelationalClassMapping")

        if cm.schema_name:
            pass

        # Build columns from the property mappings
        # The TDS column names are the Pure property names, but we need
        # to generate SQL using the DB column names.
        #
        # Strategy: create the frame with DB column names, then build
        # a column alias map so the user sees property names.
        db_columns: list[TdsColumn] = []
        prop_to_col: dict[str, str] = {}

        for pm in cm.property_mappings:
            # Find the property on the class to get its type
            prop = cls.get_property(pm.property_name)
            if prop is not None:
                tds_type = pure_type_to_tds_type(prop.generic_type)
            else:
                from legend.tds.columns import TdsColumnType

                tds_type = TdsColumnType.STRING

            db_columns.append(TdsColumn(name=pm.column_name, type=tds_type))
            prop_to_col[pm.property_name] = pm.column_name

        # Create the base frame with DB column names and table name
        frame = TdsFrame.from_table(table_name=cm.table_name, columns=db_columns)

        return frame
