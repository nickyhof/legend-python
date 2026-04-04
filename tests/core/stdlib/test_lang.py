import pytest

from legend.core.stdlib.lang import (
    pure_cast,
    pure_compare,
    pure_equal,
    pure_if,
    pure_is_empty_optional,
    pure_is_not_empty_optional,
    pure_let,
    pure_to_one,
    pure_to_one_many,
)


def test_if():
    assert pure_if(True, lambda: 1, lambda: 2) == 1
    assert pure_if(False, lambda: 1, lambda: 2) == 2


def test_let():
    assert pure_let(42) == 42


def test_cast():
    assert pure_cast(42, int) == 42
    with pytest.raises(TypeError):
        pure_cast("hello", int)


def test_to_one():
    assert pure_to_one([42]) == 42
    with pytest.raises(ValueError):
        pure_to_one([])
    with pytest.raises(ValueError):
        pure_to_one([1, 2])


def test_to_one_many():
    assert pure_to_one_many([1, 2]) == [1, 2]
    assert pure_to_one_many([1]) == [1]
    with pytest.raises(ValueError):
        pure_to_one_many([])


def test_equal():
    assert pure_equal(1, 1) is True
    assert pure_equal(1, 2) is False
    assert pure_equal("abc", "abc") is True
    assert pure_equal("abc", "def") is False


def test_compare():
    assert pure_compare(1, 2) == -1
    assert pure_compare(2, 1) == 1
    assert pure_compare(1, 1) == 0
    assert pure_compare("a", "b") == -1


def test_is_empty_optional():
    assert pure_is_empty_optional(None) is True
    assert pure_is_empty_optional([]) is True
    assert pure_is_empty_optional([1]) is False
    assert pure_is_empty_optional(0) is False
    assert pure_is_empty_optional("") is False


def test_is_not_empty_optional():
    assert pure_is_not_empty_optional(None) is False
    assert pure_is_not_empty_optional([]) is False
    assert pure_is_not_empty_optional([1]) is True
    assert pure_is_not_empty_optional(42) is True
