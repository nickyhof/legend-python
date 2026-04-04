from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol, runtime_checkable

if TYPE_CHECKING:
    from legend.core.m4.source_information import SourceInformation


@runtime_checkable
class CoreInstance(Protocol):
    """M4 universal node protocol. Every element in the model graph implements this."""

    @property
    def name(self) -> str | None: ...

    @property
    def classifier(self) -> CoreInstance: ...

    @property
    def source_information(self) -> SourceInformation | None: ...

    def get_value_for_meta_property_to_one(self, key: str) -> CoreInstance | None: ...

    def get_value_for_meta_property_to_many(self, key: str) -> list[CoreInstance]: ...

    def get_keys(self) -> list[str]: ...


class DynamicCoreInstance:
    """Mutable property-bag implementation of CoreInstance for user-defined instances (M1)."""

    def __init__(
        self,
        name: str | None,
        classifier: CoreInstance,
        source_information: SourceInformation | None = None,
    ) -> None:
        self._name = name
        self._classifier = classifier
        self._source_information = source_information
        self._properties: dict[str, list[Any]] = {}

    @property
    def name(self) -> str | None:
        return self._name

    @property
    def classifier(self) -> CoreInstance:
        return self._classifier

    @property
    def source_information(self) -> SourceInformation | None:
        return self._source_information

    def get_value_for_meta_property_to_one(self, key: str) -> CoreInstance | None:
        values = self._properties.get(key)
        if values and len(values) == 1:
            return values[0]  # type: ignore[no-any-return]
        return None

    def get_value_for_meta_property_to_many(self, key: str) -> list[CoreInstance]:
        return self._properties.get(key, [])

    def get_keys(self) -> list[str]:
        return list(self._properties.keys())

    def set_key_values(self, key: str, values: list[Any]) -> None:
        self._properties[key] = values

    def add_key_value(self, key: str, value: Any) -> None:
        self._properties.setdefault(key, []).append(value)

    def get_property_value(self, key: str) -> Any:
        values = self._properties.get(key)
        if values is None:
            raise KeyError(f"Property '{key}' not found")
        if len(values) == 1:
            return values[0]
        return values

    def __repr__(self) -> str:
        return f"DynamicCoreInstance(name={self._name!r}, classifier={self._classifier.name!r})"
