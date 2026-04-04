"""PCT (Pure Compatibility Test) shared fixtures and helpers.

Each PCT test evaluates a Pure source expression through the full pipeline:
  Pure source text → Parser → Compiler → Interpreter → result

Tests are marked with the upstream Pure function path so that coverage
can be tracked against the canonical legend-pure function catalog.
"""

from __future__ import annotations

from typing import Any

import pytest

from legend.compiler import PureCompiler
from legend.core.m3.packages import PackageableElement
from legend.interpreter.interpreter import PureInterpreter
from legend.language.parser import parse_pure


def eval_pure(source: str) -> Any:
    """Parse, compile, and evaluate a Pure source program.

    The source must define a function ``test::go`` that returns the value
    to be checked.
    """
    elements = [e for e in parse_pure(source) if isinstance(e, PackageableElement)]
    compiler = PureCompiler()
    compiler.compile(elements)
    interp = PureInterpreter(compiler.model)
    return interp.execute("test::go")


def assert_pure(source: str) -> None:
    """Assert that a Pure program's ``test::go`` function returns ``true``."""
    result = eval_pure(source)
    assert result is True, f"Expected true, got {result!r}"


def assert_pure_equals(source: str, expected: Any) -> None:
    """Assert that a Pure program's ``test::go`` function returns ``expected``."""
    result = eval_pure(source)
    assert result == expected, f"Expected {expected!r}, got {result!r}"


# ── pytest marker registration ──────────────────────────────────────────────


def pytest_configure(config: pytest.Config) -> None:
    config.addinivalue_line(
        "markers",
        "pct(function): mark test as a PCT test for the given Pure function path",
    )
