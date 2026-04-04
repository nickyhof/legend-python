from legend.core.m3.generic_types import Generalization
from legend.core.m3.graph import PureModel
from legend.core.m3.multiplicity import PURE_ONE
from legend.core.m3.properties import Property
from legend.core.m3.types import Class, Enumeration, EnumValue, make_generic_type


def test_primitive_type_hierarchy():
    model = PureModel()
    integer = model.get_primitive_type("Integer")
    number = model.get_primitive_type("Number")
    string = model.get_primitive_type("String")

    assert integer.is_subtype_of(number)
    assert integer.is_subtype_of(model.any_type)
    assert not integer.is_subtype_of(string)
    assert not string.is_subtype_of(number)

    # Date hierarchy
    dt = model.get_primitive_type("DateTime")
    sd = model.get_primitive_type("StrictDate")
    date = model.get_primitive_type("Date")
    assert dt.is_subtype_of(date)
    assert sd.is_subtype_of(date)
    assert not dt.is_subtype_of(sd)


def test_nil_is_subtype_of_everything():
    model = PureModel()
    nil = model.nil_type
    assert nil.is_subtype_of(model.any_type)
    assert nil.is_subtype_of(model.get_primitive_type("String"))
    assert nil.is_subtype_of(model.get_primitive_type("Integer"))


def test_class_with_properties():
    model = PureModel()
    person = Class(name="Person")
    person.properties.append(
        Property(name="firstName", generic_type=model.string_type(), multiplicity=PURE_ONE, owner=person)
    )
    person.properties.append(
        Property(name="age", generic_type=model.integer_type(), multiplicity=PURE_ONE, owner=person)
    )
    assert len(person.properties) == 2
    assert person.get_property("firstName") is not None
    assert person.get_property("missing") is None


def test_class_inheritance():
    model = PureModel()
    animal = Class(name="Animal")
    animal.properties.append(
        Property(name="name", generic_type=model.string_type(), multiplicity=PURE_ONE, owner=animal)
    )

    dog = Class(
        name="Dog",
        generalizations=[Generalization(general=make_generic_type(animal))],
    )
    dog.properties.append(Property(name="breed", generic_type=model.string_type(), multiplicity=PURE_ONE, owner=dog))

    assert dog.is_subtype_of(animal)
    assert not animal.is_subtype_of(dog)

    all_props = dog.all_properties()
    names = [p.name for p in all_props]
    assert "breed" in names
    assert "name" in names

    assert dog.get_property("name") is not None


def test_enumeration():
    color = Enumeration(name="Color")
    color.values = [
        EnumValue(name="Red", owner=color),
        EnumValue(name="Green", owner=color),
        EnumValue(name="Blue", owner=color),
    ]
    assert color.get_value("Red") is not None
    assert color.get_value("Yellow") is None
    assert len(color.values) == 3
