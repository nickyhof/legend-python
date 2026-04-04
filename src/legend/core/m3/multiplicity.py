from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Multiplicity:
    """Pure multiplicity representing cardinality bounds on values."""

    lower_bound: int
    upper_bound: int | None  # None = unbounded (*)

    @property
    def is_required(self) -> bool:
        return self.lower_bound >= 1

    @property
    def is_optional(self) -> bool:
        return self.lower_bound == 0 and self.upper_bound == 1

    @property
    def is_many(self) -> bool:
        return self.upper_bound is None or self.upper_bound > 1

    @property
    def is_one(self) -> bool:
        return self.lower_bound == 1 and self.upper_bound == 1

    def contains(self, count: int) -> bool:
        if count < self.lower_bound:
            return False
        if self.upper_bound is not None and count > self.upper_bound:
            return False
        return True

    def is_subtype_of(self, other: Multiplicity) -> bool:
        if self.lower_bound < other.lower_bound:
            return False
        if other.upper_bound is None:
            return True
        if self.upper_bound is None:
            return False
        return self.upper_bound <= other.upper_bound

    def __str__(self) -> str:
        if self.is_one:
            return "[1]"
        if self.is_optional:
            return "[0..1]"
        if self.lower_bound == 0 and self.upper_bound is None:
            return "[*]"
        if self.lower_bound == 1 and self.upper_bound is None:
            return "[1..*]"
        ub = "*" if self.upper_bound is None else str(self.upper_bound)
        return f"[{self.lower_bound}..{ub}]"


PURE_ONE = Multiplicity(1, 1)
PURE_ZERO = Multiplicity(0, 0)
ZERO_MANY = Multiplicity(0, None)
ZERO_ONE = Multiplicity(0, 1)
ONE_MANY = Multiplicity(1, None)
