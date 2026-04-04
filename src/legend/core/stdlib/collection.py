"""Pure native functions: meta::pure::functions::collection::*

Collection operations: filter, map, fold, find, exists, forAll, sort, etc.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any


def pure_filter(collection: list[Any], predicate: Callable[[Any], bool]) -> list[Any]:
    return [x for x in collection if predicate(x)]


def pure_map(collection: list[Any], fn: Callable[[Any], Any]) -> list[Any]:
    return [fn(x) for x in collection]


def pure_fold(collection: list[Any], fn_or_initial: Any, initial_or_fn: Any = None) -> Any:
    # Support both (collection, fn, initial) and (collection, initial, fn) orderings
    if callable(fn_or_initial):
        fn, initial = fn_or_initial, initial_or_fn
    else:
        initial, fn = fn_or_initial, initial_or_fn
    result = initial
    for item in collection:
        result = fn(item, result)
    return result


def pure_find(collection: list[Any], predicate: Callable[[Any], bool]) -> Any | None:
    for x in collection:
        if predicate(x):
            return x
    return None


def pure_exists(collection: list[Any], predicate: Callable[[Any], bool]) -> bool:
    return any(predicate(x) for x in collection)


def pure_for_all(collection: list[Any], predicate: Callable[[Any], bool]) -> bool:
    return all(predicate(x) for x in collection)


def pure_sort(collection: list[Any], key_fn: Callable[[Any], Any] | None = None) -> list[Any]:
    if key_fn is not None:
        return sorted(collection, key=key_fn)
    return sorted(collection)


def pure_size(collection: list[Any]) -> int:
    return len(collection)


def pure_is_empty(collection: Any) -> bool:
    if collection is None:
        return True
    if isinstance(collection, list):
        return len(collection) == 0
    return False


def pure_is_not_empty(collection: Any) -> bool:
    return not pure_is_empty(collection)


def pure_first(collection: list[Any]) -> Any | None:
    return collection[0] if collection else None


def pure_last(collection: list[Any]) -> Any | None:
    return collection[-1] if collection else None


def pure_at(collection: list[Any], index: int) -> Any:
    return collection[index]


def pure_take(collection: list[Any], count: int) -> list[Any]:
    return collection[:count]


def pure_drop(collection: list[Any], count: int) -> list[Any]:
    return collection[count:]


def pure_slice(collection: list[Any], start: int, end: int) -> list[Any]:
    return collection[start:end]


def pure_reverse(collection: list[Any]) -> list[Any]:
    return list(reversed(collection))


def pure_distinct(collection: list[Any]) -> list[Any]:
    seen: set[Any] = set()
    result: list[Any] = []
    for x in collection:
        key = id(x) if not isinstance(x, (str, int, float, bool)) else x
        if key not in seen:
            seen.add(key)
            result.append(x)
    return result


def pure_concatenate(c1: list[Any], c2: list[Any]) -> list[Any]:
    return c1 + c2


def pure_zip(c1: list[Any], c2: list[Any]) -> list[tuple[Any, Any]]:
    return list(zip(c1, c2))


def pure_range(start: int, stop: int, step: int = 1) -> list[int]:
    return list(range(start, stop, step))


def pure_remove_duplicates(collection: list[Any], key_fn: Callable[[Any], Any] | None = None) -> list[Any]:
    seen: set[Any] = set()
    result: list[Any] = []
    for x in collection:
        k = key_fn(x) if key_fn else x
        if k not in seen:
            seen.add(k)
            result.append(x)
    return result


def pure_index_of_collection(collection: list[Any], element: Any) -> int:
    """indexOf(collection, element) — returns index or -1 if not found."""
    try:
        return collection.index(element)
    except ValueError:
        return -1


def pure_contains_collection(collection: list[Any], element: Any) -> bool:
    """contains(collection, element) — True if element is in collection."""
    return element in collection


def pure_flatten(collection: list[Any]) -> list[Any]:
    """flatten(collection) — flattens one level of nesting."""
    result: list[Any] = []
    for item in collection:
        if isinstance(item, list):
            result.extend(item)
        else:
            result.append(item)
    return result


def pure_contains_all(collection: list[Any], elements: list[Any]) -> bool:
    """containsAll(collection, elements) — True if all elements are in collection."""
    return all(e in collection for e in elements)


def pure_contains_any(collection: list[Any], elements: list[Any]) -> bool:
    """containsAny(collection, elements) — True if any element is in collection."""
    return any(e in collection for e in elements)


def pure_union(c1: list[Any], c2: list[Any]) -> list[Any]:
    """union(c1, c2) — combined unique elements preserving order."""
    seen: set[Any] = set()
    result: list[Any] = []
    for x in c1 + c2:
        key = id(x) if not isinstance(x, (str, int, float, bool)) else x
        if key not in seen:
            seen.add(key)
            result.append(x)
    return result


def pure_intersection(c1: list[Any], c2: list[Any]) -> list[Any]:
    """intersection(c1, c2) — elements in both."""
    s2 = set(c2)
    return [x for x in c1 if x in s2]


def pure_except(c1: list[Any], c2: list[Any]) -> list[Any]:
    """except(c1, c2) — elements in c1 but not c2."""
    s2 = set(c2)
    return [x for x in c1 if x not in s2]


def pure_pair(a: Any, b: Any) -> tuple[Any, Any]:
    """pair(a, b) — creates a pair (2-element tuple)."""
    return (a, b)


def pure_list(collection: list[Any]) -> list[Any]:
    """list(collection) — wraps in a list (identity for lists)."""
    return list(collection)


def pure_make_string(collection: list[Any], separator: str) -> str:
    """makeString(collection, separator) — joins elements as strings."""
    return separator.join(str(x) for x in collection)
