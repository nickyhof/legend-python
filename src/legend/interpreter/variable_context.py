"""Immutable scope chain for variable bindings during Pure expression evaluation."""

from __future__ import annotations

from typing import Any


class VariableContext:
    """Immutable scope chain for variable bindings.

    Each context optionally has a parent, forming a chain. Variable lookup
    walks from the current scope up through parent scopes.
    """

    def __init__(
        self,
        bindings: dict[str, Any] | None = None,
        parent: VariableContext | None = None,
    ) -> None:
        self._bindings: dict[str, Any] = dict(bindings) if bindings else {}
        self._parent = parent

    def get(self, name: str) -> Any:
        """Look up a variable by name, walking the scope chain."""
        if name in self._bindings:
            return self._bindings[name]
        if self._parent is not None:
            return self._parent.get(name)
        raise KeyError(f"Variable '{name}' not found in scope")

    def has(self, name: str) -> bool:
        """Check whether a variable exists in this scope chain."""
        if name in self._bindings:
            return True
        if self._parent is not None:
            return self._parent.has(name)
        return False

    def with_binding(self, name: str, value: Any) -> VariableContext:
        """Return a new context with an additional binding, sharing this as parent."""
        return VariableContext(bindings={name: value}, parent=self)

    def with_bindings(self, bindings: dict[str, Any]) -> VariableContext:
        """Return a new context with multiple additional bindings."""
        return VariableContext(bindings=bindings, parent=self)

    def __repr__(self) -> str:
        keys = list(self._bindings.keys())
        if self._parent:
            return f"VariableContext({keys}, parent={self._parent!r})"
        return f"VariableContext({keys})"
