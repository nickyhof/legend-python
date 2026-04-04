"""Tests for SQLite connection implementation."""

from legend.store.relational.connection import SqliteConnection


class TestSqliteConnection:
    def test_creates_in_memory_database(self) -> None:
        conn = SqliteConnection()
        result = conn.execute_sql("SELECT 1 AS val")
        assert result.columns == ["val"]
        assert result.rows == [[1]]
        conn.close()

    def test_execute_ddl_create_table(self) -> None:
        conn = SqliteConnection()
        conn.execute_sql("CREATE TABLE test_table (id INTEGER PRIMARY KEY, name TEXT)")
        result = conn.execute_sql("SELECT name FROM sqlite_master WHERE type='table' AND name='test_table'")
        assert result.rows == [["test_table"]]
        conn.close()

    def test_execute_insert_and_select(self) -> None:
        conn = SqliteConnection()
        conn.execute_sql("CREATE TABLE items (id INTEGER, label TEXT)")
        conn.execute_sql("INSERT INTO items (id, label) VALUES (?, ?)", [1, "alpha"])
        conn.execute_sql("INSERT INTO items (id, label) VALUES (?, ?)", [2, "beta"])
        result = conn.execute_sql("SELECT id, label FROM items ORDER BY id")
        assert result.columns == ["id", "label"]
        assert result.rows == [[1, "alpha"], [2, "beta"]]
        conn.close()

    def test_result_columns_and_rows(self) -> None:
        conn = SqliteConnection()
        conn.execute_sql("CREATE TABLE people (name TEXT, age INTEGER)")
        conn.execute_sql("INSERT INTO people VALUES (?, ?)", ["Alice", 30])
        conn.execute_sql("INSERT INTO people VALUES (?, ?)", ["Bob", 25])
        result = conn.execute_sql("SELECT name, age FROM people ORDER BY age")
        assert result.columns == ["name", "age"]
        assert len(result.rows) == 2
        assert result.rows[0] == ["Bob", 25]
        assert result.rows[1] == ["Alice", 30]
        conn.close()

    def test_execute_raw(self) -> None:
        conn = SqliteConnection()
        conn.execute_raw("CREATE TABLE raw_test (x INTEGER); INSERT INTO raw_test VALUES (42);")
        result = conn.execute_sql("SELECT x FROM raw_test")
        assert result.rows == [[42]]
        conn.close()
