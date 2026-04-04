"""Integration test: SDLC JSON loading -> compile -> query via TDS.

Creates a realistic multi-element SDLC JSON, loads it, compiles it,
verifies the model, and then queries via MappedTdsFrame.
"""

from __future__ import annotations

import json
import sqlite3

from legend.core.m3.mapping import RelationalClassMapping
from legend.core.m3.service import PureSingleExecution
from legend.protocol.serialization import from_sdlc_json
from legend.tds.mapped_frame import MappedTdsFrame

# A realistic SDLC JSON with multiple element types
SDLC_PAYLOAD = json.dumps(
    {
        "_type": "data",
        "serializer": {"name": "pure", "version": "vX_X_X"},
        "origin": {
            "_type": "pointer",
            "sdlcInfo": {
                "_type": "alloy",
                "project": "com.example:trading",
                "version": "2.0.0",
            },
        },
        "elements": [
            {
                "_type": "class",
                "package": "trading::model",
                "name": "Instrument",
                "properties": [
                    {
                        "name": "symbol",
                        "type": "String",
                        "multiplicity": {"lowerBound": 1, "upperBound": 1},
                    },
                    {
                        "name": "description",
                        "type": "String",
                        "multiplicity": {"lowerBound": 0, "upperBound": 1},
                    },
                ],
            },
            {
                "_type": "class",
                "package": "trading::model",
                "name": "Trade",
                "properties": [
                    {
                        "name": "tradeId",
                        "type": "Integer",
                        "multiplicity": {"lowerBound": 1, "upperBound": 1},
                    },
                    {
                        "name": "quantity",
                        "type": "Integer",
                        "multiplicity": {"lowerBound": 1, "upperBound": 1},
                    },
                    {
                        "name": "price",
                        "type": "Float",
                        "multiplicity": {"lowerBound": 1, "upperBound": 1},
                    },
                    {
                        "name": "trader",
                        "type": "String",
                        "multiplicity": {"lowerBound": 1, "upperBound": 1},
                    },
                ],
                "superTypes": ["trading::model::Instrument"],
                "stereotypes": [
                    {"profile": "doc", "value": "entity"},
                ],
                "taggedValues": [
                    {
                        "tag": {"profile": "doc", "value": "doc"},
                        "value": "A trade execution",
                    }
                ],
            },
            {
                "_type": "Enumeration",
                "package": "trading::model",
                "name": "Side",
                "values": [{"value": "BUY"}, {"value": "SELL"}],
            },
            {
                "_type": "function",
                "package": "trading::query",
                "name": "tradesByTrader",
                "parameters": [
                    {
                        "name": "traderName",
                        "type": "String",
                        "multiplicity": {"lowerBound": 1, "upperBound": 1},
                    }
                ],
                "returnType": "trading::model::Trade",
                "returnMultiplicity": {"lowerBound": 0},
            },
            {
                "_type": "mapping",
                "package": "trading::store",
                "name": "TradeMapping",
                "classMappings": [
                    {
                        "_type": "relational",
                        "class": "trading::model::Trade",
                        "root": True,
                        "mainTable": {"table": "trade_executions"},
                        "propertyMappings": [
                            {
                                "property": {"property": "tradeId"},
                                "relationalOperation": {"column": "t_id"},
                            },
                            {
                                "property": {"property": "quantity"},
                                "relationalOperation": {"column": "t_qty"},
                            },
                            {
                                "property": {"property": "price"},
                                "relationalOperation": {"column": "t_price"},
                            },
                            {
                                "property": {"property": "trader"},
                                "relationalOperation": {"column": "t_trader"},
                            },
                        ],
                    }
                ],
            },
            {
                "_type": "service",
                "package": "trading::api",
                "name": "TradeService",
                "pattern": "/api/trades",
                "documentation": "Query all trades",
                "execution": {
                    "_type": "pureSingleExecution",
                    "func": "trading::query::tradesByTrader",
                    "mapping": "trading::store::TradeMapping",
                },
                "parameters": [],
            },
        ],
    }
)


class TestSdlcLoadingIntegration:
    """Full pipeline: SDLC JSON -> compile -> verify -> query via TDS."""

    def test_load_and_verify_model(self) -> None:
        model = from_sdlc_json(SDLC_PAYLOAD)

        # Verify classes
        instrument = model.get_class("trading::model::Instrument")
        assert instrument is not None
        trade = model.get_class("trading::model::Trade")
        assert trade is not None

        # Verify inheritance
        assert trade.generalizations[0].general.raw_type is instrument
        # Inherited properties
        assert trade.get_property("symbol") is not None
        assert trade.get_property("description") is not None

        # Verify enumeration
        side = model.get_enumeration("trading::model::Side")
        assert {v.name for v in side.values} == {"BUY", "SELL"}

        # Verify function
        funcs = model.get_functions("trading::query::tradesByTrader")
        assert len(funcs) == 1
        assert funcs[0].function_type.return_multiplicity.upper_bound is None

        # Verify mapping
        mapping = model.get_mapping("trading::store::TradeMapping")
        assert mapping is not None
        cm = mapping.class_mappings[0]
        assert isinstance(cm, RelationalClassMapping)
        assert cm.table_name == "trade_executions"
        assert cm.target_class.raw_type is trade

        # Verify service
        svc = model.get_service("trading::api::TradeService")
        assert svc is not None
        assert isinstance(svc.execution, PureSingleExecution)

    def test_query_via_mapped_tds_frame(self) -> None:
        """Load SDLC model, create a MappedTdsFrame, query SQLite."""
        model = from_sdlc_json(SDLC_PAYLOAD)

        trade = model.get_class("trading::model::Trade")
        mapping = model.get_mapping("trading::store::TradeMapping")

        # Create mapped frame
        frame = MappedTdsFrame.from_mapping(trade, mapping, model)

        # Create SQLite table with mapped column names
        conn = sqlite3.connect(":memory:")
        conn.execute(
            """
            CREATE TABLE trade_executions (
                t_id INTEGER,
                t_qty INTEGER,
                t_price REAL,
                t_trader TEXT
            )
            """
        )
        conn.execute("INSERT INTO trade_executions VALUES (1, 100, 150.50, 'Alice')")
        conn.execute("INSERT INTO trade_executions VALUES (2, 200, 250.75, 'Bob')")
        conn.execute("INSERT INTO trade_executions VALUES (3, 50, 99.99, 'Alice')")

        # Query all
        result = frame.execute(conn)
        assert len(result.rows) == 3

        # Filter
        filtered = frame.filter(lambda r: r.t_trader == "Alice")
        filtered_result = filtered.execute(conn)
        assert len(filtered_result.rows) == 2

        # Sort
        sorted_frame = frame.sort("t_qty", ascending=False)
        sorted_result = sorted_frame.execute(conn)
        assert sorted_result.rows[0][1] == 200  # highest qty first

        # Limit
        limited = frame.limit(1)
        limited_result = limited.execute(conn)
        assert len(limited_result.rows) == 1

        conn.close()

    def test_sql_generation_with_sdlc_mapping(self) -> None:
        """Verify SQL uses mapped column names from SDLC-loaded mapping."""
        model = from_sdlc_json(SDLC_PAYLOAD)
        trade = model.get_class("trading::model::Trade")
        mapping = model.get_mapping("trading::store::TradeMapping")
        frame = MappedTdsFrame.from_mapping(trade, mapping, model)

        sql = frame.to_sql()
        assert "trade_executions" in sql
        assert "t_id" in sql
        assert "t_qty" in sql
        assert "t_price" in sql
        assert "t_trader" in sql
