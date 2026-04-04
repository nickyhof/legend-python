# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Commands

```bash
uv sync --all-extras              # Install all dependencies
uv run pytest                     # Run all tests
uv run pytest tests/path -v       # Run specific test file
uv run pytest -k "test_name"      # Run tests matching pattern
uv run ruff check src/ tests/     # Lint
uv run ruff check --fix src/ tests/  # Lint with auto-fix
uv run mypy src/legend/    # Type check (strict mode, may have gaps)
uv run pytest tests/pct/ -v      # Run PCT (Pure Compatibility Tests)
uv run python -m tests.pct.generate_report        # PCT coverage report (text)
uv run python -m tests.pct.generate_report --md    # PCT coverage report (markdown)
uv run python -m tests.pct.generate_report --json  # PCT coverage report (JSON)
```

## Architecture

legend-python is a Python reimplementation of FINOS legend-pure (type system, compiler) and legend-engine (execution). No Java dependency. The pipeline flows:

```
Pure source text → Parser → unlinked AST → Compiler (3-pass) → PureModel → Interpreter/TDS
```

### Core layers

**`core/m3/`** — Pure metamodel as Python dataclasses. `PureModel` (in `graph.py`) is the central compiled graph that bootstraps primitive types (String, Integer, Float, etc.) with correct hierarchy (Integer extends Number, DateTime extends Date). Classes, enumerations, functions, associations all register here.

**`language/`** — Hand-written recursive-descent parser (`parser.py`) and tokenizer (`lexer.py`). Parser produces `PackageableElement` instances with unresolved type references.

**`compiler/`** — Three-pass pipeline orchestrated by `PureCompiler.compile()`:
1. `symbol_registration` — register elements into package tree, detect duplicates
2. `post_processor` — resolve `UnresolvedGenericType` → concrete types, link generalizations
3. `validator` — verify all references resolved, structural integrity

**`interpreter/`** — Tree-walking evaluator. `Executor` dispatches on `ValueSpecification` subtypes (InstanceValue, VariableExpression, FunctionExpression). Resolution order: special forms (let/if/match/new/copy/eval/instanceOf) → inline operators → native registry → user-defined functions. Meta functions needing model access (enumValues, pathToElement, etc.) get the PureModel injected automatically.

**`tds/`** — Lazy SQL query builder. `TdsFrame` uses immutable builder pattern — every method returns a new frame with the operation appended. `TdsRow` is a proxy that captures attribute access as `ColumnRef` expressions for SQL generation.

**`store/`** — Pluggable store with `StoreConnection` protocol. `TableManager` creates database tables from Pure Class definitions. Supports SQLite (built-in) and DuckDB (optional dependency).

**`protocol/`** — JSON serialization for Legend ecosystem interop. Round-trips through `to_json(model)` / `from_json(json_str)`.

### Key patterns

**UnresolvedGenericType** (`language/unresolved.py`): The single canonical placeholder for type references the parser can't resolve. Both parser and compiler import from this one location. The post_processor replaces these with resolved types in pass 2.

**`_full_path` attribute**: Parser stores fully-qualified names (e.g., `my::pkg::Person`) in `element._full_path` and the simple name in `element.name`. Symbol registration reads `_full_path` to determine package placement.

**Expression trees**: All Pure expressions are `ValueSpecification` subtypes in `core/m3/values.py`. The parser generates `FunctionExpression` nodes for everything — property access is `FunctionExpression(fn="property", args=[$obj, "propName"])`, operators are `FunctionExpression(fn="plus", args=[a, b])`.

**Native function registry** (`interpreter/native_registry.py`): Maps Pure paths like `meta::pure::functions::collection::filter` to Python callables in `core/stdlib/`. Also registers short names (e.g., `"filter"`, `"plus"`). Covers 100+ functions across 8 stdlib modules (collection, string, math, date, lang, boolean, meta, io).

**PCT (Pure Compatibility Tests)** (`tests/pct/`): Conformance test suite modeled after upstream FINOS Legend PCT. Tests 198 functions through the full parse→compile→interpret pipeline. `pct_registry.py` is the canonical function catalog; `generate_report.py` produces coverage reports in text/markdown/JSON.

**DynamicCoreInstance** (`core/m4/core_instance.py`): Runtime representation of Pure objects — property-bag dict, not one Python class per Pure class.

**Constructor syntax** (`^ClassName(prop=val)`): The parser converts `^` constructor expressions into `new()` function calls. Copy syntax `^$var(overrides)` becomes `copy()` calls. The executor handles both via `_eval_new` and `_eval_copy`.

**Date literals** (`%2024-01-15`): The lexer recognizes `%` followed by ISO date/datetime patterns and emits `DATE_LITERAL` tokens. The parser converts these to `InstanceValue` nodes containing Python `date`/`datetime` objects.
