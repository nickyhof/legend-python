"""Tests for execution plan generation, serialization, and execution."""

from __future__ import annotations

import json
import sqlite3

import pytest

from legend.execution.executor import PlanExecutor
from legend.execution.plan import (
    ConstantNode,
    ExecutionPlan,
    FilterNode,
    ProjectionNode,
    ResultColumn,
    SequenceNode,
    SQLExecutionNode,
)
from legend.tds.aggregations import Aggregation
from legend.tds.columns import TdsColumn, TdsColumnType
from legend.tds.frame import TdsFrame

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture()
def trade_frame() -> TdsFrame:
    """A simple TdsFrame representing a Trade table."""
    columns = [
        TdsColumn(name="ticker", type=TdsColumnType.STRING),
        TdsColumn(name="quantity", type=TdsColumnType.INTEGER),
        TdsColumn(name="price", type=TdsColumnType.FLOAT),
    ]
    return TdsFrame.from_table("Trade", columns)


@pytest.fixture()
def trade_db():
    """In-memory SQLite database with sample trade data."""
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE Trade (ticker TEXT, quantity INTEGER, price REAL)")
    conn.executemany(
        "INSERT INTO Trade VALUES (?, ?, ?)",
        [
            ("AAPL", 100, 150.0),
            ("GOOG", 200, 2800.0),
            ("MSFT", 50, 300.0),
            ("AAPL", 300, 155.0),
            ("GOOG", 75, 2750.0),
        ],
    )
    conn.commit()
    yield conn
    conn.close()


# ---------------------------------------------------------------------------
# Plan generation — simple frame
# ---------------------------------------------------------------------------


class TestPlanGeneration:
    def test_simple_frame_generates_plan(self, trade_frame: TdsFrame) -> None:
        plan = trade_frame.to_plan()
        assert isinstance(plan, ExecutionPlan)
        assert isinstance(plan.root_node, SQLExecutionNode)

    def test_plan_contains_correct_sql(self, trade_frame: TdsFrame) -> None:
        plan = trade_frame.to_plan()
        node = plan.root_node
        assert isinstance(node, SQLExecutionNode)
        assert "Trade" in node.sql_query
        assert "ticker" in node.sql_query

    def test_plan_has_result_columns(self, trade_frame: TdsFrame) -> None:
        plan = trade_frame.to_plan()
        node = plan.root_node
        assert isinstance(node, SQLExecutionNode)
        assert len(node.result_columns) == 3
        names = [rc.name for rc in node.result_columns]
        assert names == ["ticker", "quantity", "price"]

    def test_plan_result_column_types(self, trade_frame: TdsFrame) -> None:
        plan = trade_frame.to_plan()
        node = plan.root_node
        assert isinstance(node, SQLExecutionNode)
        type_map = {rc.name: rc.type for rc in node.result_columns}
        assert type_map["ticker"] == "VARCHAR"
        assert type_map["quantity"] == "INTEGER"
        assert type_map["price"] == "DOUBLE"

    def test_plan_connection_info(self, trade_frame: TdsFrame) -> None:
        plan = trade_frame.to_plan(connection_info="jdbc:h2:mem:test")
        node = plan.root_node
        assert isinstance(node, SQLExecutionNode)
        assert node.connection_info == "jdbc:h2:mem:test"

    def test_to_plan_method_on_frame(self, trade_frame: TdsFrame) -> None:
        """Verify TdsFrame.to_plan() returns a valid plan."""
        plan = trade_frame.to_plan(dialect="default")
        assert isinstance(plan, ExecutionPlan)
        assert isinstance(plan.root_node, SQLExecutionNode)


# ---------------------------------------------------------------------------
# Complex plans
# ---------------------------------------------------------------------------


class TestComplexPlans:
    def test_filter_select_sort_limit(self, trade_frame: TdsFrame) -> None:
        frame = (
            trade_frame.filter(lambda r: r.quantity > 50)
            .select(["ticker", "quantity"])
            .sort("price", ascending=False)
            .limit(10)
        )
        plan = frame.to_plan()
        node = plan.root_node
        assert isinstance(node, SQLExecutionNode)
        sql = node.sql_query
        assert "WHERE" in sql
        assert "ORDER BY" in sql
        assert "LIMIT" in sql
        # Result columns should reflect the select
        names = [rc.name for rc in node.result_columns]
        assert "ticker" in names
        assert "quantity" in names

    def test_group_by_plan(self, trade_frame: TdsFrame) -> None:
        frame = trade_frame.group_by(
            ["ticker"],
            [
                Aggregation(function="sum", column="quantity", alias="total_qty"),
                Aggregation(column=None, function="count", alias="trade_count"),
            ],
        )
        plan = frame.to_plan()
        node = plan.root_node
        assert isinstance(node, SQLExecutionNode)
        assert "GROUP BY" in node.sql_query
        names = [rc.name for rc in node.result_columns]
        assert "ticker" in names
        assert "total_qty" in names
        assert "trade_count" in names
        # Check inferred types
        type_map = {rc.name: rc.type for rc in node.result_columns}
        assert type_map["trade_count"] == "INTEGER"

    def test_extend_adds_column(self, trade_frame: TdsFrame) -> None:
        frame = trade_frame.extend("value", lambda r: r.quantity * r.price)
        plan = frame.to_plan()
        node = plan.root_node
        assert isinstance(node, SQLExecutionNode)
        names = [rc.name for rc in node.result_columns]
        assert "value" in names

    def test_distinct_plan(self, trade_frame: TdsFrame) -> None:
        frame = trade_frame.select(["ticker"]).distinct()
        plan = frame.to_plan()
        node = plan.root_node
        assert isinstance(node, SQLExecutionNode)
        assert "DISTINCT" in node.sql_query

    def test_optimized_plan(self, trade_frame: TdsFrame) -> None:
        """Optimized plan should still produce a valid plan."""
        frame = trade_frame.select(["ticker", "quantity"]).filter(lambda r: r.quantity > 50)
        plan = frame.to_plan(optimize=True)
        assert isinstance(plan, ExecutionPlan)
        assert isinstance(plan.root_node, SQLExecutionNode)


# ---------------------------------------------------------------------------
# Serialization
# ---------------------------------------------------------------------------


class TestPlanSerialization:
    def test_to_dict_basic(self, trade_frame: TdsFrame) -> None:
        plan = trade_frame.to_plan()
        d = plan.to_dict()
        assert d["_type"] == "executionPlan"
        assert "rootExecutionNode" in d
        root = d["rootExecutionNode"]
        assert root["node_type"] == "sql"
        assert "sql_query" in root
        assert "result_columns" in root

    def test_round_trip(self, trade_frame: TdsFrame) -> None:
        plan = trade_frame.to_plan(connection_info="test-db")
        d = plan.to_dict()

        # Ensure JSON-serializable
        json_str = json.dumps(d)
        d2 = json.loads(json_str)

        plan2 = ExecutionPlan.from_dict(d2)
        assert isinstance(plan2.root_node, SQLExecutionNode)
        assert plan2.root_node.sql_query == plan.root_node.sql_query
        assert plan2.root_node.connection_info == "test-db"
        assert len(plan2.root_node.result_columns) == len(plan.root_node.result_columns)

    def test_round_trip_complex(self, trade_frame: TdsFrame) -> None:
        frame = (
            trade_frame.filter(lambda r: r.quantity > 100)
            .select(["ticker", "quantity"])
            .sort("quantity", ascending=False)
            .limit(5)
        )
        plan = frame.to_plan()
        d = plan.to_dict()
        plan2 = ExecutionPlan.from_dict(d)
        assert isinstance(plan2.root_node, SQLExecutionNode)
        assert plan2.root_node.sql_query == plan.root_node.sql_query

    def test_from_dict_filter_node(self) -> None:
        d = {
            "rootExecutionNode": {
                "node_type": "filter",
                "predicate_description": "x > 10",
            },
        }
        plan = ExecutionPlan.from_dict(d)
        assert isinstance(plan.root_node, FilterNode)
        assert plan.root_node.predicate_description == "x > 10"

    def test_from_dict_projection_node(self) -> None:
        d = {
            "rootExecutionNode": {
                "node_type": "projection",
                "columns": ["a", "b"],
            },
        }
        plan = ExecutionPlan.from_dict(d)
        assert isinstance(plan.root_node, ProjectionNode)
        assert plan.root_node.columns == ["a", "b"]

    def test_from_dict_sequence_node(self) -> None:
        d = {
            "rootExecutionNode": {
                "node_type": "sequence",
                "children": [
                    {"node_type": "sql", "sql_query": "SELECT 1"},
                    {"node_type": "sql", "sql_query": "SELECT 2"},
                ],
            },
        }
        plan = ExecutionPlan.from_dict(d)
        assert isinstance(plan.root_node, SequenceNode)
        assert len(plan.root_node.children) == 2

    def test_from_dict_constant_node(self) -> None:
        d = {
            "rootExecutionNode": {
                "node_type": "constant",
                "values": [1, 2, 3],
            },
        }
        plan = ExecutionPlan.from_dict(d)
        assert isinstance(plan.root_node, ConstantNode)
        assert plan.root_node.values == [1, 2, 3]

    def test_template_functions_round_trip(self) -> None:
        plan = ExecutionPlan(
            root_node=SQLExecutionNode(node_type="sql", sql_query="SELECT 1"),
            template_functions=["fn1", "fn2"],
        )
        d = plan.to_dict()
        assert d["templateFunctions"] == ["fn1", "fn2"]
        plan2 = ExecutionPlan.from_dict(d)
        assert plan2.template_functions == ["fn1", "fn2"]


# ---------------------------------------------------------------------------
# Describe
# ---------------------------------------------------------------------------


class TestPlanDescribe:
    def test_describe_simple(self, trade_frame: TdsFrame) -> None:
        plan = trade_frame.to_plan()
        desc = plan.describe()
        assert "ExecutionPlan" in desc
        assert "SQL" in desc
        assert "Trade" in desc
        assert "Columns:" in desc

    def test_describe_with_connection_info(self, trade_frame: TdsFrame) -> None:
        plan = trade_frame.to_plan(connection_info="my-db")
        desc = plan.describe()
        assert "[my-db]" in desc

    def test_describe_multiline(self, trade_frame: TdsFrame) -> None:
        plan = trade_frame.to_plan()
        lines = plan.describe().split("\n")
        assert len(lines) >= 3  # Header + SQL line + query + columns


# ---------------------------------------------------------------------------
# Execution
# ---------------------------------------------------------------------------


class TestPlanExecution:
    def test_execute_simple(self, trade_frame: TdsFrame, trade_db) -> None:
        plan = trade_frame.to_plan()
        executor = PlanExecutor()
        result = executor.execute(plan, trade_db)
        assert len(result.columns) == 3
        assert len(result.rows) == 5

    def test_execute_with_filter(self, trade_frame: TdsFrame, trade_db) -> None:
        frame = trade_frame.filter(lambda r: r.quantity > 100)
        plan = frame.to_plan()
        executor = PlanExecutor()
        result = executor.execute(plan, trade_db)
        # Only GOOG(200), AAPL(300) should match
        assert len(result.rows) == 2
        quantities = [row[1] for row in result.rows]
        assert all(q > 100 for q in quantities)

    def test_execute_matches_direct(self, trade_frame: TdsFrame, trade_db) -> None:
        """Plan execution should match direct frame execution."""
        frame = trade_frame.filter(lambda r: r.quantity > 50).select(["ticker", "quantity"])

        # Direct execution
        direct_result = frame.execute(trade_db)

        # Plan execution
        plan = frame.to_plan()
        executor = PlanExecutor()
        plan_result = executor.execute(plan, trade_db)

        assert len(plan_result.rows) == len(direct_result.rows)
        assert plan_result.rows == direct_result.rows

    def test_execute_group_by(self, trade_frame: TdsFrame, trade_db) -> None:
        frame = trade_frame.group_by(
            ["ticker"],
            [Aggregation(function="sum", column="quantity", alias="total_qty")],
        )
        plan = frame.to_plan()
        executor = PlanExecutor()
        result = executor.execute(plan, trade_db)
        assert len(result.columns) == 2
        # Should have AAPL, GOOG, MSFT groups
        assert len(result.rows) == 3

    def test_execute_constant_node(self) -> None:
        plan = ExecutionPlan(root_node=ConstantNode(node_type="constant", values=["hello", "world"]))
        executor = PlanExecutor()
        result = executor.execute(plan, connection=None)
        assert len(result.rows) == 2
        assert result.rows[0] == ["hello"]
        assert result.rows[1] == ["world"]

    def test_execute_sequence_node(self, trade_db) -> None:
        """Sequence executes children in order, returns last result."""
        plan = ExecutionPlan(
            root_node=SequenceNode(
                node_type="sequence",
                children=[
                    SQLExecutionNode(
                        node_type="sql",
                        sql_query="SELECT 1 AS x",
                        result_columns=[ResultColumn(name="x", type="INTEGER")],
                    ),
                    SQLExecutionNode(
                        node_type="sql",
                        sql_query="SELECT 2 AS y",
                        result_columns=[ResultColumn(name="y", type="INTEGER")],
                    ),
                ],
            )
        )
        executor = PlanExecutor()
        result = executor.execute(plan, trade_db)
        assert result.rows == [[2]]
