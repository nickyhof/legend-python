"""Tests for TableManager — creating tables from Pure Class definitions."""

from legend.core.m3.generic_types import GenericType
from legend.core.m3.multiplicity import PURE_ONE, ZERO_ONE
from legend.core.m3.properties import Property
from legend.core.m3.types import Class, PrimitiveType
from legend.store.relational.connection import SqliteConnection
from legend.store.relational.table_manager import TableManager


def _make_primitive(name: str) -> PrimitiveType:
    return PrimitiveType(name=name)


def _make_generic(prim: PrimitiveType) -> GenericType:
    return GenericType(raw_type=prim)


def _make_person_class() -> Class:
    """Create a simple Person class with name: String, age: Integer, active: Boolean."""
    string_type = _make_primitive("String")
    int_type = _make_primitive("Integer")
    bool_type = _make_primitive("Boolean")

    cls = Class(name="Person")
    cls.properties = [
        Property(name="name", generic_type=_make_generic(string_type), multiplicity=PURE_ONE),
        Property(name="age", generic_type=_make_generic(int_type), multiplicity=PURE_ONE),
        Property(name="active", generic_type=_make_generic(bool_type), multiplicity=ZERO_ONE),
    ]
    return cls


class TestTableManager:
    def test_create_table_from_class(self) -> None:
        conn = SqliteConnection()
        mgr = TableManager(conn)
        cls = _make_person_class()
        table_name = mgr.create_table(cls)
        assert table_name == "Person"
        assert mgr.table_exists("Person")
        conn.close()

    def test_create_table_custom_name(self) -> None:
        conn = SqliteConnection()
        mgr = TableManager(conn)
        cls = _make_person_class()
        table_name = mgr.create_table(cls, table_name="people")
        assert table_name == "people"
        assert mgr.table_exists("people")
        conn.close()

    def test_insert_and_query_instances(self) -> None:
        conn = SqliteConnection()
        mgr = TableManager(conn)
        cls = _make_person_class()
        mgr.create_table(cls)
        count = mgr.insert_instances(
            cls,
            [
                {"name": "Alice", "age": 30, "active": True},
                {"name": "Bob", "age": 25, "active": False},
            ],
        )
        assert count == 2
        result = conn.execute_sql('SELECT * FROM "Person" ORDER BY "age"')
        assert result.columns == ["name", "age", "active"]
        assert result.rows[0][0] == "Bob"
        assert result.rows[1][0] == "Alice"
        conn.close()

    def test_type_mapping(self) -> None:
        """Verify Pure type -> SQL type mapping for common types."""
        conn = SqliteConnection()
        mgr = TableManager(conn)

        type_checks = {
            "String": "TEXT",
            "Integer": "INTEGER",
            "Float": "REAL",
            "Boolean": "BOOLEAN",
            "Date": "DATE",
            "DateTime": "TIMESTAMP",
            "StrictDate": "DATE",
            "Decimal": "DECIMAL",
            "Number": "NUMERIC",
        }
        for pure_name, expected_sql in type_checks.items():
            prim = _make_primitive(pure_name)
            gt = _make_generic(prim)
            result = mgr._pure_type_to_sql_type(gt)
            assert result == expected_sql, f"{pure_name} -> {result}, expected {expected_sql}"
        conn.close()

    def test_table_exists_false(self) -> None:
        conn = SqliteConnection()
        mgr = TableManager(conn)
        assert not mgr.table_exists("nonexistent")
        conn.close()

    def test_drop_table(self) -> None:
        conn = SqliteConnection()
        mgr = TableManager(conn)
        cls = _make_person_class()
        mgr.create_table(cls)
        assert mgr.table_exists("Person")
        mgr.drop_table("Person")
        assert not mgr.table_exists("Person")
        conn.close()
