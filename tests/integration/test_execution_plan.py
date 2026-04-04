"""Integration test: Pure class -> TdsFrame -> ExecutionPlan -> execute -> verify.

Tests the full pipeline from model definition through plan-based execution,
verifying that plan execution produces identical results to direct execution.
"""

from __future__ import annotations

from legend.compiler import PureCompiler
from legend.core.m3.packages import PackageableElement
from legend.execution.executor import PlanExecutor
from legend.execution.plan import ExecutionPlan, SQLExecutionNode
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


class TestExecutionPlanIntegration:
    """Full pipeline: Pure class -> TdsFrame -> plan -> execute -> verify."""

    def test_simple_plan_matches_direct(self) -> None:
        _model, conn, frame = _setup()

        # Direct execution
        direct = frame.execute(conn._conn)

        # Plan-based execution
        plan = frame.to_plan()
        assert isinstance(plan, ExecutionPlan)
        assert isinstance(plan.root_node, SQLExecutionNode)

        executor = PlanExecutor()
        plan_result = executor.execute(plan, conn._conn)

        assert len(plan_result.rows) == len(direct.rows)
        assert plan_result.rows == direct.rows

    def test_filtered_plan_matches_direct(self) -> None:
        _model, conn, frame = _setup()

        filtered = frame.filter(lambda r: r.quantity > 60)

        direct = filtered.execute(conn._conn)
        plan = filtered.to_plan()
        plan_result = PlanExecutor().execute(plan, conn._conn)

        assert len(plan_result.rows) == len(direct.rows)
        assert plan_result.rows == direct.rows

    def test_select_sort_limit_plan(self) -> None:
        _model, conn, frame = _setup()

        query = frame.select(["ticker", "quantity"]).sort("quantity", ascending=False).limit(3)

        direct = query.execute(conn._conn)
        plan = query.to_plan()
        plan_result = PlanExecutor().execute(plan, conn._conn)

        assert plan_result.rows == direct.rows
        # Top 3 by quantity desc: 200, 100, 75
        quantities = [row[1] for row in plan_result.rows]
        assert quantities == [200.0, 100.0, 75.0]

    def test_group_by_plan(self) -> None:
        _model, conn, frame = _setup()

        grouped = frame.group_by(
            ["ticker"],
            [
                agg_sum("quantity", alias="total_qty"),
                agg_count(alias="trade_count"),
            ],
        )

        direct = grouped.execute(conn._conn)
        plan = grouped.to_plan()
        plan_result = PlanExecutor().execute(plan, conn._conn)

        assert len(plan_result.rows) == len(direct.rows)
        assert sorted(plan_result.rows) == sorted(direct.rows)

    def test_plan_serialization_and_execution(self) -> None:
        """Serialize plan to dict, deserialize, execute — still correct."""
        _model, conn, frame = _setup()

        query = frame.filter(lambda r: r.price > 200).select(["ticker", "price"])

        plan = query.to_plan()
        d = plan.to_dict()
        plan2 = ExecutionPlan.from_dict(d)

        result = PlanExecutor().execute(plan2, conn._conn)
        assert len(result.rows) > 0
        # All prices should be > 200
        prices = [row[1] for row in result.rows]
        assert all(p > 200 for p in prices)

    def test_plan_describe_output(self) -> None:
        _model, conn, frame = _setup()

        query = frame.filter(lambda r: r.quantity > 100).select(["ticker", "quantity"])
        plan = query.to_plan()
        desc = plan.describe()

        assert "ExecutionPlan" in desc
        assert "SQL" in desc
        assert "Columns:" in desc

    def test_optimized_plan_matches_direct(self) -> None:
        """Optimized plan should produce same results as direct execution."""
        _model, conn, frame = _setup()

        query = frame.select(["ticker", "quantity"]).filter(lambda r: r.quantity > 60)

        direct = query.execute(conn._conn)
        plan = query.to_plan(optimize=True)
        plan_result = PlanExecutor().execute(plan, conn._conn)

        assert sorted(plan_result.rows) == sorted(direct.rows)
