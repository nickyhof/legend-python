"""Interpreter-specific error types."""

from __future__ import annotations


class ConstraintViolationError(Exception):
    """Raised when a Pure class constraint evaluates to false at runtime."""

    def __init__(self, constraint_name: str, class_name: str, message: str | None = None) -> None:
        self.constraint_name = constraint_name
        self.class_name = class_name
        self.constraint_message = message
        if message:
            super().__init__(f"Constraint [{constraint_name}] violated on {class_name}: {message}")
        else:
            super().__init__(f"Constraint [{constraint_name}] violated on {class_name}")
