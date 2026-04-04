"""Pure native functions: meta::pure::functions::io::*"""

from __future__ import annotations

from typing import Any


def pure_print(value: Any) -> None:
    print(value, end="")


def pure_println(value: Any) -> None:
    print(value)
