from __future__ import annotations

import itertools
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from legend.core.m4.core_instance import CoreInstance


class ModelRepository:
    """Central registry for all model elements. Manages top-level packages and ID generation."""

    def __init__(self) -> None:
        self._top_levels: dict[str, CoreInstance] = {}
        self._id_counter = itertools.count(0)

    def next_id(self) -> int:
        return next(self._id_counter)

    def get_top_level(self, name: str) -> CoreInstance | None:
        return self._top_levels.get(name)

    def add_top_level(self, name: str, instance: CoreInstance) -> None:
        if name in self._top_levels:
            raise ValueError(f"Top-level element '{name}' already registered")
        self._top_levels[name] = instance

    def get_top_levels(self) -> dict[str, CoreInstance]:
        return dict(self._top_levels)

    def resolve_path(self, path: str) -> CoreInstance | None:
        """Resolve a '::'-separated path like 'meta::pure::metamodel::type::Class'."""
        parts = path.split("::")
        current = self._top_levels.get(parts[0])
        if current is None:
            return None
        for part in parts[1:]:
            children = current.get_value_for_meta_property_to_many("children")
            found = None
            for child in children:
                if child.name == part:
                    found = child
                    break
            if found is None:
                return None
            current = found
        return current
