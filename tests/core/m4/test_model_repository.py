import pytest

from legend.core.m4 import DynamicCoreInstance, ModelRepository


class _StubClassifier:
    @property
    def name(self) -> str:
        return "Classifier"

    @property
    def classifier(self):  # type: ignore[override]
        return self

    @property
    def source_information(self):  # type: ignore[override]
        return None

    def get_value_for_meta_property_to_one(self, key: str):  # type: ignore[override]
        return None

    def get_value_for_meta_property_to_many(self, key: str):  # type: ignore[override]
        return []

    def get_keys(self):  # type: ignore[override]
        return []


def test_add_and_get_top_level():
    repo = ModelRepository()
    classifier = _StubClassifier()
    inst = DynamicCoreInstance("Root", classifier)
    repo.add_top_level("Root", inst)
    assert repo.get_top_level("Root") is inst
    assert repo.get_top_level("missing") is None


def test_duplicate_top_level_raises():
    repo = ModelRepository()
    classifier = _StubClassifier()
    inst = DynamicCoreInstance("Root", classifier)
    repo.add_top_level("Root", inst)
    with pytest.raises(ValueError, match="already registered"):
        repo.add_top_level("Root", inst)


def test_next_id():
    repo = ModelRepository()
    assert repo.next_id() == 0
    assert repo.next_id() == 1
    assert repo.next_id() == 2
