"""Pass 1: Register all top-level elements into the PureModel package tree."""

from __future__ import annotations

from legend.compiler.errors import PureCompilationError
from legend.core.m3.associations import Association
from legend.core.m3.functions import ConcreteFunctionDefinition
from legend.core.m3.graph import PureModel
from legend.core.m3.mapping import Mapping
from legend.core.m3.packages import Package, PackageableElement
from legend.core.m3.profiles import Profile
from legend.core.m3.service import Service
from legend.core.m3.types import Class, Enumeration


def register_symbols(
    elements: list[PackageableElement],
    model: PureModel,
) -> list[PureCompilationError]:
    """Register all elements into the model, returning any errors encountered."""
    errors: list[PureCompilationError] = []

    for element in elements:
        if isinstance(element, Package):
            continue

        # Resolve the element's simple name and parent package
        _resolve_name_and_package(element, model)

        # Check for duplicates
        path = element.path
        existing = model.get_element(path)
        if existing is not None:
            errors.append(
                PureCompilationError(
                    f"Duplicate element: '{path}' is already defined",
                    source_information=getattr(element, "source_information", None),
                )
            )
            continue

        # Add to parent package
        if element.package is None:
            model.root_package.add_child(element)
        elif element.name not in element.package.children:
            element.package.add_child(element)

        # Register in model
        if isinstance(element, Class):
            model.add_class(element)
        elif isinstance(element, Enumeration):
            model.add_enumeration(element)
        elif isinstance(element, ConcreteFunctionDefinition):
            model.add_function(element)
        elif isinstance(element, Association):
            model.add_association(element)
        elif isinstance(element, Profile):
            model.add_profile(element)
        elif isinstance(element, Mapping):
            model.add_mapping(element)
        elif isinstance(element, Service):
            model.add_service(element)
        else:
            errors.append(
                PureCompilationError(
                    f"Unsupported element type: {type(element).__name__} for '{element.name}'",
                    source_information=getattr(element, "source_information", None),
                )
            )

    return errors


def _resolve_name_and_package(element: PackageableElement, model: PureModel) -> None:
    """Resolve the element's simple name and parent package from its qualified name.

    The parser may store the full path in ``_full_path`` (with simple name in ``.name``),
    or as a single ``::``-separated string in ``.name``.  This function normalises both
    forms: it splits the qualified path, sets ``.name`` to the simple name, and assigns
    the parent ``Package`` (creating intermediates as needed) — but does NOT call
    ``add_child`` (that is done later after duplicate checking).
    """
    if element.package is not None:
        return

    full_name: str = getattr(element, "_full_path", None) or element.name
    if "::" in full_name:
        parts = full_name.split("::")
        element.name = parts[-1]
        pkg_path = "::".join(parts[:-1])
        element.package = model.get_or_create_package(pkg_path)
    # else: stays at Root (package=None, added later)
