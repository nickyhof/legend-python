"""Tests for SDLC/Depot format loading and serialization."""

from __future__ import annotations

import json

import pytest

from legend.compiler.compiler import PureCompiler
from legend.core.m3.graph import PureModel
from legend.core.m3.mapping import RelationalClassMapping
from legend.core.m3.service import PureSingleExecution
from legend.protocol.model import (
    ProtocolClass,
    ProtocolMapping,
    ProtocolService,
    PureModelContextData,
)
from legend.protocol.sdlc_client import (
    LegendDepotClient,
    LegendSdlcClient,
    LegendSdlcClientError,
)
from legend.protocol.serialization import (
    compile_protocol,
    from_depot_entities,
    from_json,
    from_protocol,
    from_sdlc_json,
    to_json,
    to_protocol,
)

# ---------------------------------------------------------------------------
# Realistic SDLC JSON fixture
# ---------------------------------------------------------------------------

SDLC_JSON = json.dumps(
    {
        "_type": "data",
        "serializer": {"name": "pure", "version": "vX_X_X"},
        "origin": {
            "_type": "pointer",
            "sdlcInfo": {
                "_type": "alloy",
                "project": "org:artifact",
                "version": "1.0.0",
            },
        },
        "elements": [
            {
                "_type": "class",
                "package": "my::domain",
                "name": "BaseEntity",
                "properties": [
                    {
                        "name": "createdBy",
                        "type": "String",
                        "multiplicity": {"lowerBound": 0, "upperBound": 1},
                    }
                ],
            },
            {
                "_type": "class",
                "package": "my::domain",
                "name": "Trade",
                "properties": [
                    {
                        "name": "id",
                        "type": "Integer",
                        "multiplicity": {"lowerBound": 1, "upperBound": 1},
                    },
                    {
                        "name": "ticker",
                        "type": "String",
                        "multiplicity": {"lowerBound": 1, "upperBound": 1},
                    },
                    {
                        "name": "quantity",
                        "type": "Float",
                        "multiplicity": {"lowerBound": 1, "upperBound": 1},
                    },
                    {
                        "name": "tags",
                        "type": "String",
                        "multiplicity": {"lowerBound": 0},
                    },
                ],
                "superTypes": ["my::domain::BaseEntity"],
                "stereotypes": [{"profile": "temporal", "value": "businessTemporal"}],
                "taggedValues": [
                    {
                        "tag": {"profile": "doc", "value": "doc"},
                        "value": "Trade entity",
                    }
                ],
                "constraints": [
                    {
                        "name": "validQty",
                        "functionDefinition": {"body": ["$this.quantity > 0"]},
                    }
                ],
            },
            {
                "_type": "class",
                "package": "my::domain",
                "name": "Account",
                "properties": [
                    {
                        "name": "accountId",
                        "type": "String",
                        "multiplicity": {"lowerBound": 1, "upperBound": 1},
                    }
                ],
            },
            {
                "_type": "Enumeration",
                "package": "my::domain",
                "name": "Status",
                "values": [{"value": "ACTIVE"}, {"value": "INACTIVE"}],
            },
            {
                "_type": "association",
                "package": "my::domain",
                "name": "TradeAccount",
                "properties": [
                    {
                        "name": "trades",
                        "type": "my::domain::Trade",
                        "multiplicity": {"lowerBound": 0},
                    },
                    {
                        "name": "account",
                        "type": "my::domain::Account",
                        "multiplicity": {"lowerBound": 1, "upperBound": 1},
                    },
                ],
            },
            {
                "_type": "function",
                "package": "my::domain",
                "name": "getActiveTrades",
                "parameters": [
                    {
                        "name": "status",
                        "type": "String",
                        "multiplicity": {"lowerBound": 1, "upperBound": 1},
                    }
                ],
                "returnType": "my::domain::Trade",
                "returnMultiplicity": {"lowerBound": 0},
            },
            {
                "_type": "mapping",
                "package": "my::store",
                "name": "TradeMapping",
                "classMappings": [
                    {
                        "_type": "relational",
                        "class": "my::domain::Trade",
                        "root": True,
                        "mainTable": {"schema": "public", "table": "trades"},
                        "propertyMappings": [
                            {
                                "property": {"property": "id"},
                                "relationalOperation": {"column": "trade_id"},
                            },
                            {
                                "property": {"property": "ticker"},
                                "relationalOperation": {"column": "ticker_symbol"},
                            },
                            {
                                "property": {"property": "quantity"},
                                "relationalOperation": {"column": "qty"},
                            },
                        ],
                    }
                ],
            },
            {
                "_type": "service",
                "package": "my::api",
                "name": "TradeService",
                "pattern": "/api/trades/{ticker}",
                "documentation": "Get trades by ticker",
                "execution": {
                    "_type": "pureSingleExecution",
                    "func": "my::domain::getActiveTrades",
                    "mapping": "my::store::TradeMapping",
                },
                "parameters": [
                    {
                        "name": "ticker",
                        "type": "String",
                        "multiplicity": {"lowerBound": 1, "upperBound": 1},
                    }
                ],
            },
        ],
    }
)


# ---------------------------------------------------------------------------
# Test: Deserialize all element types from SDLC JSON
# ---------------------------------------------------------------------------


class TestSdlcDeserialization:
    def test_all_elements_parsed(self):
        """All element types are deserialized from the SDLC JSON."""
        pmcd = from_json(SDLC_JSON)
        type_counts: dict[str, int] = {}
        for el in pmcd.elements:
            t = el._type
            type_counts[t] = type_counts.get(t, 0) + 1

        assert type_counts["class"] == 3
        assert type_counts["Enumeration"] == 1
        assert type_counts["association"] == 1
        assert type_counts["function"] == 1
        assert type_counts["mapping"] == 1
        assert type_counts["service"] == 1

    def test_class_properties(self):
        pmcd = from_json(SDLC_JSON)
        trade = next(e for e in pmcd.elements if isinstance(e, ProtocolClass) and e.name == "Trade")
        prop_names = {p.name for p in trade.properties}
        assert prop_names == {"id", "ticker", "quantity", "tags"}

    def test_missing_upper_bound_means_unbounded(self):
        """When upperBound is absent in multiplicity JSON, it should be None (unbounded)."""
        pmcd = from_json(SDLC_JSON)
        trade = next(e for e in pmcd.elements if isinstance(e, ProtocolClass) and e.name == "Trade")
        tags_prop = next(p for p in trade.properties if p.name == "tags")
        assert tags_prop.multiplicity.lowerBound == 0
        assert tags_prop.multiplicity.upperBound is None

    def test_super_types_parsed(self):
        pmcd = from_json(SDLC_JSON)
        trade = next(e for e in pmcd.elements if isinstance(e, ProtocolClass) and e.name == "Trade")
        assert trade.superTypes == ["my::domain::BaseEntity"]

    def test_stereotypes_parsed(self):
        pmcd = from_json(SDLC_JSON)
        trade = next(e for e in pmcd.elements if isinstance(e, ProtocolClass) and e.name == "Trade")
        assert len(trade.stereotypes) == 1
        assert trade.stereotypes[0].profile == "temporal"
        assert trade.stereotypes[0].value == "businessTemporal"

    def test_tagged_values_parsed(self):
        pmcd = from_json(SDLC_JSON)
        trade = next(e for e in pmcd.elements if isinstance(e, ProtocolClass) and e.name == "Trade")
        assert len(trade.taggedValues) == 1
        assert trade.taggedValues[0].value == "Trade entity"
        assert trade.taggedValues[0].tag.profile == "doc"

    def test_constraints_parsed(self):
        pmcd = from_json(SDLC_JSON)
        trade = next(e for e in pmcd.elements if isinstance(e, ProtocolClass) and e.name == "Trade")
        assert len(trade.constraints) == 1
        assert trade.constraints[0].name == "validQty"

    def test_mapping_parsed(self):
        pmcd = from_json(SDLC_JSON)
        mapping = next(e for e in pmcd.elements if isinstance(e, ProtocolMapping))
        assert mapping.name == "TradeMapping"
        assert mapping.package == "my::store"
        assert len(mapping.classMappings) == 1
        cm = mapping.classMappings[0]
        assert cm.class_ == "my::domain::Trade"
        assert cm.mainTable.table == "trades"
        assert cm.mainTable.schema_ == "public"
        assert len(cm.propertyMappings) == 3

    def test_service_parsed(self):
        pmcd = from_json(SDLC_JSON)
        svc = next(e for e in pmcd.elements if isinstance(e, ProtocolService))
        assert svc.name == "TradeService"
        assert svc.pattern == "/api/trades/{ticker}"
        assert svc.documentation == "Get trades by ticker"
        assert svc.execution._type == "pureSingleExecution"
        assert svc.execution.func == "my::domain::getActiveTrades"
        assert svc.execution.mapping == "my::store::TradeMapping"
        assert len(svc.parameters) == 1

    def test_serializer_and_origin(self):
        pmcd = from_json(SDLC_JSON)
        assert pmcd.serializer_obj is not None
        assert pmcd.serializer_obj.name == "pure"
        assert pmcd.origin_obj is not None
        assert pmcd.origin_obj._type == "pointer"
        assert pmcd.origin_obj.sdlcInfo is not None
        assert pmcd.origin_obj.sdlcInfo.project == "org:artifact"


# ---------------------------------------------------------------------------
# Test: Compile SDLC JSON to PureModel
# ---------------------------------------------------------------------------


class TestSdlcCompilation:
    def _load(self) -> PureModel:
        return from_sdlc_json(SDLC_JSON)

    def test_classes_compiled(self):
        model = self._load()
        trade = model.get_class("my::domain::Trade")
        assert trade is not None
        assert trade.name == "Trade"
        base = model.get_class("my::domain::BaseEntity")
        assert base is not None

    def test_enumeration_compiled(self):
        model = self._load()
        status = model.get_enumeration("my::domain::Status")
        assert {v.name for v in status.values} == {"ACTIVE", "INACTIVE"}

    def test_generalization_linked(self):
        model = self._load()
        trade = model.get_class("my::domain::Trade")
        base = model.get_class("my::domain::BaseEntity")
        assert trade.generalizations[0].general.raw_type is base
        # Inherited property
        assert trade.get_property("createdBy") is not None

    def test_stereotypes_on_compiled_class(self):
        model = self._load()
        trade = model.get_class("my::domain::Trade")
        assert len(trade.stereotypes) >= 1
        stereo_values = {s.value for s in trade.stereotypes}
        assert "businessTemporal" in stereo_values

    def test_tagged_values_on_compiled_class(self):
        model = self._load()
        trade = model.get_class("my::domain::Trade")
        assert len(trade.tagged_values) >= 1
        assert any(tv.value == "Trade entity" for tv in trade.tagged_values)

    def test_constraints_on_compiled_class(self):
        model = self._load()
        trade = model.get_class("my::domain::Trade")
        assert len(trade.constraints) >= 1
        assert any(c.name == "validQty" for c in trade.constraints)

    def test_unbounded_multiplicity(self):
        model = self._load()
        trade = model.get_class("my::domain::Trade")
        tags_prop = trade.get_property("tags")
        assert tags_prop is not None
        assert tags_prop.multiplicity.lower_bound == 0
        assert tags_prop.multiplicity.upper_bound is None

    def test_association_compiled(self):
        model = self._load()
        assoc = model.get_association("my::domain::TradeAccount")
        assert assoc is not None
        # Properties injected into classes
        trade = model.get_class("my::domain::Trade")
        account = model.get_class("my::domain::Account")
        assert trade.get_property("account") is not None
        assert account.get_property("trades") is not None

    def test_function_compiled(self):
        model = self._load()
        funcs = model.get_functions("my::domain::getActiveTrades")
        assert len(funcs) == 1
        f = funcs[0]
        assert f.function_type.return_type.raw_type.path == "my::domain::Trade"
        assert f.function_type.return_multiplicity.upper_bound is None

    def test_mapping_compiled(self):
        model = self._load()
        mapping = model.get_mapping("my::store::TradeMapping")
        assert mapping is not None
        assert len(mapping.class_mappings) == 1
        cm = mapping.class_mappings[0]
        assert isinstance(cm, RelationalClassMapping)
        assert cm.table_name == "trades"
        assert cm.schema_name == "public"
        assert cm.target_class.raw_type is not None
        assert cm.target_class.raw_type.path == "my::domain::Trade"
        pm_map = {pm.property_name: pm.column_name for pm in cm.property_mappings}
        assert pm_map["id"] == "trade_id"
        assert pm_map["ticker"] == "ticker_symbol"
        assert pm_map["quantity"] == "qty"

    def test_service_compiled(self):
        model = self._load()
        svc = model.get_service("my::api::TradeService")
        assert svc is not None
        assert svc.pattern == "/api/trades/{ticker}"
        assert svc.documentation == "Get trades by ticker"
        assert isinstance(svc.execution, PureSingleExecution)
        assert svc.execution.function_path == "my::domain::getActiveTrades"
        assert svc.execution.mapping_path == "my::store::TradeMapping"


# ---------------------------------------------------------------------------
# Test: Lenient parsing
# ---------------------------------------------------------------------------


class TestLenientParsing:
    def test_unknown_element_type_skipped(self):
        """Unknown _type values are skipped without crashing."""
        data = {
            "_type": "data",
            "serializer": {},
            "elements": [
                {"_type": "unknownWidget", "package": "", "name": "X"},
                {
                    "_type": "class",
                    "package": "",
                    "name": "RealClass",
                    "properties": [],
                },
            ],
        }
        pmcd = PureModelContextData.from_dict(data)
        elements = from_protocol(pmcd)
        # Only the class should make it through
        assert len(elements) == 1
        assert elements[0].name == "RealClass"

    def test_unknown_fields_ignored(self):
        """Extra fields on elements are silently ignored."""
        data = {
            "_type": "data",
            "serializer": {},
            "elements": [
                {
                    "_type": "class",
                    "package": "my::pkg",
                    "name": "Foo",
                    "properties": [],
                    "someFutureField": 42,
                    "anotherUnknown": {"nested": True},
                },
            ],
        }
        pmcd = PureModelContextData.from_dict(data)
        assert len(pmcd.elements) == 1
        assert isinstance(pmcd.elements[0], ProtocolClass)
        assert pmcd.elements[0].name == "Foo"

    def test_empty_elements(self):
        data = {"_type": "data", "serializer": {}, "elements": []}
        pmcd = PureModelContextData.from_dict(data)
        elements = from_protocol(pmcd)
        assert elements == []


# ---------------------------------------------------------------------------
# Test: Round-trip (SDLC -> compile -> to_protocol -> from_protocol)
# ---------------------------------------------------------------------------


class TestRoundTrip:
    def test_sdlc_round_trip(self):
        """Load from SDLC format, compile, serialize back, verify structure."""
        model = from_sdlc_json(SDLC_JSON)
        pmcd = to_protocol(model)
        data = pmcd.to_dict()

        # Verify element types present
        type_counts: dict[str, int] = {}
        for elem in data["elements"]:
            t = elem["_type"]
            type_counts[t] = type_counts.get(t, 0) + 1

        assert type_counts.get("class", 0) == 3
        assert type_counts.get("Enumeration", 0) == 1
        assert type_counts.get("association", 0) == 1
        assert type_counts.get("function", 0) == 1
        assert type_counts.get("mapping", 0) == 1
        assert type_counts.get("service", 0) == 1

    def test_round_trip_recompile(self):
        """Load from SDLC, compile, serialize, re-compile, verify equivalence."""
        model1 = from_sdlc_json(SDLC_JSON)
        json_str = to_json(model1)
        pmcd2 = from_json(json_str)
        elements2 = from_protocol(pmcd2)
        model2 = PureCompiler().compile(elements2)

        # Verify key elements survive
        trade2 = model2.get_class("my::domain::Trade")
        assert trade2 is not None
        assert trade2.get_property("id") is not None
        assert trade2.get_property("ticker") is not None

        mapping2 = model2.get_mapping("my::store::TradeMapping")
        assert mapping2 is not None
        assert len(mapping2.class_mappings) == 1

        svc2 = model2.get_service("my::api::TradeService")
        assert svc2 is not None
        assert svc2.pattern == "/api/trades/{ticker}"


# ---------------------------------------------------------------------------
# Test: from_depot_entities
# ---------------------------------------------------------------------------


class TestDepotEntities:
    def test_depot_entities_with_content(self):
        """Depot-style entity dicts with 'entity' -> 'content' wrapping."""
        entities = [
            {
                "entity": {
                    "path": "my::domain::Person",
                    "content": {
                        "_type": "class",
                        "package": "my::domain",
                        "name": "Person",
                        "properties": [
                            {
                                "name": "name",
                                "type": "String",
                                "multiplicity": {
                                    "lowerBound": 1,
                                    "upperBound": 1,
                                },
                            }
                        ],
                    },
                }
            },
            {
                "entity": {
                    "path": "my::domain::Color",
                    "content": {
                        "_type": "Enumeration",
                        "package": "my::domain",
                        "name": "Color",
                        "values": [
                            {"value": "RED"},
                            {"value": "GREEN"},
                        ],
                    },
                }
            },
        ]
        model = from_depot_entities(entities)
        person = model.get_class("my::domain::Person")
        assert person is not None
        color = model.get_enumeration("my::domain::Color")
        assert {v.name for v in color.values} == {"RED", "GREEN"}

    def test_depot_entities_raw_elements(self):
        """Depot entities that are just raw element dicts (no wrapping)."""
        entities = [
            {
                "_type": "class",
                "package": "",
                "name": "Simple",
                "properties": [
                    {
                        "name": "x",
                        "type": "Integer",
                        "multiplicity": {"lowerBound": 1, "upperBound": 1},
                    }
                ],
            }
        ]
        model = from_depot_entities(entities)
        simple = model.get_class("Simple")
        assert simple.get_property("x") is not None

    def test_depot_entities_empty(self):
        """Empty entity list should produce an empty model."""
        model = from_depot_entities([])
        # Should have only built-in types
        assert len(model._classes) == 0

    def test_depot_entities_with_content_key(self):
        """Entity dicts with direct 'content' key (no 'entity' wrapping)."""
        entities = [
            {
                "content": {
                    "_type": "class",
                    "package": "",
                    "name": "Flat",
                    "properties": [],
                }
            }
        ]
        model = from_depot_entities(entities)
        assert model.get_class("Flat") is not None


# ---------------------------------------------------------------------------
# Test: from_sdlc_json with entities format
# ---------------------------------------------------------------------------


class TestSdlcJsonVariants:
    def test_sdlc_json_entities_key(self):
        """SDLC JSON that uses 'entities' key instead of 'elements'."""
        raw = json.dumps(
            {
                "_type": "data",
                "serializer": {},
                "entities": [
                    {
                        "path": "my::Foo",
                        "content": {
                            "_type": "class",
                            "package": "my",
                            "name": "Foo",
                            "properties": [],
                        },
                    }
                ],
            }
        )
        model = from_sdlc_json(raw)
        foo = model.get_class("my::Foo")
        assert foo is not None


# ---------------------------------------------------------------------------
# Test: Error handling
# ---------------------------------------------------------------------------


class TestErrorHandling:
    def test_invalid_json(self):
        with pytest.raises(json.JSONDecodeError):
            from_sdlc_json("not valid json {{{")

    def test_sdlc_client_network_error(self):
        client = LegendSdlcClient("http://nonexistent.invalid:9999")
        with pytest.raises(LegendSdlcClientError):
            client.get_entities("PROD-1")

    def test_depot_client_network_error(self):
        client = LegendDepotClient("http://nonexistent.invalid:9999")
        with pytest.raises(LegendSdlcClientError):
            client.get_entities("org", "art", "1.0")


# ---------------------------------------------------------------------------
# Test: Mapping to_dict round-trip
# ---------------------------------------------------------------------------


class TestMappingProtocolRoundTrip:
    def test_mapping_to_dict_and_back(self):
        """ProtocolMapping -> dict -> ProtocolMapping preserves data."""
        pm = ProtocolMapping(
            package="my::store",
            name="TestMapping",
            classMappings=[
                ProtocolMapping.__dataclass_fields__  # just use _from_dict below
            ],
        )
        # Build from dict instead
        d = {
            "_type": "mapping",
            "package": "my::store",
            "name": "TestMapping",
            "classMappings": [
                {
                    "_type": "relational",
                    "class": "my::Foo",
                    "root": True,
                    "mainTable": {"schema": "dbo", "table": "foo_table"},
                    "propertyMappings": [
                        {
                            "property": {"property": "bar"},
                            "relationalOperation": {"column": "bar_col"},
                        }
                    ],
                }
            ],
        }
        pm = ProtocolMapping._from_dict(d)
        out = pm.to_dict()

        assert out["_type"] == "mapping"
        assert out["name"] == "TestMapping"
        assert len(out["classMappings"]) == 1
        assert out["classMappings"][0]["class"] == "my::Foo"
        assert out["classMappings"][0]["mainTable"]["table"] == "foo_table"
        assert out["classMappings"][0]["mainTable"]["schema"] == "dbo"

    def test_service_to_dict_and_back(self):
        d = {
            "_type": "service",
            "package": "my::api",
            "name": "Svc",
            "pattern": "/api/test",
            "documentation": "test service",
            "execution": {
                "_type": "pureSingleExecution",
                "func": "my::fn",
                "mapping": "my::Map",
            },
            "parameters": [
                {
                    "name": "x",
                    "type": "String",
                    "multiplicity": {"lowerBound": 1, "upperBound": 1},
                }
            ],
        }
        ps = ProtocolService._from_dict(d)
        out = ps.to_dict()
        assert out["pattern"] == "/api/test"
        assert out["documentation"] == "test service"
        assert out["execution"]["func"] == "my::fn"
        assert len(out["parameters"]) == 1


# ---------------------------------------------------------------------------
# Test: Constraint round-trip
# ---------------------------------------------------------------------------


class TestConstraintProtocol:
    def test_constraint_preserved_through_round_trip(self):
        data = {
            "_type": "data",
            "serializer": {},
            "elements": [
                {
                    "_type": "class",
                    "package": "",
                    "name": "Validated",
                    "properties": [
                        {
                            "name": "x",
                            "type": "Integer",
                            "multiplicity": {"lowerBound": 1, "upperBound": 1},
                        }
                    ],
                    "constraints": [
                        {"name": "positiveX"},
                        {"name": "boundedX"},
                    ],
                }
            ],
        }
        model = compile_protocol(PureModelContextData.from_dict(data))
        cls = model.get_class("Validated")
        constraint_names = {c.name for c in cls.constraints}
        assert constraint_names == {"positiveX", "boundedX"}

        # Serialize back and verify constraints are present
        pmcd = to_protocol(model)
        pc = pmcd.elements[0]
        assert isinstance(pc, ProtocolClass)
        assert len(pc.constraints) == 2
        assert {c.name for c in pc.constraints} == {"positiveX", "boundedX"}
