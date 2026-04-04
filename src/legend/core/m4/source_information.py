from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class SourceInformation:
    source_id: str
    start_line: int
    start_column: int
    end_line: int
    end_column: int

    def __str__(self) -> str:
        return f"{self.source_id}:{self.start_line}:{self.start_column}-{self.end_line}:{self.end_column}"
