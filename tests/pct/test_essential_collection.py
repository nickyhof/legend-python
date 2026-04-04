"""PCT tests for essential / collection functions.

Tests: filter, map, fold, exists, forAll, find,
       at, first, last, indexOf,
       sort, reverse,
       take, drop, slice,
       concatenate, distinct, removeDuplicates, flatten, zip, union,
       intersection, except_, pair, list, range,
       size, isEmpty, isNotEmpty, contains, containsAll, containsAny,
       makeString, joinStrings
"""

from __future__ import annotations

import pytest

from tests.pct.conftest import assert_pure, assert_pure_equals

_PREFIX = "meta::pure::functions::collection"


# ── iteration ────────────────────────────────────────────────────────────────


@pytest.mark.pct(function=f"{_PREFIX}::filter")
class TestFilter:
    def test_filter_integers(self):
        assert_pure_equals(
            """
            function test::go(): Integer[*] { [1, 2, 3, 4, 5]->filter({x | $x > 3}) }
        """,
            [4, 5],
        )

    def test_filter_empty(self):
        assert_pure_equals(
            """
            function test::go(): Integer[*] { [1, 2, 3]->filter({x | $x > 10}) }
        """,
            [],
        )


@pytest.mark.pct(function=f"{_PREFIX}::map")
class TestMap:
    def test_map_double(self):
        assert_pure_equals(
            """
            function test::go(): Integer[*] { [1, 2, 3]->map({x | $x * 2}) }
        """,
            [2, 4, 6],
        )

    def test_map_to_string(self):
        assert_pure_equals(
            """
            function test::go(): Integer[1] {
                ['a', 'bb', 'ccc']->map({s | $s->length()})->fold({x, acc | $x + $acc}, 0)
            }
        """,
            6,
        )


@pytest.mark.pct(function=f"{_PREFIX}::fold")
class TestFold:
    def test_fold_sum(self):
        assert_pure_equals(
            """
            function test::go(): Integer[1] { [1, 2, 3, 4]->fold({x, acc | $x + $acc}, 0) }
        """,
            10,
        )


@pytest.mark.pct(function=f"{_PREFIX}::exists")
class TestExists:
    def test_exists_true(self):
        assert_pure("""
            function test::go(): Boolean[1] { [1, 2, 3]->exists({x | $x == 2}) }
        """)

    def test_exists_false(self):
        assert_pure("""
            function test::go(): Boolean[1] { [1, 2, 3]->exists({x | $x == 5}) == false }
        """)


@pytest.mark.pct(function=f"{_PREFIX}::forAll")
class TestForAll:
    def test_for_all_true(self):
        assert_pure("""
            function test::go(): Boolean[1] { [2, 4, 6]->forAll({x | mod($x, 2) == 0}) }
        """)

    def test_for_all_false(self):
        assert_pure("""
            function test::go(): Boolean[1] { [2, 3, 6]->forAll({x | mod($x, 2) == 0}) == false }
        """)


@pytest.mark.pct(function=f"{_PREFIX}::find")
class TestFind:
    def test_find_exists(self):
        assert_pure_equals(
            """
            function test::go(): Integer[0..1] { [10, 20, 30]->find({x | $x > 15}) }
        """,
            20,
        )


# ── index ────────────────────────────────────────────────────────────────────


@pytest.mark.pct(function=f"{_PREFIX}::at")
class TestAt:
    def test_at(self):
        assert_pure_equals(
            """
            function test::go(): Integer[1] { [10, 20, 30]->at(1) }
        """,
            20,
        )


@pytest.mark.pct(function=f"{_PREFIX}::first")
class TestFirst:
    def test_first(self):
        assert_pure_equals(
            """
            function test::go(): Integer[0..1] { [10, 20, 30]->first() }
        """,
            10,
        )


@pytest.mark.pct(function=f"{_PREFIX}::last")
class TestLast:
    def test_last(self):
        assert_pure_equals(
            """
            function test::go(): Integer[0..1] { [10, 20, 30]->last() }
        """,
            30,
        )


@pytest.mark.pct(function=f"{_PREFIX}::indexOf")
class TestIndexOf:
    def test_index_of(self):
        assert_pure_equals(
            """
            function test::go(): Integer[1] { [10, 20, 30]->indexOf(20) }
        """,
            1,
        )


# ── order ────────────────────────────────────────────────────────────────────


@pytest.mark.pct(function=f"{_PREFIX}::sort")
class TestSort:
    def test_sort_integers(self):
        assert_pure_equals(
            """
            function test::go(): Integer[*] { [3, 1, 2]->sort() }
        """,
            [1, 2, 3],
        )


@pytest.mark.pct(function=f"{_PREFIX}::reverse")
class TestReverse:
    def test_reverse(self):
        assert_pure_equals(
            """
            function test::go(): Integer[*] { [1, 2, 3]->reverse() }
        """,
            [3, 2, 1],
        )


# ── slice ────────────────────────────────────────────────────────────────────


@pytest.mark.pct(function=f"{_PREFIX}::take")
class TestTake:
    def test_take(self):
        assert_pure_equals(
            """
            function test::go(): Integer[*] { [1, 2, 3, 4, 5]->take(3) }
        """,
            [1, 2, 3],
        )


@pytest.mark.pct(function=f"{_PREFIX}::drop")
class TestDrop:
    def test_drop(self):
        assert_pure_equals(
            """
            function test::go(): Integer[*] { [1, 2, 3, 4, 5]->drop(2) }
        """,
            [3, 4, 5],
        )


@pytest.mark.pct(function=f"{_PREFIX}::slice")
class TestSlice:
    def test_slice(self):
        assert_pure_equals(
            """
            function test::go(): Integer[*] { [1, 2, 3, 4, 5]->slice(1, 4) }
        """,
            [2, 3, 4],
        )


# ── transformation ───────────────────────────────────────────────────────────


@pytest.mark.pct(function=f"{_PREFIX}::concatenate")
class TestConcatenate:
    def test_concatenate(self):
        assert_pure_equals(
            """
            function test::go(): Integer[*] { concatenate([1, 2], [3, 4]) }
        """,
            [1, 2, 3, 4],
        )


@pytest.mark.pct(function=f"{_PREFIX}::distinct")
class TestDistinct:
    def test_distinct(self):
        assert_pure_equals(
            """
            function test::go(): Integer[*] { [1, 2, 2, 3, 3]->distinct() }
        """,
            [1, 2, 3],
        )


@pytest.mark.pct(function=f"{_PREFIX}::removeDuplicates")
class TestRemoveDuplicates:
    def test_remove_duplicates(self):
        assert_pure_equals(
            """
            function test::go(): Integer[*] { [1, 2, 2, 3, 1]->removeDuplicates() }
        """,
            [1, 2, 3],
        )


@pytest.mark.pct(function=f"{_PREFIX}::flatten")
class TestFlatten:
    def test_flatten(self):
        assert_pure_equals(
            """
            function test::go(): Integer[*] { [[1, 2], [3, 4]]->flatten() }
        """,
            [1, 2, 3, 4],
        )


@pytest.mark.pct(function=f"{_PREFIX}::zip")
class TestZip:
    def test_zip(self):
        assert_pure_equals(
            """
            function test::go(): Integer[1] { zip([1, 2], [3, 4])->size() }
        """,
            2,
        )


@pytest.mark.pct(function=f"{_PREFIX}::union")
class TestUnion:
    def test_union(self):
        assert_pure_equals(
            """
            function test::go(): Integer[*] { union([1, 2, 3], [2, 3, 4]) }
        """,
            [1, 2, 3, 4],
        )


@pytest.mark.pct(function=f"{_PREFIX}::intersection")
class TestIntersection:
    def test_intersection(self):
        assert_pure_equals(
            """
            function test::go(): Integer[*] { intersection([1, 2, 3], [2, 3, 4]) }
        """,
            [2, 3],
        )


@pytest.mark.pct(function=f"{_PREFIX}::except_")
class TestExcept:
    def test_except(self):
        assert_pure_equals(
            """
            function test::go(): Integer[*] { except([1, 2, 3], [2, 3]) }
        """,
            [1],
        )


@pytest.mark.pct(function=f"{_PREFIX}::pair")
class TestPair:
    def test_pair(self):
        assert_pure_equals(
            """
            function test::go(): Integer[1] { pair('a', 1)->size() }
        """,
            2,
        )


@pytest.mark.pct(function=f"{_PREFIX}::list")
class TestList:
    def test_list(self):
        assert_pure_equals(
            """
            function test::go(): Integer[1] { list([1, 2, 3])->size() }
        """,
            3,
        )


@pytest.mark.pct(function=f"{_PREFIX}::range")
class TestRange:
    def test_range(self):
        assert_pure_equals(
            """
            function test::go(): Integer[*] { range(1, 5) }
        """,
            [1, 2, 3, 4],
        )


# ── boolean / cardinality ───────────────────────────────────────────────────


@pytest.mark.pct(function=f"{_PREFIX}::size")
class TestSize:
    def test_size(self):
        assert_pure_equals(
            """
            function test::go(): Integer[1] { [1, 2, 3]->size() }
        """,
            3,
        )


@pytest.mark.pct(function=f"{_PREFIX}::isEmpty")
class TestIsEmpty:
    def test_empty(self):
        assert_pure("""
            function test::go(): Boolean[1] { []->isEmpty() }
        """)

    def test_not_empty(self):
        assert_pure("""
            function test::go(): Boolean[1] { [1]->isEmpty() == false }
        """)


@pytest.mark.pct(function=f"{_PREFIX}::isNotEmpty")
class TestIsNotEmpty:
    def test_not_empty(self):
        assert_pure("""
            function test::go(): Boolean[1] { [1]->isNotEmpty() }
        """)


@pytest.mark.pct(function=f"{_PREFIX}::contains")
class TestContains:
    def test_contains(self):
        assert_pure("""
            function test::go(): Boolean[1] { [1, 2, 3]->contains(2) }
        """)


@pytest.mark.pct(function=f"{_PREFIX}::containsAll")
class TestContainsAll:
    def test_contains_all(self):
        assert_pure("""
            function test::go(): Boolean[1] { [1, 2, 3, 4]->containsAll([2, 3]) }
        """)


@pytest.mark.pct(function=f"{_PREFIX}::containsAny")
class TestContainsAny:
    def test_contains_any(self):
        assert_pure("""
            function test::go(): Boolean[1] { [1, 2, 3]->containsAny([5, 2]) }
        """)


# ── anonymous ────────────────────────────────────────────────────────────────


@pytest.mark.pct(function=f"{_PREFIX}::makeString")
class TestMakeString:
    def test_make_string(self):
        assert_pure_equals(
            """
            function test::go(): String[1] { [1, 2, 3]->makeString(', ') }
        """,
            "1, 2, 3",
        )


@pytest.mark.pct(function=f"{_PREFIX}::joinStrings")
class TestJoinStrings:
    def test_join_strings(self):
        assert_pure_equals(
            """
            function test::go(): String[1] { ['a', 'b', 'c']->joinStrings(', ') }
        """,
            "a, b, c",
        )
