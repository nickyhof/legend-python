"""Pure native functions: meta::pure::functions::boolean::*

Identity and reference equality operations.
"""

from __future__ import annotations

from typing import Any


def pure_eq(a: Any, b: Any) -> bool:
    """Reference equality — checks if a and b are the same object."""
    return a is b


def pure_is(a: Any, b: Any) -> bool:
    """Identity check — same as eq (reference equality)."""
    return a is b
