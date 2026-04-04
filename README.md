# legend-python

A Python implementation of [Legend Pure](https://github.com/finos/legend-pure) and [Legend Engine](https://github.com/finos/legend-engine) -- no Java dependency required.

legend-python reimplements the core Legend stack in Python: the Pure language type system, a multi-pass compiler, a tree-walking interpreter, TDS (Tabular Data Set) query execution, relational mappings, temporal milestoning, service definitions, and execution plans. Models can be loaded from Legend SDLC/Depot JSON, manipulated in Python, and emitted as valid Pure source text.

## What is Legend?

[Legend](https://legend.finos.org/) is an open-source data management platform originally developed at Goldman Sachs and contributed to [FINOS](https://www.finos.org/). It provides:

- **Pure** -- a strongly-typed, functional, expression-oriented modeling language for defining data models, mappings, and business logic
- **Legend Engine** -- compiles Pure models into execution plans and runs queries against relational databases
- **Legend SDLC/Studio** -- collaborative model development with version control
- **Legend Depot** -- model artifact repository

The Java-based Legend stack is powerful but heavyweight. legend-python provides the same capabilities as a lightweight Python library, making Legend models accessible to data scientists, analysts, and Python-based data pipelines without requiring a Java runtime.

## Installation

```bash
uv add legend
# or
pip install legend
```

Optional database backends:

```bash
uv add "legend[duckdb]"     # DuckDB support
uv add "legend[postgres]"   # PostgreSQL support
```

Requires Python 3.12+.

## Quick start

### Parse and compile a Pure model

```python
from legend.language.parser import parse_pure
from legend.compiler import PureCompiler
from legend.core.m3.packages import PackageableElement

source = """
Class my::Person
{
    firstName: String[1];
    lastName: String[1];
    age: Integer[1];
}

function my::greet(p: my::Person[1]): String[1]
{
    'Hello, ' + $p.firstName + ' ' + $p.lastName
}
"""

elements = [e for e in parse_pure(source) if isinstance(e, PackageableElement)]
compiler = PureCompiler()
model = compiler.compile(elements)

person = model.get_class("my::Person")
print(person.name)  # "Person"
print([p.name for p in person.properties])  # ["firstName", "lastName", "age"]
```

### Interpret a Pure function

```python
from legend.interpreter.interpreter import PureInterpreter

interp = PureInterpreter(model)

person = interp.create_instance("my::Person", {
    "firstName": "Alice",
    "lastName": "Smith",
    "age": 30,
})

result = interp.execute("my::greet", [person])
print(result)  # "Hello, Alice Smith"
```

### Query with TDS

```python
from legend.store.relational.connection import SqliteConnection
from legend.store.relational.table_manager import TableManager
from legend.tds import TdsFrame, agg_count, agg_sum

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
model = PureCompiler().compile(elements)
trade_class = model.get_class("my::Trade")

conn = SqliteConnection(":memory:")
mgr = TableManager(conn)
mgr.create_table(trade_class)
mgr.insert_instances(trade_class, [
    {"id": 1, "ticker": "AAPL", "quantity": 100.0, "price": 150.0, "trader": "Alice"},
    {"id": 2, "ticker": "GOOG", "quantity": 50.0, "price": 2800.0, "trader": "Bob"},
    {"id": 3, "ticker": "AAPL", "quantity": 200.0, "price": 155.0, "trader": "Alice"},
])

frame = TdsFrame.from_class(trade_class, model)

result = (
    frame.filter(lambda r: r.ticker == "AAPL")
    .select(["ticker", "quantity", "price"])
    .sort("price", ascending=False)
    .limit(2)
    .execute(conn._conn)
)
print(result.to_dicts())
# [{"ticker": "AAPL", "quantity": 200.0, "price": 155.0},
#  {"ticker": "AAPL", "quantity": 100.0, "price": 150.0}]

# Group by with aggregations
agg_result = (
    frame.group_by(
        keys=["ticker"],
        aggregations=[agg_count(alias="trade_count"), agg_sum("quantity", alias="total_qty")],
    )
    .sort("ticker")
    .execute(conn._conn)
)

# Generate SQL without executing
sql = frame.filter(lambda r: r.quantity > 100).select(["ticker"]).to_sql()
```

### Relational mappings

Define how Pure classes map to database tables, then query using Pure property names while SQL uses the mapped column names:

```python
source = """
Class my::Trade
{
    id: Integer[1];
    ticker: String[1];
    quantity: Float[1];
}

Mapping my::TradeMapping
(
    Trade: Relational
    {
        ~mainTable trades
        id: trades.trade_id,
        ticker: trades.ticker_symbol,
        quantity: trades.qty
    }
)
"""

elements = [e for e in parse_pure(source) if isinstance(e, PackageableElement)]
model = PureCompiler().compile(elements)

from legend.tds.mapped_frame import MappedTdsFrame
mapping = model.get_mapping("my::TradeMapping")
trade_class = model.get_class("my::Trade")

frame = MappedTdsFrame.from_mapping(trade_class, mapping, model)
sql = frame.filter(lambda r: r.qty > 100).to_sql()
# SQL references "trades.qty", not "quantity"
```

### Temporal milestoning

Classes annotated with temporal stereotypes automatically gain date-range properties and support point-in-time queries:

```python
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
trade = model.get_class("my::Trade")

# Compiler auto-injects businessDate_from and businessDate_thru properties
frame = TdsFrame.from_class(trade, model)
sql = frame.as_of("2025-06-15").to_sql()
# SQL includes: WHERE "businessDate_from" <= '2025-06-15' AND "businessDate_thru" > '2025-06-15'
```

### Service definitions

Define named, parameterized query endpoints:

```python
source = """
Class my::Trade { id: Integer[1]; ticker: String[1]; }

function my::getByTicker(t: String[1]): String[1]
{
    $t
}

Service my::TradeService
{
    pattern: '/api/trades/{ticker}';
    documentation: 'Get trades by ticker';
    execution: Single
    {
        function: my::getByTicker;
    }
    parameters:
    {
        ticker: String[1];
    }
}
"""

from legend.service.executor import ServiceExecutor

elements = [e for e in parse_pure(source) if isinstance(e, PackageableElement)]
model = PureCompiler().compile(elements)

executor = ServiceExecutor(model)
result = executor.execute("my::TradeService", {"ticker": "AAPL"})
```

### Load models from Legend SDLC/Depot

```python
from legend.protocol.serialization import from_sdlc_json, load_model_from_file

# From a JSON file (Legend protocol format)
model = load_model_from_file("my_model.json")

# From Legend SDLC JSON string
model = from_sdlc_json(json_string)

# From Legend SDLC/Depot APIs
from legend.protocol.sdlc_client import LegendSdlcClient, LegendDepotClient

sdlc = LegendSdlcClient("https://legend-sdlc.example.com/api")
model = sdlc.load_model("my-project-id")

depot = LegendDepotClient("https://legend-depot.example.com/api")
model = depot.load_model("org.example", "my-model", "1.0.0")
```

### Generate Pure source from Python model

```python
from legend.codegen.pure_generator import PureCodeGenerator

# Generate Pure source for the entire model
pure_source = model.to_pure()
print(pure_source)

# Generate a single element
gen = PureCodeGenerator()
print(gen.generate_class(model.get_class("my::Trade")))
```

### Execution plans

Inspect structured query plans before execution:

```python
frame = TdsFrame.from_class(trade_class, model)
plan = frame.filter(lambda r: r.quantity > 100).select(["ticker"]).to_plan()

print(plan.describe())
# ExecutionPlan
# └── SQL [default]
#     SELECT "ticker" FROM (SELECT * FROM Trade WHERE "quantity" > 100) ...
#     Columns: ticker (TEXT)

# Serialize/deserialize plans
plan_json = plan.to_dict()
```

### Interactive REPL

```bash
legend-pure              # Start interactive REPL
legend-pure --file model.pure   # Load and compile a .pure file
legend-pure --eval "1 + 2"      # Evaluate an expression
```

```
pure> Class my::Person { name: String[1]; age: Integer[1]; }
Compiled: my::Person

pure> :model
Classes: my::Person

pure> 1 + 2
3
```

## Feature matrix

### Pure Language

| Feature | Status |
|---------|--------|
| Classes with properties, multiplicities | Done |
| Enumerations | Done |
| Associations (bidirectional property injection) | Done |
| Functions with expression bodies | Done |
| Class inheritance / generalization (`extends`) | Done |
| Generic type parameters (`Class<T>`, `Class<T extends Number>`) | Done |
| Profiles, stereotypes, tagged values | Done |
| Constraints (`constraint validAge: $this.age >= 0`) | Done |
| Derived / qualified properties (`fullName() {...}: String[1]`) | Done |
| Import statements (`import my::pkg::*`) | Done |
| Let expressions (`let x = 5`) | Done |
| If expressions (`if($x > 0, \|'yes', \|'no')`) | Done |
| Multi-expression function bodies | Done |
| Lambda expressions with pipe syntax | Done |
| Operator precedence (or < and < equality < comparison < additive < multiplicative < unary) | Done |
| Single-quoted strings with escape sequences | Done |
| Source location tracking (line/column on errors) | Done |

### Compiler

| Feature | Status |
|---------|--------|
| 3-pass pipeline (symbol registration, type resolution, validation) | Done |
| Generalization linking and inherited property resolution | Done |
| Association property injection into both endpoint classes | Done |
| Primitive type hierarchy (Integer extends Number, DateTime extends Date, etc.) | Done |
| Generic type parameter resolution and bounded type parameters | Done |
| Lambda type inference for collection operations (filter, map, exists, forAll, find) | Done |
| Import resolution (wildcard and specific) | Done |
| Milestoning detection and auto-injection of temporal properties | Done |
| Mapping compilation with property name validation | Done |
| Service compilation with function/parameter resolution | Done |
| Source information propagation on all error messages | Done |
| mypy strict compliance (zero errors across 67 source files) | Done |

### Interpreter

| Feature | Status |
|---------|--------|
| Arithmetic, comparison, string, boolean operators | Done |
| Property access on instances (`$person.name`) | Done |
| `let` / `if` / `match` / `new` special forms | Done |
| Native stdlib: 100+ functions (collection, string, math, date, lang, boolean, meta, IO) | Done |
| User-defined function dispatch | Done |
| Runtime constraint evaluation (raises `ConstraintViolationError`) | Done |
| Derived property evaluation (transparent computed properties) | Done |
| Qualified property access with parameters | Done |
| `match` with type-based pattern matching | Done |
| `new` object instantiation with property initialization | Done |

### TDS (Tabular Data Set)

| Feature | Status |
|---------|--------|
| filter, select, sort, limit, distinct | Done |
| group_by with aggregations (count, sum, avg, min, max) | Done |
| extend (computed columns), rename | Done |
| join | Done |
| SQL generation with dialect support | Done |
| Query optimizer (predicate pushdown, projection pruning, limit merging) | Done |
| Execute against SQLite | Done |
| Execute against DuckDB | Done (optional dep) |
| Execute against PostgreSQL | Done (optional dep) |
| Execution plan generation and inspection | Done |

### Relational Mapping

| Feature | Status |
|---------|--------|
| Pure-to-relational class mappings | Done |
| Property-to-column mapping | Done |
| `~mainTable` directive with optional schema | Done |
| MappedTdsFrame (query with Pure names, SQL uses mapped columns) | Done |
| Multiple class mappings per Mapping element | Done |

### Milestoning (Temporal)

| Feature | Status |
|---------|--------|
| Business temporal (`<<temporal.businessTemporal>>`) | Done |
| Processing temporal (`<<temporal.processingTemporal>>`) | Done |
| Bitemporal (both dimensions) | Done |
| Auto-injected from/thru date properties | Done |
| `as_of(date)` point-in-time TDS queries | Done |

### Services

| Feature | Status |
|---------|--------|
| Service definitions with URL patterns | Done |
| Service parameters with type validation | Done |
| PureSingleExecution (function + mapping reference) | Done |
| PureMultiExecution (keyed execution dispatch) | Done |
| ServiceExecutor with parameter binding and validation | Done |

### Protocol / Interop

| Feature | Status |
|---------|--------|
| JSON serialization (`to_json` / `from_json`) | Done |
| Round-trip `PureModelContextData` | Done |
| Load from Legend SDLC JSON format | Done |
| Load from Legend Depot entity format | Done |
| SDLC and Depot API clients (`LegendSdlcClient`, `LegendDepotClient`) | Done |
| Merge multiple models (`merge_models()`) | Done |
| Load from file, dict, or URL | Done |

### Code Generation

| Feature | Status |
|---------|--------|
| Python model to Pure source text (`PureCodeGenerator`) | Done |
| Expression generation with operator precedence | Done |
| Round-trip verified (parse -> compile -> generate -> reparse) | Done |
| `model.to_pure()` convenience method | Done |

### Developer Experience

| Feature | Status |
|---------|--------|
| Interactive REPL (`legend-pure` CLI) | Done |
| `--file` and `--eval` CLI modes | Done |
| GitHub Actions CI (Python 3.12/3.13, lint, typecheck, test) | Done |
| 1000+ tests | Done |
| PCT (Pure Compatibility Tests) -- 198 functions, 100% coverage | Done |
| mypy strict, ruff lint clean | Done |

## PCT (Pure Compatibility Tests)

legend includes a PCT framework modeled after the upstream [FINOS Legend PCT system](https://github.com/finos/legend-pure). PCT tests verify that every cataloged Pure function and grammar feature works correctly through the full pipeline (parse, compile, interpret).

**Current coverage: [198/198 functions (100%)](PCT_REPORT.md)**

```bash
# Run PCT tests
uv run pytest tests/pct/ -v

# Regenerate the coverage report
uv run python -m tests.pct.generate_report --md > PCT_REPORT.md
```

The [PCT report](PCT_REPORT.md) lists every function with its status and test count. The [PCT registry](tests/pct/pct_registry.py) catalogs every upstream Pure function path, and the [report generator](tests/pct/generate_report.py) cross-references test results against it.

## Architecture

```
Legend SDLC/Depot JSON ──> Python model ──> Pure source text
                               ^                  |
                               └──── parse <──────┘

Pure source text --> Parser --> AST --> Compiler (3-pass) --> PureModel
                                                                |
                                           +--------------------+--------------------+
                                           |                    |                    |
                                      Interpreter          TDS Queries         Code Generator
                                           |                    |                    |
                                      evaluate()     filter/select/sort/...    generate_model()
                                           |                    |                    |
                                        result            SQL + execute          Pure source
```

- **`core/m3/`** -- Pure metamodel as Python dataclasses. `PureModel` is the central compiled graph with registries for classes, enumerations, functions, associations, mappings, services, and profiles.
- **`core/m4/`** -- Universal model layer. `CoreInstance` protocol and `DynamicCoreInstance` runtime object representation.
- **`core/stdlib/`** -- 100+ native Pure functions (collection, string, math, date, lang, boolean, meta, IO).
- **`language/`** -- Hand-written recursive-descent parser and tokenizer. Produces `PackageableElement` nodes with `UnresolvedGenericType` placeholders.
- **`compiler/`** -- Multi-pass pipeline: symbol registration, import resolution, milestoning detection, type resolution (including generics and lambda inference), and validation.
- **`interpreter/`** -- Tree-walking evaluator dispatching on `ValueSpecification` subtypes. Supports special forms (let, if, match, new), operators, native functions, user-defined functions, constraints, and derived properties.
- **`tds/`** -- Lazy SQL query builder with immutable builder pattern. Includes query optimizer, SQL generator with dialect support, and execution plan generation.
- **`store/`** -- Pluggable relational store with `StoreConnection` protocol. SQLite (built-in), DuckDB and PostgreSQL (optional). `TableManager` creates tables from Pure classes.
- **`protocol/`** -- JSON serialization for Legend ecosystem interop. Loads from SDLC/Depot formats. API clients for remote model loading.
- **`codegen/`** -- Pure source text generation from Python model. Full round-trip support.
- **`service/`** -- Service executor with parameter validation and function dispatch.
- **`execution/`** -- Structured execution plans with SQL nodes, plan generation, serialization, and execution.
- **`cli/`** -- Interactive REPL and command-line interface.

See [CLAUDE.md](CLAUDE.md) for detailed architecture notes and key implementation patterns.

## Development

```bash
git clone https://github.com/nickyhof/legend-python.git
cd legend-python

# Install all dependencies (requires uv)
uv sync --all-extras

# Run tests
uv run pytest

# Run a specific test file
uv run pytest tests/integration/test_end_to_end.py -v

# Run tests matching a pattern
uv run pytest -k "test_filter"

# Lint
uv run ruff check src/ tests/

# Lint with auto-fix
uv run ruff check --fix src/ tests/

# Type check (strict mode)
uv run mypy src/legend/

# Start the REPL
uv run legend-pure
```

## License

[Apache 2.0](LICENSE)
