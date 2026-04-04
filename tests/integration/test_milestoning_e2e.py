"""Integration test: full milestoning pipeline from temporal class to filtered query results."""

from __future__ import annotations

from legend.compiler import PureCompiler
from legend.core.m3.packages import PackageableElement
from legend.language.parser import parse_pure
from legend.store.relational.connection import SqliteConnection
from legend.store.relational.table_manager import TableManager
from legend.tds import TdsFrame


class TestMilestoningEndToEnd:
    """Full pipeline: temporal class -> create table -> insert data with date ranges
    -> query as_of specific date -> verify only valid rows returned."""

    def _setup_business_temporal(self):
        source = """
        <<temporal.businessTemporal>>
        Class my::Trade
        {
            id: Integer[1];
            ticker: String[1];
            quantity: Float[1];
        }
        """
        elements = [e for e in parse_pure(source) if isinstance(e, PackageableElement)]
        model = PureCompiler().compile(elements)
        cls = model.get_class("my::Trade")

        conn = SqliteConnection(":memory:")
        mgr = TableManager(conn)
        mgr.create_table(cls)

        # Insert data with date ranges
        mgr.insert_instances(
            cls,
            [
                # Trade 1: valid from 2025-01-01 to 2025-06-01
                {
                    "id": 1,
                    "ticker": "AAPL",
                    "quantity": 100.0,
                    "businessDate_from": "2025-01-01",
                    "businessDate_thru": "2025-06-01",
                },
                # Trade 2: valid from 2025-03-01 to 2025-12-31
                {
                    "id": 2,
                    "ticker": "GOOG",
                    "quantity": 50.0,
                    "businessDate_from": "2025-03-01",
                    "businessDate_thru": "2025-12-31",
                },
                # Trade 3: valid from 2025-07-01 to 2025-12-31
                {
                    "id": 3,
                    "ticker": "MSFT",
                    "quantity": 75.0,
                    "businessDate_from": "2025-07-01",
                    "businessDate_thru": "2025-12-31",
                },
                # Trade 4: valid from 2025-01-01 to 2025-03-01
                {
                    "id": 4,
                    "ticker": "AAPL",
                    "quantity": 200.0,
                    "businessDate_from": "2025-01-01",
                    "businessDate_thru": "2025-03-01",
                },
            ],
        )

        frame = TdsFrame.from_class(cls, model)
        return model, conn, frame, cls

    def test_as_of_returns_only_valid_rows(self) -> None:
        _, conn, frame, _ = self._setup_business_temporal()

        # As of 2025-02-15: Trade 1 (01-01 to 06-01) and Trade 4 (01-01 to 03-01) are valid
        result = frame.as_of("2025-02-15").execute(conn._conn)
        ids = sorted([row[0] for row in result.rows])
        assert ids == [1, 4]

    def test_as_of_mid_year(self) -> None:
        _, conn, frame, _ = self._setup_business_temporal()

        # As of 2025-04-15: Trade 1 (01-01 to 06-01) and Trade 2 (03-01 to 12-31) valid
        result = frame.as_of("2025-04-15").execute(conn._conn)
        ids = sorted([row[0] for row in result.rows])
        assert ids == [1, 2]

    def test_as_of_late_year(self) -> None:
        _, conn, frame, _ = self._setup_business_temporal()

        # As of 2025-09-15: Trade 2 (03-01 to 12-31) and Trade 3 (07-01 to 12-31) valid
        result = frame.as_of("2025-09-15").execute(conn._conn)
        ids = sorted([row[0] for row in result.rows])
        assert ids == [2, 3]

    def test_as_of_with_filter(self) -> None:
        _, conn, frame, _ = self._setup_business_temporal()

        # As of 2025-02-15 with filter on ticker = AAPL
        result = frame.as_of("2025-02-15").filter(lambda r: r.ticker == "AAPL").execute(conn._conn)
        ids = sorted([row[0] for row in result.rows])
        assert ids == [1, 4]  # Both AAPL trades are valid on 2025-02-15

    def test_as_of_with_select_and_sort(self) -> None:
        _, conn, frame, _ = self._setup_business_temporal()

        result = (
            frame.as_of("2025-04-15")
            .select(["id", "ticker", "quantity"])
            .sort("quantity", ascending=False)
            .execute(conn._conn)
        )
        assert len(result.rows) == 2
        # Quantities in descending order: 100.0, 50.0
        quantities = [row[2] for row in result.rows]
        assert quantities == sorted(quantities, reverse=True)

    def test_as_of_no_matching_rows(self) -> None:
        _, conn, frame, _ = self._setup_business_temporal()

        # As of 2024-01-01: no trades valid (all start from 2025)
        result = frame.as_of("2024-01-01").execute(conn._conn)
        assert len(result.rows) == 0

    def test_processing_temporal_e2e(self) -> None:
        source = """
        <<temporal.processingTemporal>>
        Class my::Record
        {
            id: Integer[1];
            value: String[1];
        }
        """
        elements = [e for e in parse_pure(source) if isinstance(e, PackageableElement)]
        model = PureCompiler().compile(elements)
        cls = model.get_class("my::Record")

        conn = SqliteConnection(":memory:")
        mgr = TableManager(conn)
        mgr.create_table(cls)
        mgr.insert_instances(
            cls,
            [
                {"id": 1, "value": "v1", "processingDate_from": "2025-01-01", "processingDate_thru": "2025-06-01"},
                {"id": 2, "value": "v2", "processingDate_from": "2025-03-01", "processingDate_thru": "2025-12-31"},
            ],
        )

        frame = TdsFrame.from_class(cls, model)
        result = frame.as_of("2025-02-15").execute(conn._conn)
        ids = [row[0] for row in result.rows]
        assert ids == [1]

        result = frame.as_of("2025-04-15").execute(conn._conn)
        ids = sorted([row[0] for row in result.rows])
        assert ids == [1, 2]

    def test_bitemporal_e2e(self) -> None:
        source = """
        <<temporal.biTemporal>>
        Class my::Record
        {
            id: Integer[1];
            value: String[1];
        }
        """
        elements = [e for e in parse_pure(source) if isinstance(e, PackageableElement)]
        model = PureCompiler().compile(elements)
        cls = model.get_class("my::Record")

        conn = SqliteConnection(":memory:")
        mgr = TableManager(conn)
        mgr.create_table(cls)
        mgr.insert_instances(
            cls,
            [
                # Valid in both business and processing date ranges
                {
                    "id": 1,
                    "value": "v1",
                    "businessDate_from": "2025-01-01",
                    "businessDate_thru": "2025-12-31",
                    "processingDate_from": "2025-01-01",
                    "processingDate_thru": "2025-06-01",
                },
                # Only valid in business range
                {
                    "id": 2,
                    "value": "v2",
                    "businessDate_from": "2025-01-01",
                    "businessDate_thru": "2025-12-31",
                    "processingDate_from": "2025-07-01",
                    "processingDate_thru": "2025-12-31",
                },
            ],
        )

        frame = TdsFrame.from_class(cls, model)

        # As of 2025-03-15: Record 1 valid (both ranges match), Record 2 not (processing starts 07-01)
        result = frame.as_of("2025-03-15").execute(conn._conn)
        ids = [row[0] for row in result.rows]
        assert ids == [1]

        # As of 2025-08-15: Record 2 valid (both ranges match), Record 1 not (processing ends 06-01)
        result = frame.as_of("2025-08-15").execute(conn._conn)
        ids = [row[0] for row in result.rows]
        assert ids == [2]

    def test_non_milestoned_class_works_normally(self) -> None:
        source = """
        Class my::Simple
        {
            id: Integer[1];
            name: String[1];
        }
        """
        elements = [e for e in parse_pure(source) if isinstance(e, PackageableElement)]
        model = PureCompiler().compile(elements)
        cls = model.get_class("my::Simple")

        conn = SqliteConnection(":memory:")
        mgr = TableManager(conn)
        mgr.create_table(cls)
        mgr.insert_instances(
            cls,
            [
                {"id": 1, "name": "Alice"},
                {"id": 2, "name": "Bob"},
            ],
        )

        frame = TdsFrame.from_class(cls, model)
        result = frame.execute(conn._conn)
        assert len(result.rows) == 2
        assert cls.milestoning is None
