"""End-to-end integration test for the Pure-to-relational mapping layer.

Full pipeline: Pure source with Class + Mapping -> compile -> create SQLite
table with mapped names -> query via MappedTdsFrame -> verify results.
"""

from __future__ import annotations

import sqlite3

from legend.compiler.compiler import PureCompiler
from legend.core.m3.mapping import RelationalClassMapping
from legend.language.parser import parse_pure
from legend.tds.mapped_frame import MappedTdsFrame

TRADE_SOURCE = """
Class my::Trade
{
    id: Integer[1];
    ticker: String[1];
    quantity: Integer[1];
    price: Float[1];
    trader: String[1];
}

Mapping my::TradeMapping
(
    Trade: Relational
    {
        ~mainTable trade_table
        id: trade_table.trade_id,
        ticker: trade_table.ticker_symbol,
        quantity: trade_table.qty,
        price: trade_table.unit_price,
        trader: trade_table.trader_name
    }
)
"""


MULTI_CLASS_SOURCE = """
Class Trade
{
    id: Integer[1];
    ticker: String[1];
    quantity: Integer[1];
}

Class Position
{
    posId: Integer[1];
    account: String[1];
    balance: Float[1];
}

Mapping MultiMapping
(
    Trade: Relational
    {
        ~mainTable trade_tbl
        id: trade_tbl.t_id,
        ticker: trade_tbl.t_ticker,
        quantity: trade_tbl.t_qty
    }
    Position: Relational
    {
        ~mainTable position_tbl
        posId: position_tbl.p_id,
        account: position_tbl.p_account,
        balance: position_tbl.p_balance
    }
)
"""


class TestMappingEndToEnd:
    """Full pipeline tests for the mapping layer."""

    def test_full_pipeline_single_class(self) -> None:
        """Parse + compile + create SQLite table + query via mapped frame."""
        # 1. Parse and compile
        compiler = PureCompiler()
        model = compiler.compile(parse_pure(TRADE_SOURCE))

        # 2. Verify model elements
        cls = model.get_class("my::Trade")
        assert cls is not None
        assert len(cls.properties) == 5

        mapping = model.get_mapping("my::TradeMapping")
        assert mapping is not None
        cm = mapping.class_mappings[0]
        assert isinstance(cm, RelationalClassMapping)
        assert cm.target_class.raw_type is not None
        assert cm.target_class.raw_type.path == "my::Trade"

        # 3. Create SQLite table with mapped column names
        conn = sqlite3.connect(":memory:")
        conn.execute("""
            CREATE TABLE trade_table (
                trade_id INTEGER,
                ticker_symbol TEXT,
                qty INTEGER,
                unit_price REAL,
                trader_name TEXT
            )
        """)
        conn.execute("INSERT INTO trade_table VALUES (1, 'AAPL', 100, 150.50, 'Alice')")
        conn.execute("INSERT INTO trade_table VALUES (2, 'GOOG', 50, 2800.00, 'Bob')")
        conn.execute("INSERT INTO trade_table VALUES (3, 'MSFT', 200, 300.25, 'Alice')")

        # 4. Create mapped frame and query
        frame = MappedTdsFrame.from_mapping(cls, mapping, model)
        result = frame.execute(conn)

        assert len(result.rows) == 3
        assert result.rows[0] == [1, "AAPL", 100, 150.50, "Alice"]
        assert result.rows[1] == [2, "GOOG", 50, 2800.00, "Bob"]
        assert result.rows[2] == [3, "MSFT", 200, 300.25, "Alice"]

        # 5. Filter query
        filtered_frame = frame.filter(lambda r: r.trader_name == "Alice")
        filtered_result = filtered_frame.execute(conn)
        assert len(filtered_result.rows) == 2

        # 6. Sort query
        sorted_frame = frame.sort("qty", ascending=False)
        sorted_result = sorted_frame.execute(conn)
        assert sorted_result.rows[0][2] == 200  # qty=200 first

        # 7. Limit query
        limited_frame = frame.limit(2)
        limited_result = limited_frame.execute(conn)
        assert len(limited_result.rows) == 2

        conn.close()

    def test_full_pipeline_multiple_classes(self) -> None:
        """Parse + compile mapping with multiple class mappings."""
        compiler = PureCompiler()
        model = compiler.compile(parse_pure(MULTI_CLASS_SOURCE))

        mapping = model.get_mapping("MultiMapping")
        assert len(mapping.class_mappings) == 2

        # Test Trade mapping
        trade_cls = model.get_class("Trade")
        trade_frame = MappedTdsFrame.from_mapping(trade_cls, mapping, model)

        conn = sqlite3.connect(":memory:")
        conn.execute("CREATE TABLE trade_tbl (t_id INTEGER, t_ticker TEXT, t_qty INTEGER)")
        conn.execute("INSERT INTO trade_tbl VALUES (1, 'AAPL', 100)")

        result = trade_frame.execute(conn)
        assert len(result.rows) == 1
        assert result.rows[0] == [1, "AAPL", 100]

        # Test Position mapping
        pos_cls = model.get_class("Position")
        pos_frame = MappedTdsFrame.from_mapping(pos_cls, mapping, model)

        conn.execute("CREATE TABLE position_tbl (p_id INTEGER, p_account TEXT, p_balance REAL)")
        conn.execute("INSERT INTO position_tbl VALUES (10, 'ACC001', 50000.0)")

        pos_result = pos_frame.execute(conn)
        assert len(pos_result.rows) == 1
        assert pos_result.rows[0] == [10, "ACC001", 50000.0]

        conn.close()

    def test_sql_generation_uses_mapped_names(self) -> None:
        """Verify that generated SQL references mapped column/table names."""
        compiler = PureCompiler()
        model = compiler.compile(parse_pure(TRADE_SOURCE))

        cls = model.get_class("my::Trade")
        mapping = model.get_mapping("my::TradeMapping")
        frame = MappedTdsFrame.from_mapping(cls, mapping, model)

        sql = frame.to_sql()

        # Table name
        assert "trade_table" in sql

        # Mapped column names
        assert "trade_id" in sql
        assert "ticker_symbol" in sql
        assert "qty" in sql
        assert "unit_price" in sql
        assert "trader_name" in sql

    def test_mapping_with_select_operation(self) -> None:
        """Test selecting specific mapped columns."""
        compiler = PureCompiler()
        model = compiler.compile(parse_pure(TRADE_SOURCE))

        cls = model.get_class("my::Trade")
        mapping = model.get_mapping("my::TradeMapping")
        frame = MappedTdsFrame.from_mapping(cls, mapping, model)

        selected = frame.select(["trade_id", "ticker_symbol"])
        sql = selected.to_sql()
        assert "trade_id" in sql
        assert "ticker_symbol" in sql

        conn = sqlite3.connect(":memory:")
        conn.execute("""
            CREATE TABLE trade_table (
                trade_id INTEGER,
                ticker_symbol TEXT,
                qty INTEGER,
                unit_price REAL,
                trader_name TEXT
            )
        """)
        conn.execute("INSERT INTO trade_table VALUES (1, 'AAPL', 100, 150.50, 'Alice')")

        result = selected.execute(conn)
        assert len(result.rows) == 1
        assert result.rows[0] == [1, "AAPL"]
        conn.close()

    def test_mapping_roundtrip_column_types(self) -> None:
        """Verify that TDS column types are correctly derived from mapped class properties."""
        compiler = PureCompiler()
        model = compiler.compile(parse_pure(TRADE_SOURCE))

        cls = model.get_class("my::Trade")
        mapping = model.get_mapping("my::TradeMapping")
        frame = MappedTdsFrame.from_mapping(cls, mapping, model)

        columns = frame.columns
        col_map = {c.name: c for c in columns}
        from legend.tds.columns import TdsColumnType

        assert col_map["trade_id"].type == TdsColumnType.INTEGER
        assert col_map["ticker_symbol"].type == TdsColumnType.STRING
        assert col_map["qty"].type == TdsColumnType.INTEGER
        assert col_map["unit_price"].type == TdsColumnType.FLOAT
        assert col_map["trader_name"].type == TdsColumnType.STRING
