"""PCT Function Registry — canonical catalog of upstream legend-pure functions.

Each entry maps a fully-qualified Pure function path to its category and
subcategory, mirroring the organization in legend-pure's
``platform/pure/essential/`` and ``platform/pure/grammar/`` directories.

This registry is the single source of truth for determining PCT coverage.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class PCTFunction:
    """A single function in the PCT catalog."""

    path: str  # e.g. "meta::pure::functions::collection::filter"
    name: str  # e.g. "filter"
    category: str  # e.g. "essential"
    subcategory: str  # e.g. "collection"
    group: str = ""  # e.g. "iteration", "index", "order"


@dataclass
class PCTRegistry:
    """Complete catalog of upstream Pure functions."""

    functions: list[PCTFunction] = field(default_factory=list)

    def add(
        self,
        path: str,
        name: str,
        category: str,
        subcategory: str,
        group: str = "",
    ) -> None:
        self.functions.append(PCTFunction(path, name, category, subcategory, group))

    def by_category(self, category: str) -> list[PCTFunction]:
        return [f for f in self.functions if f.category == category]

    def by_subcategory(self, category: str, subcategory: str) -> list[PCTFunction]:
        return [f for f in self.functions if f.category == category and f.subcategory == subcategory]


def build_registry() -> PCTRegistry:
    """Build the complete PCT function registry from the upstream catalog."""
    r = PCTRegistry()

    # ── essential / boolean ──────────────────────────────────────────────
    _P = "meta::pure::functions::boolean"
    for name in [
        "and",
        "or",
        "not",
        "eq",
        "equal",
        "is",
        "greaterThan",
        "greaterThanEqual",
        "lessThan",
        "lessThanEqual",
    ]:
        r.add(f"{_P}::{name}", name, "essential", "boolean", "equality")

    # ── essential / collection ───────────────────────────────────────────
    _P = "meta::pure::functions::collection"

    # iteration
    for name in ["filter", "map", "fold", "exists", "forAll", "find"]:
        r.add(f"{_P}::{name}", name, "essential", "collection", "iteration")

    # index
    for name in ["at", "first", "last", "indexOf"]:
        r.add(f"{_P}::{name}", name, "essential", "collection", "index")

    # order
    for name in ["sort", "reverse"]:
        r.add(f"{_P}::{name}", name, "essential", "collection", "order")

    # slice
    for name in ["take", "drop", "slice"]:
        r.add(f"{_P}::{name}", name, "essential", "collection", "slice")

    # transformation
    for name in [
        "concatenate",
        "distinct",
        "removeDuplicates",
        "flatten",
        "zip",
        "union",
        "intersection",
        "except_",
        "pair",
        "list",
        "range",
    ]:
        r.add(f"{_P}::{name}", name, "essential", "collection", "transformation")

    # boolean / cardinality
    for name in ["size", "isEmpty", "isNotEmpty", "contains", "containsAll", "containsAny"]:
        r.add(f"{_P}::{name}", name, "essential", "collection", "boolean")

    # anonymous
    for name in ["makeString", "joinStrings"]:
        r.add(f"{_P}::{name}", name, "essential", "collection", "anonymous")

    # ── essential / date ─────────────────────────────────────────────────
    _P = "meta::pure::functions::date"

    # creation
    for name in ["date", "today", "now"]:
        r.add(f"{_P}::{name}", name, "essential", "date", "creation")

    # extract
    for name in [
        "year",
        "monthNumber",
        "dayOfMonth",
        "dayOfWeek",
        "dayOfYear",
        "hour",
        "minute",
        "second",
        "weekOfYear",
    ]:
        r.add(f"{_P}::{name}", name, "essential", "date", "extract")

    # operation
    for name in [
        "adjust",
        "dateDiff",
        "datePart",
        "firstDayOfMonth",
        "firstDayOfQuarter",
        "firstDayOfWeek",
        "firstDayOfYear",
        "firstHourOfDay",
        "firstMinuteOfHour",
        "firstSecondOfMinute",
        "firstMillisecondOfSecond",
        "mostRecentDayOfWeek",
        "previousDayOfWeek",
    ]:
        r.add(f"{_P}::{name}", name, "essential", "date", "operation")

    # has
    for name in [
        "hasYear",
        "hasMonth",
        "hasDay",
        "hasHour",
        "hasMinute",
        "hasSecond",
        "hasSubsecond",
    ]:
        r.add(f"{_P}::{name}", name, "essential", "date", "has")

    # ── essential / io ───────────────────────────────────────────────────
    _P = "meta::pure::functions::io"
    for name in ["print", "println"]:
        r.add(f"{_P}::{name}", name, "essential", "io", "")

    # ── essential / lang ─────────────────────────────────────────────────
    _P = "meta::pure::functions::lang"

    # flow
    for name in ["if", "match", "eval", "letFunction"]:
        r.add(f"{_P}::{name}", name, "essential", "lang", "flow")

    # cast
    for name in ["cast", "toOne", "toOneMany"]:
        r.add(f"{_P}::{name}", name, "essential", "lang", "cast")

    # creation
    for name in ["new", "copy", "deepCopy"]:
        r.add(f"{_P}::{name}", name, "essential", "lang", "creation")

    # eval
    for name in ["evaluate", "rawEvalProperty"]:
        r.add(f"{_P}::{name}", name, "essential", "lang", "eval")

    # unit
    for name in ["compare"]:
        r.add(f"{_P}::{name}", name, "essential", "lang", "unit")

    # type
    for name in ["instanceOf", "type", "genericType", "genericTypeClass"]:
        r.add(f"{_P}::{name}", name, "essential", "lang", "type")

    # ── essential / math ─────────────────────────────────────────────────
    _P = "meta::pure::functions::math"

    # operation
    for name in ["plus", "minus", "times", "divide", "abs", "mod", "rem", "sign"]:
        r.add(f"{_P}::{name}", name, "essential", "math", "operation")

    # round
    for name in ["floor", "ceiling", "round"]:
        r.add(f"{_P}::{name}", name, "essential", "math", "round")

    # power / exponential
    for name in ["pow", "sqrt", "cbrt", "exp", "log", "log10"]:
        r.add(f"{_P}::{name}", name, "essential", "math", "exponential")

    # trigonometry
    for name in ["sin", "cos", "tan", "asin", "acos", "atan", "atan2"]:
        r.add(f"{_P}::{name}", name, "essential", "math", "trigonometry")

    # comparison
    for name in ["max", "min"]:
        r.add(f"{_P}::{name}", name, "essential", "math", "comparison")

    # random
    for name in ["random"]:
        r.add(f"{_P}::{name}", name, "essential", "math", "random")

    # numeric
    for name in ["toDecimal", "toFloat"]:
        r.add(f"{_P}::{name}", name, "essential", "math", "numeric")

    # ── essential / meta ─────────────────────────────────────────────────
    _P = "meta::pure::functions::meta"
    for name in [
        "id",
        "type",
        "instanceOf",
        "canResolveService",
        "enumName",
        "enumValues",
        "extractEnumValue",
        "stereotype",
        "tag",
        "profile",
        "elementToPath",
        "pathToElement",
        "functionReturnType",
        "functionReturnMultiplicity",
    ]:
        r.add(f"{_P}::{name}", name, "essential", "meta", "")

    # ── essential / string ───────────────────────────────────────────────
    _P = "meta::pure::functions::string"

    # boolean
    for name in ["contains", "startsWith", "endsWith", "matches", "isAlphaNumeric", "isDigit"]:
        r.add(f"{_P}::{name}", name, "essential", "string", "boolean")

    # index
    for name in ["indexOf", "lastIndexOf"]:
        r.add(f"{_P}::{name}", name, "essential", "string", "index")

    # length
    for name in ["length"]:
        r.add(f"{_P}::{name}", name, "essential", "string", "length")

    # parse
    for name in ["parseInteger", "parseFloat", "parseDecimal", "parseBoolean", "parseDate"]:
        r.add(f"{_P}::{name}", name, "essential", "string", "parse")

    # slice
    for name in ["substring"]:
        r.add(f"{_P}::{name}", name, "essential", "string", "slice")

    # split
    for name in ["split", "chunk"]:
        r.add(f"{_P}::{name}", name, "essential", "string", "split")

    # toString
    for name in ["toString", "toRepresentation", "format"]:
        r.add(f"{_P}::{name}", name, "essential", "string", "toString")

    # transformation
    for name in [
        "plus",
        "toLower",
        "toUpper",
        "trim",
        "ltrim",
        "rtrim",
        "replace",
        "repeatString",
        "reverseString",
        "lpad",
        "rpad",
    ]:
        r.add(f"{_P}::{name}", name, "essential", "string", "transformation")

    # ── grammar ──────────────────────────────────────────────────────────
    _G = "meta::pure::grammar"

    # class features
    for name in [
        "class_definition",
        "class_properties",
        "class_constraints",
        "class_inheritance",
        "class_qualified_properties",
        "class_stereotypes",
        "class_tagged_values",
    ]:
        r.add(f"{_G}::{name}", name, "grammar", "class", "")

    # enumeration features
    for name in ["enumeration_definition", "enumeration_values", "enumeration_stereotypes"]:
        r.add(f"{_G}::{name}", name, "grammar", "enumeration", "")

    # association features
    for name in ["association_definition", "association_properties"]:
        r.add(f"{_G}::{name}", name, "grammar", "association", "")

    # function features
    for name in [
        "function_definition",
        "function_parameters",
        "function_return_type",
        "function_overloading",
        "lambda_expression",
    ]:
        r.add(f"{_G}::{name}", name, "grammar", "function", "")

    # mapping features
    for name in ["mapping_definition", "relational_class_mapping", "association_mapping"]:
        r.add(f"{_G}::{name}", name, "grammar", "mapping", "")

    # service features
    for name in ["service_definition", "service_execution", "service_parameters"]:
        r.add(f"{_G}::{name}", name, "grammar", "service", "")

    # milestoning features
    for name in [
        "milestoning_business_temporal",
        "milestoning_processing_temporal",
        "milestoning_bitemporal",
    ]:
        r.add(f"{_G}::{name}", name, "grammar", "milestoning", "")

    # package / import
    for name in ["package_definition", "import_statement", "profile_definition"]:
        r.add(f"{_G}::{name}", name, "grammar", "structure", "")

    return r


# Singleton instance
REGISTRY = build_registry()
