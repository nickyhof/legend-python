from legend.core.m4 import CoreInstance, DynamicCoreInstance, SourceInformation


class _StubClassifier:
    @property
    def name(self) -> str:
        return "TestClassifier"

    @property
    def classifier(self) -> "CoreInstance":
        return self  # type: ignore[return-value]

    @property
    def source_information(self) -> SourceInformation | None:
        return None

    def get_value_for_meta_property_to_one(self, key: str) -> "CoreInstance | None":
        return None

    def get_value_for_meta_property_to_many(self, key: str) -> list["CoreInstance"]:
        return []

    def get_keys(self) -> list[str]:
        return []


def test_dynamic_core_instance_basic():
    classifier = _StubClassifier()
    inst = DynamicCoreInstance("test", classifier)
    assert inst.name == "test"
    assert inst.classifier is classifier
    assert inst.source_information is None


def test_dynamic_core_instance_properties():
    classifier = _StubClassifier()
    inst = DynamicCoreInstance("test", classifier)

    child = DynamicCoreInstance("child", classifier)
    inst.add_key_value("children", child)
    assert inst.get_value_for_meta_property_to_many("children") == [child]
    assert inst.get_value_for_meta_property_to_one("children") == child

    inst.add_key_value("children", DynamicCoreInstance("child2", classifier))
    assert len(inst.get_value_for_meta_property_to_many("children")) == 2
    assert inst.get_value_for_meta_property_to_one("children") is None  # not exactly 1


def test_dynamic_core_instance_get_keys():
    classifier = _StubClassifier()
    inst = DynamicCoreInstance("test", classifier)
    inst.set_key_values("a", [1])
    inst.set_key_values("b", [2, 3])
    assert sorted(inst.get_keys()) == ["a", "b"]


def test_implements_protocol():
    classifier = _StubClassifier()
    inst = DynamicCoreInstance("test", classifier)
    assert isinstance(inst, CoreInstance)
