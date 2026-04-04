from legend.core.m3.multiplicity import (
    ONE_MANY,
    PURE_ONE,
    ZERO_MANY,
    ZERO_ONE,
    Multiplicity,
)


def test_multiplicity_str():
    assert str(PURE_ONE) == "[1]"
    assert str(ZERO_ONE) == "[0..1]"
    assert str(ZERO_MANY) == "[*]"
    assert str(ONE_MANY) == "[1..*]"
    assert str(Multiplicity(2, 5)) == "[2..5]"


def test_is_one():
    assert PURE_ONE.is_one
    assert not ZERO_ONE.is_one
    assert not ZERO_MANY.is_one


def test_is_optional():
    assert ZERO_ONE.is_optional
    assert not PURE_ONE.is_optional
    assert not ZERO_MANY.is_optional


def test_is_many():
    assert ZERO_MANY.is_many
    assert ONE_MANY.is_many
    assert not PURE_ONE.is_many


def test_contains():
    assert PURE_ONE.contains(1)
    assert not PURE_ONE.contains(0)
    assert not PURE_ONE.contains(2)
    assert ZERO_MANY.contains(0)
    assert ZERO_MANY.contains(100)
    assert ZERO_ONE.contains(0)
    assert ZERO_ONE.contains(1)
    assert not ZERO_ONE.contains(2)


def test_is_subtype_of():
    assert PURE_ONE.is_subtype_of(ZERO_MANY)
    assert PURE_ONE.is_subtype_of(ZERO_ONE)
    assert PURE_ONE.is_subtype_of(ONE_MANY)
    assert not ZERO_ONE.is_subtype_of(PURE_ONE)
    assert ZERO_ONE.is_subtype_of(ZERO_MANY)
