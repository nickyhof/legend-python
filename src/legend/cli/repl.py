"""Interactive REPL for evaluating Pure source text."""

from __future__ import annotations

import io
from typing import Any

from legend.compiler.compiler import PureCompiler
from legend.compiler.errors import PureCompilationException
from legend.core.m3.graph import PureModel
from legend.core.m3.packages import PackageableElement
from legend.interpreter.interpreter import PureInterpreter
from legend.language.parser import ParseError, parse_pure


def _is_definition(source: str) -> bool:
    """Heuristic: check if the source starts with a top-level keyword."""
    stripped = source.strip()
    keywords = ("Class ", "Enum ", "Association ", "Profile ", "function ", "import ")
    return any(stripped.startswith(kw) for kw in keywords)


def _wrap_as_function(expr_source: str) -> str:
    """Wrap a standalone expression in a temporary function for parsing."""
    return f"function __repl__eval__(): Any[*]\n{{\n  {expr_source}\n}}\n"


class PureRepl:
    """Interactive Pure REPL that maintains persistent model state.

    Can be used programmatically via :meth:`handle_input` or interactively
    via :meth:`run`.
    """

    HELP_TEXT = (
        "Legend Pure REPL\n"
        "  :help   - Show this help message\n"
        "  :model  - Show registered classes, enumerations, functions, and associations\n"
        "  :quit   - Exit the REPL\n"
        "\n"
        "Enter Pure definitions (Class, Enum, function, ...) or expressions to evaluate."
    )

    def __init__(self, model: PureModel | None = None) -> None:
        self._model = model or PureModel()
        self._compiler = PureCompiler(self._model)
        self._interpreter = PureInterpreter(self._model)
        self._output = io.StringIO()

    @property
    def model(self) -> PureModel:
        return self._model

    @property
    def output(self) -> str:
        """Return and clear captured output."""
        value = self._output.getvalue()
        self._output = io.StringIO()
        return value

    def _print(self, text: str) -> None:
        self._output.write(text + "\n")

    def handle_input(self, source: str) -> str:
        """Process a single input line/block and return the output text.

        This is the main entry point for programmatic use and testing.
        """
        stripped = source.strip()
        if not stripped:
            return ""

        # Handle commands
        if stripped.startswith(":"):
            return self._handle_command(stripped)

        # Determine if this is a definition or an expression
        if _is_definition(stripped):
            return self._handle_definition(stripped)
        else:
            return self._handle_expression(stripped)

    def _handle_command(self, cmd: str) -> str:
        cmd_lower = cmd.lower()
        if cmd_lower == ":help":
            return self.HELP_TEXT
        elif cmd_lower == ":model":
            return self._show_model()
        elif cmd_lower == ":quit":
            return ""
        else:
            return f"Unknown command: {cmd}. Type :help for available commands."

    def _show_model(self) -> str:
        lines: list[str] = []

        # Classes
        classes = sorted(self._model._classes.keys())
        if classes:
            lines.append("Classes:")
            for path in classes:
                cls = self._model._classes[path]
                props = ", ".join(p.name for p in cls.properties)
                lines.append(f"  {path} [{props}]")

        # Enumerations
        enums = sorted(self._model._enumerations.keys())
        if enums:
            lines.append("Enumerations:")
            for path in enums:
                enum = self._model._enumerations[path]
                vals = ", ".join(v.name for v in enum.values)
                lines.append(f"  {path} [{vals}]")

        # Functions (exclude internal REPL wrappers)
        func_paths = sorted(p for p in self._model._functions.keys() if not p.startswith("__repl__"))
        if func_paths:
            lines.append("Functions:")
            for path in func_paths:
                funcs = self._model._functions[path]
                lines.append(f"  {path} ({len(funcs)} overload(s))")

        # Associations
        assocs = sorted(self._model._associations.keys())
        if assocs:
            lines.append("Associations:")
            for path in assocs:
                lines.append(f"  {path}")

        if not lines:
            return "Model is empty."

        return "\n".join(lines)

    def _handle_definition(self, source: str) -> str:
        try:
            elements_raw = parse_pure(source, source_id="<repl>")
        except ParseError as e:
            return f"Parse error: {e}"

        elements = [e for e in elements_raw if isinstance(e, PackageableElement)]
        if not elements:
            return "No definitions found."

        try:
            self._compiler.compile(elements)
        except PureCompilationException as e:
            return f"Compilation error: {e}"
        except Exception as e:
            return f"Error: {e}"

        names = []
        for el in elements:
            kind = type(el).__name__
            names.append(f"{kind} {el.path}")
        return "Defined: " + ", ".join(names)

    def _handle_expression(self, source: str) -> str:
        # Wrap expression in a temporary function, parse, compile, and evaluate
        wrapper = _wrap_as_function(source)
        try:
            elements_raw = parse_pure(wrapper, source_id="<repl-expr>")
        except ParseError as e:
            return f"Parse error: {e}"

        elements = [e for e in elements_raw if isinstance(e, PackageableElement)]
        if not elements:
            return "Parse error: could not parse expression."

        try:
            # Use a temporary compiler that shares the model
            temp_compiler = PureCompiler(self._model)
            temp_compiler.compile(elements)
        except PureCompilationException as e:
            return f"Compilation error: {e}"
        except Exception as e:
            return f"Error: {e}"

        try:
            result = self._interpreter.execute("__repl__eval__")
        except Exception as e:
            return f"Runtime error: {e}"
        finally:
            # Clean up the temporary function from the model
            self._model._functions.pop("__repl__eval__", None)

        return self._format_result(result)

    def _format_result(self, value: Any) -> str:
        if value is None:
            return "[]"
        if isinstance(value, list):
            if len(value) == 0:
                return "[]"
            return "[" + ", ".join(self._format_result(v) for v in value) + "]"
        if isinstance(value, str):
            return repr(value)
        return str(value)

    def run(self) -> None:
        """Start the interactive REPL loop."""
        try:
            import readline  # noqa: F401 — enables history/line editing
        except ImportError:
            pass

        print("Legend Pure REPL (type :help for commands, :quit to exit)")

        while True:
            try:
                line = input("pure> ")
            except (EOFError, KeyboardInterrupt):
                print()
                break

            stripped = line.strip()
            if stripped.lower() == ":quit":
                break

            # Accumulate multi-line input for definitions
            if _is_definition(stripped):
                source = self._accumulate_block(line)
            else:
                source = line

            result = self.handle_input(source)
            if result:
                print(result)

    def _accumulate_block(self, first_line: str) -> str:
        """Read additional lines until braces are balanced."""
        lines = [first_line]
        depth = first_line.count("{") - first_line.count("}")
        while depth > 0:
            try:
                line = input("  ... ")
            except (EOFError, KeyboardInterrupt):
                print()
                break
            lines.append(line)
            depth += line.count("{") - line.count("}")
        return "\n".join(lines)
