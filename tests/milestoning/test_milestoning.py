"""Tests for milestoning (temporal/bitemporal) support."""

from __future__ import annotations

import pytest

from legend.compiler import PureCompiler
from legend.core.m3.milestoning import MilestoningType
from legend.core.m3.packages import PackageableElement
from legend.core.m3.types import StereotypePtr
from legend.language.parser import parse_pure
from legend.store.relational.connection import SqliteConnection
from legend.store.relational.table_manager import TableManager
from legend.tds import TdsFrame

# ---------------------------------------------------------------------------
# Parsing
# ---------------------------------------------------------------------------


class TestMilestoningParsing:
    """Parser recognises stereotype annotations on classes."""

    def test_parse_business_temporal_stereotype(self) -> None:
        source = """
        <<temporal.businessTemporal>>
        Class my::Trade
        {
            id: Integer[1];
            ticker: String[1];
        }
        """
        elements = parse_pure(source)
        classes = [e for e in elements if isinstance(e, PackageableElement) and hasattr(e, "stereotypes")]
        assert len(classes) == 1
        cls = classes[0]
        assert len(cls.stereotypes) == 1
        st = cls.stereotypes[0]
        assert isinstance(st, StereotypePtr)
        assert st.profile == "temporal"
        assert st.value == "businessTemporal"

    def test_parse_processing_temporal_stereotype(self) -> None:
        source = """
        <<temporal.processingTemporal>>
        Class my::Trade
        {
            id: Integer[1];
        }
        """
        elements = parse_pure(source)
        classes = [e for e in elements if isinstance(e, PackageableElement) and hasattr(e, "stereotypes")]
        cls = classes[0]
        assert cls.stereotypes[0].profile == "temporal"
        assert cls.stereotypes[0].value == "processingTemporal"

    def test_parse_bitemporal_stereotype(self) -> None:
        source = """
        <<temporal.biTemporal>>
        Class my::Trade
        {
            id: Integer[1];
        }
        """
        elements = parse_pure(source)
        classes = [e for e in elements if isinstance(e, PackageableElement) and hasattr(e, "stereotypes")]
        cls = classes[0]
        assert cls.stereotypes[0].profile == "temporal"
        assert cls.stereotypes[0].value == "biTemporal"

    def test_parse_class_without_stereotype(self) -> None:
        source = """
        Class my::Trade
        {
            id: Integer[1];
        }
        """
        elements = parse_pure(source)
        classes = [e for e in elements if isinstance(e, PackageableElement) and hasattr(e, "stereotypes")]
        cls = classes[0]
        assert cls.stereotypes == []


# ---------------------------------------------------------------------------
# Compiler — auto-injection of temporal properties
# ---------------------------------------------------------------------------


class TestMilestoningCompiler:
    """Compiler detects milestoning stereotypes and injects date properties."""

    def test_business_temporal_injects_from_thru(self) -> None:
        source = """
        <<temporal.businessTemporal>>
        Class my::Trade
        {
            id: Integer[1];
            ticker: String[1];
        }
        """
        elements = [e for e in parse_pure(source) if isinstance(e, PackageableElement)]
        model = PureCompiler().compile(elements)
        cls = model.get_class("my::Trade")

        # Should have original 2 properties + 2 generated (from/thru)
        assert len(cls.properties) == 4
        prop_names = [p.name for p in cls.properties]
        assert "businessDate_from" in prop_names
        assert "businessDate_thru" in prop_names

        # Milestoning spec should be set
        assert cls.milestoning is not None
        assert cls.milestoning.type == MilestoningType.BUSINESS_TEMPORAL
        assert cls.milestoning.is_business_temporal
        assert not cls.milestoning.is_processing_temporal
        assert not cls.milestoning.is_bitemporal

        # Generated properties should be Date type
        for p in cls.properties:
            if p.name in ("businessDate_from", "businessDate_thru"):
                assert p.generic_type.raw_type is not None
                assert p.generic_type.raw_type.name == "Date"

    def test_processing_temporal_injects_from_thru(self) -> None:
        source = """
        <<temporal.processingTemporal>>
        Class my::Trade
        {
            id: Integer[1];
        }
        """
        elements = [e for e in parse_pure(source) if isinstance(e, PackageableElement)]
        model = PureCompiler().compile(elements)
        cls = model.get_class("my::Trade")

        prop_names = [p.name for p in cls.properties]
        assert "processingDate_from" in prop_names
        assert "processingDate_thru" in prop_names
        assert cls.milestoning is not None
        assert cls.milestoning.type == MilestoningType.PROCESSING_TEMPORAL
        assert cls.milestoning.is_processing_temporal
        assert not cls.milestoning.is_business_temporal

    def test_bitemporal_injects_all_four_properties(self) -> None:
        source = """
        <<temporal.biTemporal>>
        Class my::Trade
        {
            id: Integer[1];
        }
        """
        elements = [e for e in parse_pure(source) if isinstance(e, PackageableElement)]
        model = PureCompiler().compile(elements)
        cls = model.get_class("my::Trade")

        # Original 1 + 4 generated (business from/thru + processing from/thru)
        assert len(cls.properties) == 5
        prop_names = [p.name for p in cls.properties]
        assert "businessDate_from" in prop_names
        assert "businessDate_thru" in prop_names
        assert "processingDate_from" in prop_names
        assert "processingDate_thru" in prop_names
        assert cls.milestoning is not None
        assert cls.milestoning.type == MilestoningType.BITEMPORAL
        assert cls.milestoning.is_bitemporal
        assert cls.milestoning.is_business_temporal
        assert cls.milestoning.is_processing_temporal

    def test_non_milestoned_class_unaffected(self) -> None:
        source = """
        Class my::Trade
        {
            id: Integer[1];
            ticker: String[1];
        }
        """
        elements = [e for e in parse_pure(source) if isinstance(e, PackageableElement)]
        model = PureCompiler().compile(elements)
        cls = model.get_class("my::Trade")

        assert len(cls.properties) == 2
        assert cls.milestoning is None


# ---------------------------------------------------------------------------
# TableManager — temporal columns
# ---------------------------------------------------------------------------


class TestMilestoningTableManager:
    """TableManager creates temporal columns for milestoned classes."""

    def test_business_temporal_table_has_date_columns(self) -> None:
        source = """
        <<temporal.businessTemporal>>
        Class my::Trade
        {
            id: Integer[1];
            ticker: String[1];
        }
        """
        elements = [e for e in parse_pure(source) if isinstance(e, PackageableElement)]
        model = PureCompiler().compile(elements)
        cls = model.get_class("my::Trade")

        conn = SqliteConnection(":memory:")
        mgr = TableManager(conn)
        mgr.create_table(cls)

        # Query the table schema
        result = conn.execute_sql("PRAGMA table_info('Trade')")
        col_names = [row[1] for row in result.rows]
        assert "businessDate_from" in col_names
        assert "businessDate_thru" in col_names
        assert "id" in col_names
        assert "ticker" in col_names
        conn.close()

    def test_bitemporal_table_has_all_date_columns(self) -> None:
        source = """
        <<temporal.biTemporal>>
        Class my::Trade
        {
            id: Integer[1];
        }
        """
        elements = [e for e in parse_pure(source) if isinstance(e, PackageableElement)]
        model = PureCompiler().compile(elements)
        cls = model.get_class("my::Trade")

        conn = SqliteConnection(":memory:")
        mgr = TableManager(conn)
        mgr.create_table(cls)

        result = conn.execute_sql("PRAGMA table_info('Trade')")
        col_names = [row[1] for row in result.rows]
        assert "businessDate_from" in col_names
        assert "businessDate_thru" in col_names
        assert "processingDate_from" in col_names
        assert "processingDate_thru" in col_names
        conn.close()


# ---------------------------------------------------------------------------
# TDS queries with as_of()
# ---------------------------------------------------------------------------


class TestMilestoningTdsQuery:
    """TDS query with as_of() generates correct temporal WHERE clause."""

    def _compile_trade(self) -> tuple:
        source = """
        <<temporal.businessTemporal>>
        Class my::Trade
        {
            id: Integer[1];
            ticker: String[1];
        }
        """
        elements = [e for e in parse_pure(source) if isinstance(e, PackageableElement)]
        model = PureCompiler().compile(elements)
        cls = model.get_class("my::Trade")
        return cls, model

    def test_as_of_generates_where_clause(self) -> None:
        cls, model = self._compile_trade()
        frame = TdsFrame.from_class(cls, model)
        sql = frame.as_of("2025-06-15").to_sql()

        assert "\"businessDate_from\" <= '2025-06-15'" in sql
        assert "\"businessDate_thru\" > '2025-06-15'" in sql
        assert "WHERE" in sql

    def test_as_of_with_additional_filter(self) -> None:
        cls, model = self._compile_trade()
        frame = TdsFrame.from_class(cls, model)
        sql = frame.as_of("2025-06-15").filter(lambda r: r.ticker == "AAPL").to_sql()

        # Should have both milestoning WHERE and user filter WHERE
        assert "businessDate_from" in sql
        assert "businessDate_thru" in sql
        assert "ticker" in sql

    def test_as_of_processing_temporal(self) -> None:
        source = """
        <<temporal.processingTemporal>>
        Class my::Trade
        {
            id: Integer[1];
        }
        """
        elements = [e for e in parse_pure(source) if isinstance(e, PackageableElement)]
        model = PureCompiler().compile(elements)
        cls = model.get_class("my::Trade")
        frame = TdsFrame.from_class(cls, model)
        sql = frame.as_of("2025-06-15").to_sql()

        assert "\"processingDate_from\" <= '2025-06-15'" in sql
        assert "\"processingDate_thru\" > '2025-06-15'" in sql

    def test_as_of_bitemporal(self) -> None:
        source = """
        <<temporal.biTemporal>>
        Class my::Trade
        {
            id: Integer[1];
        }
        """
        elements = [e for e in parse_pure(source) if isinstance(e, PackageableElement)]
        model = PureCompiler().compile(elements)
        cls = model.get_class("my::Trade")
        frame = TdsFrame.from_class(cls, model)
        sql = frame.as_of("2025-06-15").to_sql()

        assert "\"businessDate_from\" <= '2025-06-15'" in sql
        assert "\"businessDate_thru\" > '2025-06-15'" in sql
        assert "\"processingDate_from\" <= '2025-06-15'" in sql
        assert "\"processingDate_thru\" > '2025-06-15'" in sql

    def test_as_of_non_milestoned_raises(self) -> None:
        source = """
        Class my::Trade
        {
            id: Integer[1];
        }
        """
        elements = [e for e in parse_pure(source) if isinstance(e, PackageableElement)]
        model = PureCompiler().compile(elements)
        cls = model.get_class("my::Trade")
        frame = TdsFrame.from_class(cls, model)

        with pytest.raises(ValueError, match="milestoned"):
            frame.as_of("2025-06-15")

    def test_as_of_default_date_uses_today(self) -> None:
        from datetime import date

        cls, model = self._compile_trade()
        frame = TdsFrame.from_class(cls, model)
        sql = frame.as_of().to_sql()

        today = date.today().isoformat()
        assert today in sql
