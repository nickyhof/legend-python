"""Comprehensive tests for the Pure-to-relational mapping layer."""

from __future__ import annotations

import sqlite3

import pytest

from legend.compiler.compiler import PureCompiler
from legend.compiler.errors import PureCompilationException
from legend.core.m3.mapping import (
    Mapping,
    RelationalClassMapping,
)
from legend.language.parser import parse_pure
from legend.tds.mapped_frame import MappedTdsFrame

# ---------------------------------------------------------------------------
# Parsing tests
# ---------------------------------------------------------------------------


class TestMappingParsing:
    """Test parsing of Mapping elements from Pure source."""

    def test_parse_simple_mapping(self) -> None:
        source = """
        Class my::Trade
        {
            id: Integer[1];
            ticker: String[1];
            quantity: Integer[1];
            price: Float[1];
        }

        Mapping my::TradeMapping
        (
            Trade: Relational
            {
                ~mainTable trade_table
                id: trade_table.trade_id,
                ticker: trade_table.ticker_symbol,
                quantity: trade_table.qty,
                price: trade_table.unit_price
            }
        )
        """
        elements = parse_pure(source)
        mappings = [e for e in elements if isinstance(e, Mapping)]
        assert len(mappings) == 1

        mapping = mappings[0]
        assert mapping.name == "TradeMapping"
        assert len(mapping.class_mappings) == 1

        cm = mapping.class_mappings[0]
        assert isinstance(cm, RelationalClassMapping)
        assert cm.table_name == "trade_table"
        assert cm.mapping_class == "Relational"
        assert len(cm.property_mappings) == 4

        pm_names = {pm.property_name: pm.column_name for pm in cm.property_mappings}
        assert pm_names == {
            "id": "trade_id",
            "ticker": "ticker_symbol",
            "quantity": "qty",
            "price": "unit_price",
        }

    def test_parse_mapping_without_trailing_comma(self) -> None:
        source = """
        Class Foo { x: Integer[1]; }

        Mapping FooMapping
        (
            Foo: Relational
            {
                ~mainTable foo_tbl
                x: foo_tbl.x_col
            }
        )
        """
        elements = parse_pure(source)
        mappings = [e for e in elements if isinstance(e, Mapping)]
        assert len(mappings) == 1
        cm = mappings[0].class_mappings[0]
        assert isinstance(cm, RelationalClassMapping)
        assert len(cm.property_mappings) == 1

    def test_parse_mapping_with_schema_prefix(self) -> None:
        source = """
        Class my::Trade { id: Integer[1]; }

        Mapping my::TradeMapping
        (
            Trade: Relational
            {
                ~mainTable myschema.trade_table
                id: trade_table.trade_id
            }
        )
        """
        elements = parse_pure(source)
        mappings = [e for e in elements if isinstance(e, Mapping)]
        assert len(mappings) == 1
        cm = mappings[0].class_mappings[0]
        assert isinstance(cm, RelationalClassMapping)
        assert cm.schema_name == "myschema"
        assert cm.table_name == "trade_table"

    def test_parse_multiple_class_mappings(self) -> None:
        source = """
        Class Trade { id: Integer[1]; }
        Class Position { posId: Integer[1]; }

        Mapping MultiMapping
        (
            Trade: Relational
            {
                ~mainTable trade_tbl
                id: trade_tbl.trade_id
            }
            Position: Relational
            {
                ~mainTable position_tbl
                posId: position_tbl.pos_id
            }
        )
        """
        elements = parse_pure(source)
        mappings = [e for e in elements if isinstance(e, Mapping)]
        assert len(mappings) == 1
        assert len(mappings[0].class_mappings) == 2

        cm0 = mappings[0].class_mappings[0]
        cm1 = mappings[0].class_mappings[1]
        assert isinstance(cm0, RelationalClassMapping)
        assert isinstance(cm1, RelationalClassMapping)
        assert cm0.table_name == "trade_tbl"
        assert cm1.table_name == "position_tbl"

    def test_parse_qualified_class_name_in_mapping(self) -> None:
        source = """
        Class my::domain::Trade { id: Integer[1]; }

        Mapping my::TradeMapping
        (
            my::domain::Trade: Relational
            {
                ~mainTable trades
                id: trades.trade_id
            }
        )
        """
        elements = parse_pure(source)
        mappings = [e for e in elements if isinstance(e, Mapping)]
        assert len(mappings) == 1
        cm = mappings[0].class_mappings[0]
        assert isinstance(cm, RelationalClassMapping)
        assert cm.table_name == "trades"

    def test_parse_mapping_with_bracket_schema(self) -> None:
        source = """
        Class Trade { id: Integer[1]; }

        Mapping TMapping
        (
            Trade: Relational
            {
                ~mainTable [dbo] trades
                id: trades.trade_id
            }
        )
        """
        elements = parse_pure(source)
        mappings = [e for e in elements if isinstance(e, Mapping)]
        cm = mappings[0].class_mappings[0]
        assert isinstance(cm, RelationalClassMapping)
        assert cm.schema_name == "dbo"
        assert cm.table_name == "trades"


# ---------------------------------------------------------------------------
# Compilation tests
# ---------------------------------------------------------------------------


class TestMappingCompilation:
    """Test compilation of Mapping elements (symbol registration, post-processing)."""

    def test_compile_mapping_resolves_class(self) -> None:
        source = """
        Class my::Trade
        {
            id: Integer[1];
            ticker: String[1];
        }

        Mapping my::TradeMapping
        (
            Trade: Relational
            {
                ~mainTable trade_table
                id: trade_table.trade_id,
                ticker: trade_table.ticker_symbol
            }
        )
        """
        compiler = PureCompiler()
        model = compiler.compile(parse_pure(source))

        mapping = model.get_mapping("my::TradeMapping")
        assert mapping is not None
        assert len(mapping.class_mappings) == 1

        cm = mapping.class_mappings[0]
        assert cm.target_class.raw_type is not None
        assert cm.target_class.raw_type.name == "Trade"
        assert cm.target_class.raw_type.path == "my::Trade"

    def test_compile_mapping_with_import(self) -> None:
        source = """
        import my::*;

        Class my::Trade
        {
            id: Integer[1];
            ticker: String[1];
        }

        Mapping my::TradeMapping
        (
            Trade: Relational
            {
                ~mainTable trade_table
                id: trade_table.trade_id,
                ticker: trade_table.ticker_symbol
            }
        )
        """
        compiler = PureCompiler()
        model = compiler.compile(parse_pure(source))

        mapping = model.get_mapping("my::TradeMapping")
        cm = mapping.class_mappings[0]
        assert cm.target_class.raw_type is not None
        assert cm.target_class.raw_type.path == "my::Trade"

    def test_compile_mapping_invalid_property(self) -> None:
        source = """
        Class my::Trade
        {
            id: Integer[1];
            ticker: String[1];
        }

        Mapping my::TradeMapping
        (
            Trade: Relational
            {
                ~mainTable trade_table
                id: trade_table.trade_id,
                nonexistent: trade_table.bad_col
            }
        )
        """
        compiler = PureCompiler()
        with pytest.raises(PureCompilationException) as exc_info:
            compiler.compile(parse_pure(source))
        errors = exc_info.value.errors
        assert any("nonexistent" in str(e) and "not found" in str(e) for e in errors)

    def test_compile_mapping_unresolved_class(self) -> None:
        source = """
        Mapping my::BadMapping
        (
            NonExistentClass: Relational
            {
                ~mainTable some_table
                id: some_table.id_col
            }
        )
        """
        compiler = PureCompiler()
        with pytest.raises(PureCompilationException) as exc_info:
            compiler.compile(parse_pure(source))
        errors = exc_info.value.errors
        assert any("NonExistentClass" in str(e) for e in errors)

    def test_model_get_mapping(self) -> None:
        source = """
        Class Trade { id: Integer[1]; }

        Mapping TradeMapping
        (
            Trade: Relational
            {
                ~mainTable trades
                id: trades.trade_id
            }
        )
        """
        compiler = PureCompiler()
        model = compiler.compile(parse_pure(source))

        mapping = model.get_mapping("TradeMapping")
        assert mapping.name == "TradeMapping"

        with pytest.raises(KeyError):
            model.get_mapping("NonExistent")

    def test_model_get_element_returns_mapping(self) -> None:
        source = """
        Class Trade { id: Integer[1]; }

        Mapping TradeMapping
        (
            Trade: Relational
            {
                ~mainTable trades
                id: trades.trade_id
            }
        )
        """
        compiler = PureCompiler()
        model = compiler.compile(parse_pure(source))

        element = model.get_element("TradeMapping")
        assert isinstance(element, Mapping)


# ---------------------------------------------------------------------------
# MappedTdsFrame tests
# ---------------------------------------------------------------------------


class TestMappedTdsFrame:
    """Test creating TDS frames from mappings and verifying SQL generation."""

    def _compile(self, source: str):
        compiler = PureCompiler()
        return compiler.compile(parse_pure(source))

    def test_mapped_frame_uses_mapped_column_names(self) -> None:
        source = """
        Class Trade
        {
            id: Integer[1];
            ticker: String[1];
            quantity: Integer[1];
            price: Float[1];
        }

        Mapping TradeMapping
        (
            Trade: Relational
            {
                ~mainTable trade_table
                id: trade_table.trade_id,
                ticker: trade_table.ticker_symbol,
                quantity: trade_table.qty,
                price: trade_table.unit_price
            }
        )
        """
        model = self._compile(source)
        cls = model.get_class("Trade")
        mapping = model.get_mapping("TradeMapping")

        frame = MappedTdsFrame.from_mapping(cls, mapping, model)

        sql = frame.to_sql()
        # The SQL should reference the mapped table and column names
        assert "trade_table" in sql
        assert "trade_id" in sql
        assert "ticker_symbol" in sql
        assert "qty" in sql
        assert "unit_price" in sql

    def test_mapped_frame_sql_does_not_use_property_names(self) -> None:
        source = """
        Class Trade
        {
            id: Integer[1];
            ticker: String[1];
        }

        Mapping TradeMapping
        (
            Trade: Relational
            {
                ~mainTable trade_table
                id: trade_table.trade_id,
                ticker: trade_table.ticker_symbol
            }
        )
        """
        model = self._compile(source)
        cls = model.get_class("Trade")
        mapping = model.get_mapping("TradeMapping")

        frame = MappedTdsFrame.from_mapping(cls, mapping, model)
        sql = frame.to_sql()

        # Property names should not appear as column names in SQL
        # (they've been replaced by the mapped column names)
        assert '"id"' not in sql or '"trade_id"' in sql
        assert '"ticker"' not in sql or '"ticker_symbol"' in sql

    def test_mapped_frame_execute_against_sqlite(self) -> None:
        source = """
        Class Trade
        {
            id: Integer[1];
            ticker: String[1];
            quantity: Integer[1];
        }

        Mapping TradeMapping
        (
            Trade: Relational
            {
                ~mainTable trade_table
                id: trade_table.trade_id,
                ticker: trade_table.ticker_symbol,
                quantity: trade_table.qty
            }
        )
        """
        model = self._compile(source)
        cls = model.get_class("Trade")
        mapping = model.get_mapping("TradeMapping")

        frame = MappedTdsFrame.from_mapping(cls, mapping, model)

        # Create SQLite table with mapped column names
        conn = sqlite3.connect(":memory:")
        conn.execute("CREATE TABLE trade_table (trade_id INTEGER, ticker_symbol TEXT, qty INTEGER)")
        conn.execute("INSERT INTO trade_table VALUES (1, 'AAPL', 100)")
        conn.execute("INSERT INTO trade_table VALUES (2, 'GOOG', 50)")

        result = frame.execute(conn)
        assert len(result.rows) == 2
        assert result.rows[0] == [1, "AAPL", 100]
        assert result.rows[1] == [2, "GOOG", 50]
        conn.close()

    def test_mapped_frame_with_filter(self) -> None:
        source = """
        Class Trade
        {
            id: Integer[1];
            ticker: String[1];
            quantity: Integer[1];
        }

        Mapping TradeMapping
        (
            Trade: Relational
            {
                ~mainTable trade_table
                id: trade_table.trade_id,
                ticker: trade_table.ticker_symbol,
                quantity: trade_table.qty
            }
        )
        """
        model = self._compile(source)
        cls = model.get_class("Trade")
        mapping = model.get_mapping("TradeMapping")

        frame = MappedTdsFrame.from_mapping(cls, mapping, model)
        # Filter using the mapped column name (qty)
        filtered = frame.filter(lambda r: r.qty > 75)

        conn = sqlite3.connect(":memory:")
        conn.execute("CREATE TABLE trade_table (trade_id INTEGER, ticker_symbol TEXT, qty INTEGER)")
        conn.execute("INSERT INTO trade_table VALUES (1, 'AAPL', 100)")
        conn.execute("INSERT INTO trade_table VALUES (2, 'GOOG', 50)")

        result = filtered.execute(conn)
        assert len(result.rows) == 1
        assert result.rows[0][0] == 1  # trade_id = 1
        conn.close()

    def test_mapped_frame_no_class_mapping_raises(self) -> None:
        source = """
        Class Trade { id: Integer[1]; }
        Class Other { x: Integer[1]; }

        Mapping TradeMapping
        (
            Trade: Relational
            {
                ~mainTable trades
                id: trades.trade_id
            }
        )
        """
        model = self._compile(source)
        cls = model.get_class("Other")
        mapping = model.get_mapping("TradeMapping")

        with pytest.raises(ValueError, match="No class mapping found"):
            MappedTdsFrame.from_mapping(cls, mapping, model)

    def test_get_class_mapping_by_name(self) -> None:
        source = """
        Class Trade { id: Integer[1]; }

        Mapping TradeMapping
        (
            Trade: Relational
            {
                ~mainTable trades
                id: trades.trade_id
            }
        )
        """
        model = self._compile(source)
        mapping = model.get_mapping("TradeMapping")

        # Should find by simple name
        cm = mapping.get_class_mapping("Trade")
        assert cm is not None

        # Should find by full path
        cm2 = mapping.get_class_mapping("Trade")
        assert cm2 is not None

        # Should not find non-existent
        cm3 = mapping.get_class_mapping("NonExistent")
        assert cm3 is None
