from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from legend.core.m4.source_information import SourceInformation


@dataclass
class PackageableElement:
    """Base class for all named, packaged elements in a Pure model."""

    name: str
    package: Package | None = field(default=None, repr=False)
    source_information: SourceInformation | None = field(default=None, repr=False)

    @property
    def path(self) -> str:
        if self.package is None or self.package.path == "Root":
            return self.name
        return f"{self.package.path}::{self.name}"

    def __str__(self) -> str:
        return self.path


@dataclass
class Package(PackageableElement):
    """A Pure package containing child elements."""

    children: dict[str, PackageableElement] = field(default_factory=dict, repr=False)

    def add_child(self, element: PackageableElement) -> None:
        if element.name in self.children:
            raise ValueError(f"Element '{element.name}' already exists in package '{self.path}'")
        self.children[element.name] = element
        element.package = self

    def get_child(self, name: str) -> PackageableElement | None:
        return self.children.get(name)

    def get_or_create_package(self, name: str) -> Package:
        existing = self.children.get(name)
        if existing is not None:
            if not isinstance(existing, Package):
                raise ValueError(f"'{name}' in package '{self.path}' is not a Package")
            return existing
        pkg = Package(name=name)
        self.add_child(pkg)
        return pkg
