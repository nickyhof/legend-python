"""PCT tests for essential / io functions.

Tests: print, println
"""

from __future__ import annotations

import pytest

from tests.pct.conftest import eval_pure

_PREFIX = "meta::pure::functions::io"


@pytest.mark.pct(function=f"{_PREFIX}::print")
class TestPrint:
    def test_print(self, capsys: pytest.CaptureFixture[str]):
        eval_pure("""
            function test::go(): Any[0] { print('hello') }
        """)
        captured = capsys.readouterr()
        assert "hello" in captured.out


@pytest.mark.pct(function=f"{_PREFIX}::println")
class TestPrintln:
    def test_println(self, capsys: pytest.CaptureFixture[str]):
        eval_pure("""
            function test::go(): Any[0] { println('world') }
        """)
        captured = capsys.readouterr()
        assert "world" in captured.out
