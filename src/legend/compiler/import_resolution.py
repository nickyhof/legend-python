"""Import resolution: build a mapping from simple names to fully-qualified paths."""

from __future__ import annotations

from legend.compiler.errors import PureCompilationError
from legend.core.m3.graph import PureModel
from legend.core.m3.packages import Package
from legend.language.parser import ImportStatement


def resolve_imports(
    imports: list[ImportStatement],
    model: PureModel,
) -> tuple[dict[str, str], list[PureCompilationError]]:
    """Process import statements and return a mapping of simple name -> qualified path.

    For wildcard imports (``my::pkg::*``), all elements in the target package
    are added to the mapping.  For specific imports (``my::pkg::Person``),
    only that element is added.

    Returns:
        A tuple of (import_map, errors).  The import_map maps simple names
        (e.g. ``"Person"``) to fully-qualified paths (e.g. ``"my::pkg::Person"``).
    """
    import_map: dict[str, str] = {}
    errors: list[PureCompilationError] = []

    for imp in imports:
        path = imp.path

        if path.endswith("::*"):
            # Wildcard import: import all elements in the package
            pkg_path = path[:-3]  # strip "::*"
            pkg = _find_package(pkg_path, model)
            if pkg is None:
                errors.append(
                    PureCompilationError(
                        f"Cannot resolve import package '{pkg_path}'",
                        source_information=imp.source_information,
                    )
                )
                continue

            for child_name, child in pkg.children.items():
                if not isinstance(child, Package):
                    import_map[child_name] = child.path
        else:
            # Specific import: import a single element
            element = model.get_element(path)
            if element is None:
                errors.append(
                    PureCompilationError(
                        f"Cannot resolve import '{path}'",
                        source_information=imp.source_information,
                    )
                )
                continue

            simple_name = path.split("::")[-1]
            import_map[simple_name] = path

    return import_map, errors


def _find_package(pkg_path: str, model: PureModel) -> Package | None:
    """Navigate the package tree to find the package at the given path."""
    parts = pkg_path.split("::")
    current: Package = model.root_package
    for part in parts:
        child = current.get_child(part)
        if child is None or not isinstance(child, Package):
            return None
        current = child
    return current
