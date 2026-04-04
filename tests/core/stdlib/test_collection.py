from legend.core.stdlib.collection import (
    pure_at,
    pure_concatenate,
    pure_contains_collection,
    pure_distinct,
    pure_drop,
    pure_exists,
    pure_filter,
    pure_find,
    pure_first,
    pure_flatten,
    pure_fold,
    pure_for_all,
    pure_index_of_collection,
    pure_is_empty,
    pure_is_not_empty,
    pure_last,
    pure_map,
    pure_range,
    pure_remove_duplicates,
    pure_reverse,
    pure_size,
    pure_slice,
    pure_sort,
    pure_take,
    pure_zip,
)


def test_filter():
    assert pure_filter([1, 2, 3, 4, 5], lambda x: x > 3) == [4, 5]
    assert pure_filter([], lambda x: True) == []


def test_map():
    assert pure_map([1, 2, 3], lambda x: x * 2) == [2, 4, 6]


def test_fold():
    assert pure_fold([1, 2, 3], 0, lambda acc, x: acc + x) == 6


def test_find():
    assert pure_find([1, 2, 3], lambda x: x == 2) == 2
    assert pure_find([1, 2, 3], lambda x: x == 5) is None


def test_exists():
    assert pure_exists([1, 2, 3], lambda x: x == 2)
    assert not pure_exists([1, 2, 3], lambda x: x == 5)


def test_for_all():
    assert pure_for_all([2, 4, 6], lambda x: x % 2 == 0)
    assert not pure_for_all([2, 3, 6], lambda x: x % 2 == 0)


def test_sort():
    assert pure_sort([3, 1, 2]) == [1, 2, 3]
    assert pure_sort(["b", "a", "c"]) == ["a", "b", "c"]


def test_size():
    assert pure_size([1, 2, 3]) == 3
    assert pure_size([]) == 0


def test_is_empty():
    assert pure_is_empty([])
    assert not pure_is_empty([1])


def test_first_last():
    assert pure_first([1, 2, 3]) == 1
    assert pure_last([1, 2, 3]) == 3
    assert pure_first([]) is None
    assert pure_last([]) is None


def test_at():
    assert pure_at([10, 20, 30], 1) == 20


def test_take_drop_slice():
    assert pure_take([1, 2, 3, 4], 2) == [1, 2]
    assert pure_drop([1, 2, 3, 4], 2) == [3, 4]
    assert pure_slice([1, 2, 3, 4], 1, 3) == [2, 3]


def test_reverse():
    assert pure_reverse([1, 2, 3]) == [3, 2, 1]


def test_distinct():
    assert pure_distinct([1, 2, 2, 3, 1]) == [1, 2, 3]


def test_concatenate():
    assert pure_concatenate([1, 2], [3, 4]) == [1, 2, 3, 4]


def test_range():
    assert pure_range(0, 5) == [0, 1, 2, 3, 4]
    assert pure_range(0, 6, 2) == [0, 2, 4]


def test_is_not_empty():
    assert pure_is_not_empty([1])
    assert not pure_is_not_empty([])


def test_index_of_collection():
    assert pure_index_of_collection([10, 20, 30], 20) == 1
    assert pure_index_of_collection([10, 20, 30], 99) == -1


def test_contains_collection():
    assert pure_contains_collection([1, 2, 3], 2)
    assert not pure_contains_collection([1, 2, 3], 5)


def test_flatten():
    assert pure_flatten([[1, 2], [3, 4]]) == [1, 2, 3, 4]
    assert pure_flatten([[1, 2], 3, [4]]) == [1, 2, 3, 4]
    assert pure_flatten([]) == []
    # only one level
    assert pure_flatten([[[1, 2]], [3]]) == [[1, 2], 3]


def test_zip():
    assert pure_zip([1, 2, 3], ["a", "b", "c"]) == [(1, "a"), (2, "b"), (3, "c")]
    assert pure_zip([1, 2], ["a"]) == [(1, "a")]


def test_remove_duplicates():
    assert pure_remove_duplicates([1, 2, 2, 3, 1]) == [1, 2, 3]
    assert pure_remove_duplicates([1, 2, 3], lambda x: x % 2) == [1, 2]
