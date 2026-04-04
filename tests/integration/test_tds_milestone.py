"""TDS milestone integration test: Pure model → table creation → TDS queries → results."""

from __future__ import annotations

from legend.compiler import PureCompiler
from legend.core.m3.packages import PackageableElement
from legend.language.parser import parse_pure
from legend.store.relational.connection import SqliteConnection
from legend.store.relational.table_manager import TableManager
from legend.tds import TdsFrame, agg_count, agg_sum


def _setup():
    """Parse + compile a Pure model, create a SQLite table, insert test data."""
    source = """
    Class my::Trade
    {
        id: Integer[1];
        ticker: String[1];
        quantity: Float[1];
        price: Float[1];
        trader: String[1];
    }
    """
    elements = [e for e in parse_pure(source) if isinstance(e, PackageableElement)]
    compiler = PureCompiler()
    model = compiler.compile(elements)
    trade_class = model.get_class("my::Trade")

    conn = SqliteConnection(":memory:")
    mgr = TableManager(conn)
    mgr.create_table(trade_class)
    mgr.insert_instances(
        trade_class,
        [
            {"id": 1, "ticker": "AAPL", "quantity": 100.0, "price": 150.0, "trader": "Alice"},
            {"id": 2, "ticker": "GOOG", "quantity": 50.0, "price": 2800.0, "trader": "Bob"},
            {"id": 3, "ticker": "AAPL", "quantity": 200.0, "price": 155.0, "trader": "Alice"},
            {"id": 4, "ticker": "MSFT", "quantity": 75.0, "price": 300.0, "trader": "Charlie"},
            {"id": 5, "ticker": "GOOG", "quantity": 30.0, "price": 2750.0, "trader": "Bob"},
            {"id": 6, "ticker": "AAPL", "quantity": 50.0, "price": 148.0, "trader": "Charlie"},
        ],
    )

    frame = TdsFrame.from_class(trade_class, model)
    return model, conn, frame


class TestTdsMilestone:
    """The TDS milestone from the implementation plan."""

    def test_basic_select_all(self):
        _, conn, frame = _setup()
        result = frame.execute(conn._conn)
        assert len(result.rows) == 6

    def test_filter_by_quantity(self):
        _, conn, frame = _setup()
        result = frame.filter(lambda r: r.quantity > 75).execute(conn._conn)
        # id=1 (100), id=3 (200) match
        quantities = [row[2] for row in result.rows]
        assert all(q > 75 for q in quantities)
        assert len(result.rows) == 2

    def test_filter_and_select(self):
        _, conn, frame = _setup()
        result = frame.filter(lambda r: r.quantity > 75).select(["ticker", "quantity"]).execute(conn._conn)
        assert len(result.columns) == 2
        col_names = [c.name for c in result.columns]
        assert "ticker" in col_names
        assert "quantity" in col_names
        assert len(result.rows) == 2

    def test_sort_and_limit(self):
        _, conn, frame = _setup()
        result = frame.sort("price", ascending=False).limit(3).execute(conn._conn)
        assert len(result.rows) == 3
        # Prices should be in descending order
        prices = [row[3] for row in result.rows]
        assert prices == sorted(prices, reverse=True)

    def test_distinct_tickers(self):
        _, conn, frame = _setup()
        result = frame.select(["ticker"]).distinct().execute(conn._conn)
        tickers = [row[0] for row in result.rows]
        assert len(tickers) == len(set(tickers))
        assert set(tickers) == {"AAPL", "GOOG", "MSFT"}

    def test_group_by_with_aggregations(self):
        _, conn, frame = _setup()
        result = (
            frame.group_by(
                keys=["ticker"],
                aggregations=[
                    agg_count(alias="trade_count"),
                    agg_sum("quantity", alias="total_qty"),
                ],
            )
            .sort("ticker")
            .execute(conn._conn)
        )
        rows_by_ticker = {row[0]: row for row in result.rows}
        # AAPL: 3 trades, total qty 350
        assert rows_by_ticker["AAPL"][1] == 3
        assert rows_by_ticker["AAPL"][2] == 350.0
        # GOOG: 2 trades, total qty 80
        assert rows_by_ticker["GOOG"][1] == 2
        assert rows_by_ticker["GOOG"][2] == 80.0

    def test_filter_by_string(self):
        _, conn, frame = _setup()
        result = frame.filter(lambda r: r.trader == "Alice").execute(conn._conn)
        assert len(result.rows) == 2
        traders = [row[4] for row in result.rows]
        assert all(t == "Alice" for t in traders)

    def test_chained_operations(self):
        """Full pipeline: filter → select → sort → limit."""
        _, conn, frame = _setup()
        result = (
            frame.filter(lambda r: r.ticker == "AAPL")
            .select(["ticker", "quantity", "price"])
            .sort("price", ascending=False)
            .limit(2)
            .execute(conn._conn)
        )
        assert len(result.rows) == 2
        # All should be AAPL
        assert all(row[0] == "AAPL" for row in result.rows)
        # Prices in descending order
        prices = [row[2] for row in result.rows]
        assert prices == sorted(prices, reverse=True)

    def test_result_to_dicts(self):
        _, conn, frame = _setup()
        result = frame.filter(lambda r: r.id == 1).execute(conn._conn)
        dicts = result.to_dicts()
        assert len(dicts) == 1
        assert dicts[0]["ticker"] == "AAPL"
        assert dicts[0]["quantity"] == 100.0

    def test_sql_generation(self):
        """Verify SQL string is produced (not just execution)."""
        _, _, frame = _setup()
        sql = frame.filter(lambda r: r.quantity > 100).select(["ticker"]).to_sql()
        assert "SELECT" in sql
        assert "WHERE" in sql
        assert "quantity" in sql


class TestStoreTableManager:
    """Test the store layer's table management with a Pure model."""

    def test_create_and_query(self):
        source = """
        Class my::Person
        {
            name: String[1];
            age: Integer[1];
        }
        """
        elements = [e for e in parse_pure(source) if isinstance(e, PackageableElement)]
        model = PureCompiler().compile(elements)
        person_class = model.get_class("my::Person")

        conn = SqliteConnection(":memory:")
        mgr = TableManager(conn)
        mgr.create_table(person_class)
        mgr.insert_instances(
            person_class,
            [
                {"name": "Alice", "age": 30},
                {"name": "Bob", "age": 25},
            ],
        )

        frame = TdsFrame.from_class(person_class, model)
        result = frame.filter(lambda r: r.age > 27).execute(conn._conn)
        assert len(result.rows) == 1
        dicts = result.to_dicts()
        assert dicts[0]["name"] == "Alice"
