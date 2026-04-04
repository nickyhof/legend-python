from legend.core.stdlib.string import (
    pure_contains,
    pure_ends_with,
    pure_index_of,
    pure_join_strings,
    pure_length,
    pure_parse_boolean,
    pure_parse_float,
    pure_parse_integer,
    pure_plus_string,
    pure_replace,
    pure_split,
    pure_starts_with,
    pure_substring,
    pure_to_lower,
    pure_to_string,
    pure_to_upper,
    pure_trim,
)


def test_plus_string():
    assert pure_plus_string(["Hello", ", ", "World"]) == "Hello, World"


def test_starts_with():
    assert pure_starts_with("Hello", "He")
    assert not pure_starts_with("Hello", "lo")


def test_ends_with():
    assert pure_ends_with("Hello", "lo")
    assert not pure_ends_with("Hello", "He")


def test_contains():
    assert pure_contains("Hello World", "World")
    assert not pure_contains("Hello World", "xyz")


def test_length():
    assert pure_length("Hello") == 5
    assert pure_length("") == 0


def test_case():
    assert pure_to_upper("hello") == "HELLO"
    assert pure_to_lower("HELLO") == "hello"


def test_trim():
    assert pure_trim("  hello  ") == "hello"


def test_substring():
    assert pure_substring("Hello", 1) == "ello"
    assert pure_substring("Hello", 1, 3) == "el"


def test_index_of():
    assert pure_index_of("Hello", "ll") == 2
    assert pure_index_of("Hello", "xyz") == -1


def test_split_join():
    assert pure_split("a,b,c", ",") == ["a", "b", "c"]
    assert pure_join_strings(["a", "b", "c"], "-") == "a-b-c"


def test_replace():
    assert pure_replace("Hello World", "World", "Python") == "Hello Python"


def test_parse_integer():
    assert pure_parse_integer("42") == 42


def test_parse_float():
    assert pure_parse_float("3.14") == 3.14
    assert pure_parse_float("42") == 42.0


def test_parse_boolean():
    assert pure_parse_boolean("true") is True
    assert pure_parse_boolean("True") is True
    assert pure_parse_boolean("false") is False


def test_to_string():
    assert pure_to_string(42) == "42"
    assert pure_to_string(3.14) == "3.14"
    assert pure_to_string(True) == "True"
