"""Tests for the TDS layer: type bridge, expressions, frame construction, SQL generation."""

from __future__ import annotations

from legend.core.m3.graph import PureModel
from legend.core.m3.multiplicity import PURE_ONE, ZERO_MANY
from legend.core.m3.properties import Property
from legend.core.m3.types import Class, make_generic_type
from legend.tds.aggregations import agg_avg, agg_count, agg_max, agg_sum
from legend.tds.columns import TdsColumn, TdsColumnType
from legend.tds.expressions import ColumnRef, Literal, TdsRow
from legend.tds.frame import TdsFrame
from legend.tds.type_bridge import class_to_tds_columns, pure_type_to_tds_type, tds_type_to_sql_type

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_model_and_class() -> tuple[PureModel, Class]:
    """Build a small PureModel with a Person class for testing."""
    model = PureModel()
    cls = Class(name="Person")
    cls.properties = [
        Property(name="firstName", generic_type=model.string_type(), multiplicity=PURE_ONE),
        Property(name="lastName", generic_type=model.string_type(), multiplicity=PURE_ONE),
        Property(name="age", generic_type=model.integer_type(), multiplicity=PURE_ONE),
        Property(name="active", generic_type=model.boolean_type(), multiplicity=PURE_ONE),
    ]
    model.add_class(cls)
    return model, cls


def _person_frame() -> TdsFrame:
    """A simple frame with typical person columns."""
    return TdsFrame.from_table(
        "person",
        [
            TdsColumn("firstName", TdsColumnType.STRING),
            TdsColumn("lastName", TdsColumnType.STRING),
            TdsColumn("age", TdsColumnType.INTEGER),
            TdsColumn("active", TdsColumnType.BOOLEAN),
        ],
    )


# ---------------------------------------------------------------------------
# 1. Type bridge
# ---------------------------------------------------------------------------


class TestTypeBridge:
    def test_pure_string_to_tds(self) -> None:
        model = PureModel()
        assert pure_type_to_tds_type(model.string_type()) == TdsColumnType.STRING

    def test_pure_integer_to_tds(self) -> None:
        model = PureModel()
        assert pure_type_to_tds_type(model.integer_type()) == TdsColumnType.INTEGER

    def test_pure_float_to_tds(self) -> None:
        model = PureModel()
        assert pure_type_to_tds_type(model.float_type()) == TdsColumnType.FLOAT

    def test_pure_boolean_to_tds(self) -> None:
        model = PureModel()
        assert pure_type_to_tds_type(model.boolean_type()) == TdsColumnType.BOOLEAN

    def test_pure_date_to_tds(self) -> None:
        model = PureModel()
        assert pure_type_to_tds_type(model.date_type()) == TdsColumnType.DATE

    def test_pure_datetime_to_tds(self) -> None:
        model = PureModel()
        gt = make_generic_type(model.get_primitive_type("DateTime"))
        assert pure_type_to_tds_type(gt) == TdsColumnType.DATETIME

    def test_pure_decimal_to_tds(self) -> None:
        model = PureModel()
        gt = make_generic_type(model.get_primitive_type("Decimal"))
        assert pure_type_to_tds_type(gt) == TdsColumnType.DECIMAL

    def test_tds_to_sql_type(self) -> None:
        assert tds_type_to_sql_type(TdsColumnType.STRING) == "VARCHAR"
        assert tds_type_to_sql_type(TdsColumnType.INTEGER) == "INTEGER"

    def test_class_to_tds_columns(self) -> None:
        model, cls = _make_model_and_class()
        cols = class_to_tds_columns(cls)
        names = [c.name for c in cols]
        assert names == ["firstName", "lastName", "age", "active"]
        assert cols[0].type == TdsColumnType.STRING
        assert cols[2].type == TdsColumnType.INTEGER

    def test_many_multiplicity_excluded(self) -> None:
        """Properties with [*] multiplicity should be excluded from TDS columns."""
        model = PureModel()
        cls = Class(name="Foo")
        cls.properties = [
            Property(name="name", generic_type=model.string_type(), multiplicity=PURE_ONE),
            Property(name="tags", generic_type=model.string_type(), multiplicity=ZERO_MANY),
        ]
        cols = class_to_tds_columns(cls)
        assert len(cols) == 1
        assert cols[0].name == "name"


# ---------------------------------------------------------------------------
# 2. Expression building
# ---------------------------------------------------------------------------


class TestExpressions:
    def test_column_ref(self) -> None:
        row = TdsRow()
        expr = row.age
        assert isinstance(expr, ColumnRef)
        assert expr.to_sql() == '"age"'

    def test_gt(self) -> None:
        row = TdsRow()
        expr = row.age > 30
        assert expr.to_sql() == '"age" > 30'

    def test_lt(self) -> None:
        row = TdsRow()
        expr = row.age < 18
        assert expr.to_sql() == '"age" < 18'

    def test_eq(self) -> None:
        row = TdsRow()
        expr = row.name == "Alice"
        assert expr.to_sql() == "\"name\" = 'Alice'"

    def test_ne(self) -> None:
        row = TdsRow()
        expr = row.active != True  # noqa: E712
        assert expr.to_sql() == '"active" <> TRUE'

    def test_and(self) -> None:
        row = TdsRow()
        expr = (row.age > 18) & (row.name.starts_with("A"))
        assert expr.to_sql() == '"age" > 18 AND "name" LIKE \'A%\''

    def test_or(self) -> None:
        row = TdsRow()
        expr = (row.age < 18) | (row.age > 65)
        assert expr.to_sql() == '"age" < 18 OR "age" > 65'

    def test_not(self) -> None:
        row = TdsRow()
        expr = ~(row.active == 1)
        assert expr.to_sql() == 'NOT "active" = 1'

    def test_upper(self) -> None:
        row = TdsRow()
        expr = row.name.upper()
        assert expr.to_sql() == 'UPPER("name")'

    def test_lower(self) -> None:
        row = TdsRow()
        expr = row.name.lower()
        assert expr.to_sql() == 'LOWER("name")'

    def test_length(self) -> None:
        row = TdsRow()
        expr = row.name.length()
        assert expr.to_sql() == 'LENGTH("name")'

    def test_contains(self) -> None:
        row = TdsRow()
        expr = row.name.contains("ali")
        assert expr.to_sql() == "\"name\" LIKE '%ali%'"

    def test_ends_with(self) -> None:
        row = TdsRow()
        expr = row.name.ends_with("ce")
        assert expr.to_sql() == "\"name\" LIKE '%ce'"

    def test_is_null(self) -> None:
        row = TdsRow()
        expr = row.name.is_null()
        assert expr.to_sql() == '"name" IS NULL'

    def test_is_not_null(self) -> None:
        row = TdsRow()
        expr = row.name.is_not_null()
        assert expr.to_sql() == '"name" IS NOT NULL'

    def test_arithmetic(self) -> None:
        row = TdsRow()
        expr = row.price * row.quantity
        assert expr.to_sql() == '"price" * "quantity"'

    def test_literal_none(self) -> None:
        assert Literal(None).to_sql() == "NULL"

    def test_literal_string_escaping(self) -> None:
        assert Literal("it's").to_sql() == "'it''s'"


# ---------------------------------------------------------------------------
# 3. Frame from class
# ---------------------------------------------------------------------------


class TestFrameFromClass:
    def test_from_class_columns(self) -> None:
        model, cls = _make_model_and_class()
        frame = TdsFrame.from_class(cls, model)
        col_names = [c.name for c in frame.columns]
        assert col_names == ["firstName", "lastName", "age", "active"]

    def test_from_class_table_name(self) -> None:
        model, cls = _make_model_and_class()
        frame = TdsFrame.from_class(cls, model)
        assert frame._table_name == "Person"

    def test_from_class_custom_table_name(self) -> None:
        model, cls = _make_model_and_class()
        frame = TdsFrame.from_class(cls, model, table_name="people")
        assert frame._table_name == "people"


# ---------------------------------------------------------------------------
# 4-13. SQL generation
# ---------------------------------------------------------------------------


class TestSqlGeneration:
    def test_base_select(self) -> None:
        frame = _person_frame()
        sql = frame.to_sql()
        assert sql == 'SELECT "firstName", "lastName", "age", "active" FROM "person"'

    def test_filter(self) -> None:
        frame = _person_frame().filter(lambda r: r.age > 30)
        sql = frame.to_sql()
        assert "WHERE" in sql
        assert '"age" > 30' in sql

    def test_select(self) -> None:
        frame = _person_frame().select(["firstName", "age"])
        sql = frame.to_sql()
        assert 'SELECT "firstName", "age" FROM' in sql

    def test_sort_asc(self) -> None:
        frame = _person_frame().sort("age")
        sql = frame.to_sql()
        assert 'ORDER BY "age" ASC' in sql

    def test_sort_desc(self) -> None:
        frame = _person_frame().sort("age", ascending=False)
        sql = frame.to_sql()
        assert 'ORDER BY "age" DESC' in sql

    def test_limit(self) -> None:
        frame = _person_frame().limit(10)
        sql = frame.to_sql()
        assert "LIMIT 10" in sql

    def test_distinct(self) -> None:
        frame = _person_frame().distinct()
        sql = frame.to_sql()
        assert "SELECT DISTINCT *" in sql

    def test_group_by(self) -> None:
        frame = _person_frame().group_by(
            ["active"],
            [agg_count(alias="cnt"), agg_avg("age", alias="avg_age")],
        )
        sql = frame.to_sql()
        assert 'GROUP BY "active"' in sql
        assert 'COUNT(*) AS "cnt"' in sql
        assert 'AVG("age") AS "avg_age"' in sql

    def test_chained_operations(self) -> None:
        frame = _person_frame().filter(lambda r: r.age > 21).select(["firstName", "age"]).sort("age").limit(5)
        sql = frame.to_sql()
        # The SQL should contain nested subqueries
        assert "WHERE" in sql
        assert "ORDER BY" in sql
        assert "LIMIT 5" in sql
        assert '"firstName"' in sql

    def test_extend(self) -> None:
        frame = _person_frame().extend("nameUpper", lambda r: r.firstName.upper())
        sql = frame.to_sql()
        assert 'UPPER("firstName") AS "nameUpper"' in sql

    def test_rename(self) -> None:
        frame = _person_frame().rename("firstName", "first_name")
        sql = frame.to_sql()
        assert '"firstName" AS "first_name"' in sql

    def test_join(self) -> None:
        left = TdsFrame.from_table(
            "orders",
            [TdsColumn("id", TdsColumnType.INTEGER), TdsColumn("person_id", TdsColumnType.INTEGER)],
        )
        right = TdsFrame.from_table(
            "person",
            [TdsColumn("id", TdsColumnType.INTEGER), TdsColumn("name", TdsColumnType.STRING)],
        )
        frame = left.join(right, lambda lft, r: lft.person_id == r.id)
        sql = frame.to_sql()
        assert "INNER JOIN" in sql
        assert "ON" in sql
        assert "t1" in sql
        assert "t2" in sql

    def test_left_join(self) -> None:
        left = TdsFrame.from_table("a", [TdsColumn("id", TdsColumnType.INTEGER)])
        right = TdsFrame.from_table("b", [TdsColumn("a_id", TdsColumnType.INTEGER)])
        frame = left.join(right, lambda lft, r: lft.id == r.a_id, join_type="left")
        sql = frame.to_sql()
        assert "LEFT JOIN" in sql

    def test_group_by_with_sum_and_max(self) -> None:
        frame = _person_frame().group_by(
            ["active"],
            [agg_sum("age", alias="total_age"), agg_max("age", alias="max_age")],
        )
        sql = frame.to_sql()
        assert 'SUM("age") AS "total_age"' in sql
        assert 'MAX("age") AS "max_age"' in sql

    def test_immutability(self) -> None:
        """Transformations should not mutate the original frame."""
        base = _person_frame()
        filtered = base.filter(lambda r: r.age > 30)
        assert len(base._operations) == 0
        assert len(filtered._operations) == 1
