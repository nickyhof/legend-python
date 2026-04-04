"""Registry mapping Pure function paths to Python implementations."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from legend.core.stdlib.boolean import pure_eq, pure_is
from legend.core.stdlib.collection import (
    pure_at,
    pure_concatenate,
    pure_contains_all,
    pure_contains_any,
    pure_contains_collection,
    pure_distinct,
    pure_drop,
    pure_except,
    pure_exists,
    pure_filter,
    pure_find,
    pure_first,
    pure_flatten,
    pure_fold,
    pure_for_all,
    pure_index_of_collection,
    pure_intersection,
    pure_is_empty,
    pure_is_not_empty,
    pure_last,
    pure_list,
    pure_make_string,
    pure_map,
    pure_pair,
    pure_range,
    pure_remove_duplicates,
    pure_reverse,
    pure_size,
    pure_slice,
    pure_sort,
    pure_take,
    pure_union,
    pure_zip,
)
from legend.core.stdlib.date import (
    pure_adjust_date,
    pure_date_diff,
    pure_date_part,
    pure_day_of_month,
    pure_day_of_week,
    pure_day_of_year,
    pure_first_day_of_month,
    pure_first_day_of_quarter,
    pure_first_day_of_week,
    pure_first_day_of_year,
    pure_first_hour_of_day,
    pure_first_millisecond_of_second,
    pure_first_minute_of_hour,
    pure_first_second_of_minute,
    pure_has_day,
    pure_has_hour,
    pure_has_minute,
    pure_has_month,
    pure_has_second,
    pure_has_subsecond,
    pure_has_year,
    pure_hour,
    pure_minute,
    pure_month_number,
    pure_most_recent_day_of_week,
    pure_now,
    pure_previous_day_of_week,
    pure_second,
    pure_today,
    pure_week_of_year,
    pure_year,
)
from legend.core.stdlib.io import pure_print, pure_println
from legend.core.stdlib.lang import (
    pure_cast,
    pure_compare,
    pure_equal,
    pure_evaluate,
    pure_generic_type,
    pure_generic_type_class,
    pure_if,
    pure_is_empty_optional,
    pure_is_not_empty_optional,
    pure_let,
    pure_match,
    pure_raw_eval_property,
    pure_to_one,
    pure_to_one_many,
    pure_type_of,
)
from legend.core.stdlib.math import (
    pure_abs,
    pure_acos,
    pure_asin,
    pure_atan,
    pure_atan2,
    pure_cbrt,
    pure_ceiling,
    pure_cos,
    pure_divide,
    pure_exp,
    pure_floor,
    pure_log,
    pure_log10,
    pure_max,
    pure_min,
    pure_minus,
    pure_mod,
    pure_plus,
    pure_pow,
    pure_random,
    pure_rem,
    pure_round,
    pure_sign,
    pure_sin,
    pure_sqrt,
    pure_tan,
    pure_times,
    pure_to_decimal,
    pure_to_float,
)
from legend.core.stdlib.meta import (
    pure_can_resolve_service,
    pure_element_to_path,
    pure_enum_name,
    pure_enum_values,
    pure_extract_enum_value,
    pure_function_return_multiplicity,
    pure_function_return_type,
    pure_id,
    pure_path_to_element,
    pure_stereotype,
    pure_tag,
)
from legend.core.stdlib.meta import (
    pure_instance_of as pure_meta_instance_of,
)
from legend.core.stdlib.meta import (
    pure_profile as pure_get_profile,
)
from legend.core.stdlib.meta import (
    pure_type as pure_meta_type,
)
from legend.core.stdlib.string import (
    pure_chunk,
    pure_contains,
    pure_ends_with,
    pure_format,
    pure_index_of,
    pure_is_alpha_numeric,
    pure_is_digit,
    pure_join_strings,
    pure_last_index_of,
    pure_length,
    pure_lpad,
    pure_ltrim,
    pure_matches,
    pure_parse_boolean,
    pure_parse_date,
    pure_parse_decimal,
    pure_parse_float,
    pure_parse_integer,
    pure_plus_string,
    pure_repeat_string,
    pure_replace,
    pure_reverse_string,
    pure_rpad,
    pure_rtrim,
    pure_split,
    pure_starts_with,
    pure_substring,
    pure_to_lower,
    pure_to_representation,
    pure_to_string,
    pure_to_upper,
    pure_trim,
)


class NativeRegistry:
    """Maps Pure qualified function paths to Python callable implementations."""

    def __init__(self) -> None:
        self._functions: dict[str, Callable[..., Any]] = {}
        self._register_defaults()

    def register(self, path: str, fn: Callable[..., Any]) -> None:
        """Register a native function implementation for a Pure function path."""
        self._functions[path] = fn

    def get(self, path: str) -> Callable[..., Any] | None:
        """Look up a native implementation by Pure function path."""
        return self._functions.get(path)

    def has(self, path: str) -> bool:
        return path in self._functions

    def _register_defaults(self) -> None:
        """Register all standard library native function mappings."""
        _coll = "meta::pure::functions::collection"
        _str = "meta::pure::functions::string"
        _math = "meta::pure::functions::math"
        _lang = "meta::pure::functions::lang"
        _io = "meta::pure::functions::io"
        _date = "meta::pure::functions::date"

        # Collection functions
        self.register(f"{_coll}::filter", pure_filter)
        self.register(f"{_coll}::map", pure_map)
        self.register(f"{_coll}::fold", pure_fold)
        self.register(f"{_coll}::find", pure_find)
        self.register(f"{_coll}::exists", pure_exists)
        self.register(f"{_coll}::forAll", pure_for_all)
        self.register(f"{_coll}::sort", pure_sort)
        self.register(f"{_coll}::size", pure_size)
        self.register(f"{_coll}::isEmpty", pure_is_empty)
        self.register(f"{_coll}::isNotEmpty", pure_is_not_empty)
        self.register(f"{_coll}::first", pure_first)
        self.register(f"{_coll}::last", pure_last)
        self.register(f"{_coll}::at", pure_at)
        self.register(f"{_coll}::take", pure_take)
        self.register(f"{_coll}::drop", pure_drop)
        self.register(f"{_coll}::slice", pure_slice)
        self.register(f"{_coll}::reverse", pure_reverse)
        self.register(f"{_coll}::distinct", pure_distinct)
        self.register(f"{_coll}::concatenate", pure_concatenate)
        self.register(f"{_coll}::zip", pure_zip)
        self.register(f"{_coll}::range", pure_range)
        self.register(f"{_coll}::removeDuplicates", pure_remove_duplicates)
        self.register(f"{_coll}::indexOf", pure_index_of_collection)
        self.register(f"{_coll}::contains", pure_contains_collection)
        self.register(f"{_coll}::flatten", pure_flatten)
        self.register(f"{_coll}::containsAll", pure_contains_all)
        self.register(f"{_coll}::containsAny", pure_contains_any)
        self.register(f"{_coll}::union", pure_union)
        self.register(f"{_coll}::intersection", pure_intersection)
        self.register(f"{_coll}::except", pure_except)
        self.register(f"{_coll}::pair", pure_pair)
        self.register(f"{_coll}::list", pure_list)
        self.register(f"{_coll}::makeString", pure_make_string)

        # String functions
        self.register(f"{_str}::plus", pure_plus_string)
        self.register(f"{_str}::toString", pure_to_string)
        self.register(f"{_str}::startsWith", pure_starts_with)
        self.register(f"{_str}::endsWith", pure_ends_with)
        self.register(f"{_str}::contains", pure_contains)
        self.register(f"{_str}::length", pure_length)
        self.register(f"{_str}::toUpper", pure_to_upper)
        self.register(f"{_str}::toLower", pure_to_lower)
        self.register(f"{_str}::trim", pure_trim)
        self.register(f"{_str}::ltrim", pure_ltrim)
        self.register(f"{_str}::rtrim", pure_rtrim)
        self.register(f"{_str}::substring", pure_substring)
        self.register(f"{_str}::indexOf", pure_index_of)
        self.register(f"{_str}::lastIndexOf", pure_last_index_of)
        self.register(f"{_str}::split", pure_split)
        self.register(f"{_str}::joinStrings", pure_join_strings)
        self.register(f"{_str}::replace", pure_replace)
        self.register(f"{_str}::parseInteger", pure_parse_integer)
        self.register(f"{_str}::parseFloat", pure_parse_float)
        self.register(f"{_str}::parseBoolean", pure_parse_boolean)
        self.register(f"{_str}::parseDecimal", pure_parse_decimal)
        self.register(f"{_str}::parseDate", pure_parse_date)
        self.register(f"{_str}::matches", pure_matches)
        self.register(f"{_str}::isAlphaNumeric", pure_is_alpha_numeric)
        self.register(f"{_str}::isDigit", pure_is_digit)
        self.register(f"{_str}::chunk", pure_chunk)
        self.register(f"{_str}::toRepresentation", pure_to_representation)
        self.register(f"{_str}::format", pure_format)
        self.register(f"{_str}::repeatString", pure_repeat_string)
        self.register(f"{_str}::reverseString", pure_reverse_string)
        self.register(f"{_str}::lpad", pure_lpad)
        self.register(f"{_str}::rpad", pure_rpad)

        # Math functions
        self.register(f"{_math}::plus", pure_plus)
        self.register(f"{_math}::minus", pure_minus)
        self.register(f"{_math}::times", pure_times)
        self.register(f"{_math}::divide", pure_divide)
        self.register(f"{_math}::abs", pure_abs)
        self.register(f"{_math}::floor", pure_floor)
        self.register(f"{_math}::ceiling", pure_ceiling)
        self.register(f"{_math}::round", pure_round)
        self.register(f"{_math}::sqrt", pure_sqrt)
        self.register(f"{_math}::pow", pure_pow)
        self.register(f"{_math}::mod", pure_mod)
        self.register(f"{_math}::rem", pure_rem)
        self.register(f"{_math}::max", pure_max)
        self.register(f"{_math}::min", pure_min)
        self.register(f"{_math}::log", pure_log)
        self.register(f"{_math}::exp", pure_exp)
        self.register(f"{_math}::sin", pure_sin)
        self.register(f"{_math}::cos", pure_cos)
        self.register(f"{_math}::tan", pure_tan)
        self.register(f"{_math}::asin", pure_asin)
        self.register(f"{_math}::acos", pure_acos)
        self.register(f"{_math}::atan", pure_atan)
        self.register(f"{_math}::atan2", pure_atan2)
        self.register(f"{_math}::log10", pure_log10)
        self.register(f"{_math}::cbrt", pure_cbrt)
        self.register(f"{_math}::sign", pure_sign)
        self.register(f"{_math}::toDecimal", pure_to_decimal)
        self.register(f"{_math}::toFloat", pure_to_float)
        self.register(f"{_math}::random", pure_random)

        # Date functions
        self.register(f"{_date}::today", pure_today)
        self.register(f"{_date}::now", pure_now)
        self.register(f"{_date}::year", pure_year)
        self.register(f"{_date}::monthNumber", pure_month_number)
        self.register(f"{_date}::dayOfMonth", pure_day_of_month)
        self.register(f"{_date}::dayOfWeek", pure_day_of_week)
        self.register(f"{_date}::dayOfYear", pure_day_of_year)
        self.register(f"{_date}::hour", pure_hour)
        self.register(f"{_date}::minute", pure_minute)
        self.register(f"{_date}::second", pure_second)
        self.register(f"{_date}::weekOfYear", pure_week_of_year)
        self.register(f"{_date}::adjust", pure_adjust_date)
        self.register(f"{_date}::dateDiff", pure_date_diff)
        self.register(f"{_date}::datePart", pure_date_part)
        self.register(f"{_date}::firstDayOfMonth", pure_first_day_of_month)
        self.register(f"{_date}::firstDayOfQuarter", pure_first_day_of_quarter)
        self.register(f"{_date}::firstDayOfWeek", pure_first_day_of_week)
        self.register(f"{_date}::firstDayOfYear", pure_first_day_of_year)
        self.register(f"{_date}::firstHourOfDay", pure_first_hour_of_day)
        self.register(f"{_date}::firstMinuteOfHour", pure_first_minute_of_hour)
        self.register(f"{_date}::firstSecondOfMinute", pure_first_second_of_minute)
        self.register(f"{_date}::firstMillisecondOfSecond", pure_first_millisecond_of_second)
        self.register(f"{_date}::mostRecentDayOfWeek", pure_most_recent_day_of_week)
        self.register(f"{_date}::previousDayOfWeek", pure_previous_day_of_week)
        self.register(f"{_date}::hasYear", pure_has_year)
        self.register(f"{_date}::hasMonth", pure_has_month)
        self.register(f"{_date}::hasDay", pure_has_day)
        self.register(f"{_date}::hasHour", pure_has_hour)
        self.register(f"{_date}::hasMinute", pure_has_minute)
        self.register(f"{_date}::hasSecond", pure_has_second)
        self.register(f"{_date}::hasSubsecond", pure_has_subsecond)

        # Boolean functions
        _bool = "meta::pure::functions::boolean"
        self.register(f"{_bool}::eq", pure_eq)
        self.register(f"{_bool}::is", pure_is)

        # Meta functions
        _meta = "meta::pure::functions::meta"
        self.register(f"{_meta}::id", pure_id)
        self.register(f"{_meta}::type", pure_meta_type)
        self.register(f"{_meta}::instanceOf", pure_meta_instance_of)
        self.register(f"{_meta}::enumName", pure_enum_name)
        self.register(f"{_meta}::enumValues", pure_enum_values)
        self.register(f"{_meta}::extractEnumValue", pure_extract_enum_value)
        self.register(f"{_meta}::stereotype", pure_stereotype)
        self.register(f"{_meta}::tag", pure_tag)
        self.register(f"{_meta}::profile", pure_get_profile)
        self.register(f"{_meta}::elementToPath", pure_element_to_path)
        self.register(f"{_meta}::pathToElement", pure_path_to_element)
        self.register(f"{_meta}::canResolveService", pure_can_resolve_service)
        self.register(f"{_meta}::functionReturnType", pure_function_return_type)
        self.register(f"{_meta}::functionReturnMultiplicity", pure_function_return_multiplicity)

        # Lang functions
        self.register(f"{_lang}::if", pure_if)
        self.register(f"{_lang}::let", pure_let)
        self.register(f"{_lang}::match", pure_match)
        self.register(f"{_lang}::cast", pure_cast)
        self.register(f"{_lang}::toOne", pure_to_one)
        self.register(f"{_lang}::toOneMany", pure_to_one_many)
        self.register(f"{_lang}::equal", pure_equal)
        self.register(f"{_lang}::compare", pure_compare)
        self.register(f"{_lang}::isEmpty", pure_is_empty_optional)
        self.register(f"{_lang}::isNotEmpty", pure_is_not_empty_optional)
        self.register(f"{_lang}::evaluate", pure_evaluate)
        self.register(f"{_lang}::rawEvalProperty", pure_raw_eval_property)
        self.register(f"{_lang}::genericType", pure_generic_type)
        self.register(f"{_lang}::genericTypeClass", pure_generic_type_class)
        self.register(f"{_lang}::type", pure_type_of)

        # IO functions
        self.register(f"{_io}::print", pure_print)
        self.register(f"{_io}::println", pure_println)

        # Operator short names (used when function_name is just the operator)
        self._register_operators()

    def _register_operators(self) -> None:
        """Register operator short-name aliases."""
        # Arithmetic operators
        self.register("plus", pure_plus)
        self.register("minus", pure_minus)
        self.register("times", pure_times)
        self.register("divide", pure_divide)

        # Comparison operators (implemented inline in executor, but register for lookup)
        self.register("lessThan", _less_than)
        self.register("greaterThan", _greater_than)
        self.register("lessThanEqual", _less_than_equal)
        self.register("greaterThanEqual", _greater_than_equal)
        self.register("equal", _equal)

        # Boolean operators
        self.register("and", _and)
        self.register("or", _or)
        self.register("not", _not)

        # Collection short names
        self.register("filter", pure_filter)
        self.register("map", pure_map)
        self.register("fold", pure_fold)
        self.register("find", pure_find)
        self.register("exists", pure_exists)
        self.register("forAll", pure_for_all)
        self.register("sort", pure_sort)
        self.register("size", pure_size)
        self.register("isEmpty", pure_is_empty)
        self.register("isNotEmpty", pure_is_not_empty)
        self.register("first", pure_first)
        self.register("last", pure_last)
        self.register("at", pure_at)
        self.register("take", pure_take)
        self.register("drop", pure_drop)
        self.register("slice", pure_slice)
        self.register("reverse", pure_reverse)
        self.register("distinct", pure_distinct)
        self.register("concatenate", pure_concatenate)
        self.register("zip", pure_zip)
        self.register("range", pure_range)
        self.register("removeDuplicates", pure_remove_duplicates)
        self.register("flatten", pure_flatten)
        self.register("containsAll", pure_contains_all)
        self.register("containsAny", pure_contains_any)
        self.register("union", pure_union)
        self.register("intersection", pure_intersection)
        self.register("except", pure_except)
        self.register("pair", pure_pair)
        self.register("list", pure_list)
        self.register("makeString", pure_make_string)

        # String short names
        self.register("toString", pure_to_string)
        self.register("startsWith", pure_starts_with)
        self.register("endsWith", pure_ends_with)
        self.register("contains", pure_contains)
        self.register("length", pure_length)
        self.register("toUpper", pure_to_upper)
        self.register("toLower", pure_to_lower)
        self.register("trim", pure_trim)
        self.register("ltrim", pure_ltrim)
        self.register("rtrim", pure_rtrim)
        self.register("substring", pure_substring)
        self.register("indexOf", pure_index_of)
        self.register("lastIndexOf", pure_last_index_of)
        self.register("split", pure_split)
        self.register("joinStrings", pure_join_strings)
        self.register("replace", pure_replace)
        self.register("parseInteger", pure_parse_integer)
        self.register("parseFloat", pure_parse_float)
        self.register("parseBoolean", pure_parse_boolean)
        self.register("parseDecimal", pure_parse_decimal)
        self.register("parseDate", pure_parse_date)
        self.register("matches", pure_matches)
        self.register("isAlphaNumeric", pure_is_alpha_numeric)
        self.register("isDigit", pure_is_digit)
        self.register("chunk", pure_chunk)
        self.register("toRepresentation", pure_to_representation)
        self.register("format", pure_format)
        self.register("repeatString", pure_repeat_string)
        self.register("reverseString", pure_reverse_string)
        self.register("lpad", pure_lpad)
        self.register("rpad", pure_rpad)

        # Math short names
        self.register("abs", pure_abs)
        self.register("floor", pure_floor)
        self.register("ceiling", pure_ceiling)
        self.register("round", pure_round)
        self.register("sqrt", pure_sqrt)
        self.register("pow", pure_pow)
        self.register("mod", pure_mod)
        self.register("rem", pure_rem)
        self.register("max", pure_max)
        self.register("min", pure_min)
        self.register("log", pure_log)
        self.register("exp", pure_exp)
        self.register("sin", pure_sin)
        self.register("cos", pure_cos)
        self.register("tan", pure_tan)
        self.register("asin", pure_asin)
        self.register("acos", pure_acos)
        self.register("atan", pure_atan)
        self.register("atan2", pure_atan2)
        self.register("log10", pure_log10)
        self.register("cbrt", pure_cbrt)
        self.register("sign", pure_sign)
        self.register("toDecimal", pure_to_decimal)
        self.register("toFloat", pure_to_float)
        self.register("random", pure_random)

        # Date short names
        self.register("today", pure_today)
        self.register("now", pure_now)
        self.register("year", pure_year)
        self.register("monthNumber", pure_month_number)
        self.register("dayOfMonth", pure_day_of_month)
        self.register("dayOfWeek", pure_day_of_week)
        self.register("dayOfYear", pure_day_of_year)
        self.register("hour", pure_hour)
        self.register("minute", pure_minute)
        self.register("second", pure_second)
        self.register("weekOfYear", pure_week_of_year)
        self.register("adjust", pure_adjust_date)
        self.register("dateDiff", pure_date_diff)
        self.register("datePart", pure_date_part)
        self.register("firstDayOfMonth", pure_first_day_of_month)
        self.register("firstDayOfQuarter", pure_first_day_of_quarter)
        self.register("firstDayOfWeek", pure_first_day_of_week)
        self.register("firstDayOfYear", pure_first_day_of_year)
        self.register("firstHourOfDay", pure_first_hour_of_day)
        self.register("firstMinuteOfHour", pure_first_minute_of_hour)
        self.register("firstSecondOfMinute", pure_first_second_of_minute)
        self.register("firstMillisecondOfSecond", pure_first_millisecond_of_second)
        self.register("mostRecentDayOfWeek", pure_most_recent_day_of_week)
        self.register("previousDayOfWeek", pure_previous_day_of_week)
        self.register("hasYear", pure_has_year)
        self.register("hasMonth", pure_has_month)
        self.register("hasDay", pure_has_day)
        self.register("hasHour", pure_has_hour)
        self.register("hasMinute", pure_has_minute)
        self.register("hasSecond", pure_has_second)
        self.register("hasSubsecond", pure_has_subsecond)

        # Boolean short names
        self.register("eq", pure_eq)

        # Meta short names
        self.register("id", pure_id)
        self.register("enumName", pure_enum_name)
        self.register("enumValues", pure_enum_values)
        self.register("extractEnumValue", pure_extract_enum_value)
        self.register("stereotype", pure_stereotype)
        self.register("tag", pure_tag)
        self.register("elementToPath", pure_element_to_path)
        self.register("functionReturnType", pure_function_return_type)
        self.register("functionReturnMultiplicity", pure_function_return_multiplicity)
        self.register("canResolveService", pure_can_resolve_service)

        # Lang short names
        self.register("if", pure_if)
        self.register("let", pure_let)
        self.register("match", pure_match)
        self.register("cast", pure_cast)
        self.register("toOne", pure_to_one)
        self.register("toOneMany", pure_to_one_many)
        self.register("compare", pure_compare)
        self.register("genericType", pure_generic_type)
        self.register("genericTypeClass", pure_generic_type_class)
        self.register("rawEvalProperty", pure_raw_eval_property)

        # IO short names
        self.register("print", pure_print)
        self.register("println", pure_println)


# Operator helper functions


def _less_than(a: Any, b: Any) -> bool:
    return bool(a < b)


def _greater_than(a: Any, b: Any) -> bool:
    return bool(a > b)


def _less_than_equal(a: Any, b: Any) -> bool:
    return bool(a <= b)


def _greater_than_equal(a: Any, b: Any) -> bool:
    return bool(a >= b)


def _equal(a: Any, b: Any) -> bool:
    return bool(a == b)


def _and(a: bool, b: bool) -> bool:
    return a and b


def _or(a: bool, b: bool) -> bool:
    return a or b


def _not(a: bool) -> bool:
    return not a
