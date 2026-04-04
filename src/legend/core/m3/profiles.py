from __future__ import annotations

from dataclasses import dataclass, field

from legend.core.m3.packages import PackageableElement


@dataclass
class Stereotype:
    """A stereotype within a Profile."""

    value: str
    owner: Profile | None = field(default=None, repr=False)

    def __str__(self) -> str:
        if self.owner:
            return f"{self.owner.path}.{self.value}"
        return self.value


@dataclass
class Tag:
    """A tag within a Profile."""

    value: str
    owner: Profile | None = field(default=None, repr=False)

    def __str__(self) -> str:
        if self.owner:
            return f"{self.owner.path}.{self.value}"
        return self.value


@dataclass
class Profile(PackageableElement):
    """A Pure Profile containing stereotypes and tags for metadata annotation."""

    stereotypes: list[Stereotype] = field(default_factory=list)
    tags: list[Tag] = field(default_factory=list)

    def get_stereotype(self, value: str) -> Stereotype | None:
        for s in self.stereotypes:
            if s.value == value:
                return s
        return None

    def get_tag(self, value: str) -> Tag | None:
        for t in self.tags:
            if t.value == value:
                return t
        return None
