from __future__ import annotations

from legend.core.m4.source_information import SourceInformation


class PureCompilationError:
    """A single compilation error with an associated source location."""

    def __init__(
        self,
        message: str,
        source_information: SourceInformation | None = None,
    ) -> None:
        self.message = message
        self.source_information = source_information

    def __str__(self) -> str:
        if self.source_information:
            return f"{self.source_information}: {self.message}"
        return self.message

    def __repr__(self) -> str:
        return f"PureCompilationError({self.message!r})"


class PureCompilationException(Exception):
    """Raised when compilation fails, collecting multiple errors."""

    def __init__(self, errors: list[PureCompilationError]) -> None:
        self.errors = errors
        messages = "\n".join(f"  - {e}" for e in errors)
        super().__init__(f"Compilation failed with {len(errors)} error(s):\n{messages}")
