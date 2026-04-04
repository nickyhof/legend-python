from __future__ import annotations

import csv
import io
from dataclasses import dataclass
from typing import Any

from legend.tds.columns import TdsColumn


@dataclass
class TdsResult:
    """The result of executing a TDS query: column metadata plus rows."""

    columns: list[TdsColumn]
    rows: list[list[Any]]

    def to_dicts(self) -> list[dict[str, Any]]:
        """Convert rows to a list of dictionaries keyed by column name."""
        col_names = [c.name for c in self.columns]
        return [dict(zip(col_names, row)) for row in self.rows]

    def to_csv(self) -> str:
        """Render the result as a CSV string (including header row)."""
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow([c.name for c in self.columns])
        writer.writerows(self.rows)
        return buf.getvalue()

    def column_values(self, name: str) -> list[Any]:
        """Return all values for a given column name."""
        idx = next(i for i, c in enumerate(self.columns) if c.name == name)
        return [row[idx] for row in self.rows]
