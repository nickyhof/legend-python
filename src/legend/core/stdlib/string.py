"""Pure native functions: meta::pure::functions::string::*"""

from __future__ import annotations


def pure_plus_string(strings: list[str]) -> str:
    """String concatenation via +"""
    return "".join(strings)


def pure_to_string(value: object) -> str:
    return str(value)


def pure_starts_with(s: str, prefix: str) -> bool:
    return s.startswith(prefix)


def pure_ends_with(s: str, suffix: str) -> bool:
    return s.endswith(suffix)


def pure_contains(s: str, substring: str) -> bool:
    return substring in s


def pure_length(s: str) -> int:
    return len(s)


def pure_to_upper(s: str) -> str:
    return s.upper()


def pure_to_lower(s: str) -> str:
    return s.lower()


def pure_trim(s: str) -> str:
    return s.strip()


def pure_ltrim(s: str) -> str:
    return s.lstrip()


def pure_rtrim(s: str) -> str:
    return s.rstrip()


def pure_substring(s: str, start: int, end: int | None = None) -> str:
    if end is None:
        return s[start:]
    return s[start:end]


def pure_index_of(s: object, substring: object) -> int:
    if isinstance(s, list):
        # Collection indexOf
        try:
            return s.index(substring)
        except ValueError:
            return -1
    return str(s).find(str(substring))


def pure_split(s: str, delimiter: str) -> list[str]:
    return s.split(delimiter)


def pure_join_strings(strings: list[str], separator: str) -> str:
    return separator.join(strings)


def pure_replace(s: str, old: str, new: str) -> str:
    return s.replace(old, new)


def pure_parse_integer(s: str) -> int:
    return int(s)


def pure_parse_float(s: str) -> float:
    return float(s)


def pure_parse_boolean(s: str) -> bool:
    return s.lower() == "true"


def pure_parse_decimal(s: str) -> float:
    return float(s)


def pure_parse_date(s: str) -> object:
    from datetime import date, datetime

    if "T" in s:
        return datetime.fromisoformat(s)
    return date.fromisoformat(s)


def pure_matches(s: str, pattern: str) -> bool:
    import re

    return bool(re.fullmatch(pattern, s))


def pure_is_alpha_numeric(s: str) -> bool:
    return s.isalnum()


def pure_is_digit(s: str) -> bool:
    return s.isdigit()


def pure_last_index_of(s: str, substring: str) -> int:
    return s.rfind(substring)


def pure_chunk(s: str, size: int) -> list[str]:
    return [s[i : i + size] for i in range(0, len(s), size)]


def pure_to_representation(value: object) -> str:
    if isinstance(value, str):
        return f"'{value}'"
    return repr(value)


def pure_format(template: str, args: list[object]) -> str:
    result = template
    for arg in args:
        if isinstance(arg, int):
            result = result.replace("%d", str(arg), 1)
            result = result.replace("%s", str(arg), 1)
        else:
            result = result.replace("%s", str(arg), 1)
    return result


def pure_repeat_string(s: str, count: int) -> str:
    return s * count


def pure_reverse_string(s: str) -> str:
    return s[::-1]


def pure_lpad(s: str, length: int, pad_char: str) -> str:
    return s.rjust(length, pad_char)


def pure_rpad(s: str, length: int, pad_char: str) -> str:
    return s.ljust(length, pad_char)
