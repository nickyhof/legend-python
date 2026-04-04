"""CLI entry point for the Legend Pure REPL and file execution."""

from __future__ import annotations

import argparse
import sys

from legend.cli.repl import PureRepl
from legend.compiler.compiler import PureCompiler
from legend.compiler.errors import PureCompilationException
from legend.core.m3.packages import PackageableElement
from legend.interpreter.interpreter import PureInterpreter
from legend.language.parser import ParseError, parse_pure


def _run_file(path: str) -> int:
    """Parse, compile, and optionally execute a .pure file."""
    try:
        with open(path) as f:
            source = f.read()
    except FileNotFoundError:
        print(f"Error: file not found: {path}", file=sys.stderr)
        return 1
    except OSError as e:
        print(f"Error reading file: {e}", file=sys.stderr)
        return 1

    try:
        elements_raw = parse_pure(source, source_id=path)
    except ParseError as e:
        print(f"Parse error: {e}", file=sys.stderr)
        return 1

    elements = [e for e in elements_raw if isinstance(e, PackageableElement)]
    if not elements:
        print("No definitions found in file.", file=sys.stderr)
        return 1

    compiler = PureCompiler()
    try:
        model = compiler.compile(elements)
    except PureCompilationException as e:
        print(f"Compilation error: {e}", file=sys.stderr)
        return 1

    print(f"Compiled {len(elements)} element(s) from {path}")

    # If a main() function exists, execute it
    try:
        funcs = model.get_functions("main")
    except KeyError:
        funcs = []
    if not funcs:
        try:
            funcs = model.get_functions("::main")
        except KeyError:
            funcs = []

    if funcs:
        interp = PureInterpreter(model)
        try:
            result = interp.execute(funcs[0].path)
            if result is not None:
                print(result)
        except Exception as e:
            print(f"Runtime error: {e}", file=sys.stderr)
            return 1

    return 0


def _run_eval(expression: str) -> int:
    """Evaluate a single Pure expression and print the result."""
    repl = PureRepl()
    result = repl.handle_input(expression)
    if result:
        print(result)
    return 0


def main(args: list[str] | None = None) -> int:
    """Main CLI entry point."""
    parser = argparse.ArgumentParser(
        prog="legend-pure",
        description="Legend Pure REPL and file executor",
    )
    parser.add_argument(
        "--file",
        metavar="PATH",
        help="Parse, compile, and execute a .pure file",
    )
    parser.add_argument(
        "--eval",
        metavar="EXPRESSION",
        help="Evaluate a single Pure expression",
    )

    parsed = parser.parse_args(args)

    if parsed.file:
        return _run_file(parsed.file)
    elif parsed.eval:
        return _run_eval(parsed.eval)
    else:
        repl = PureRepl()
        repl.run()
        return 0


if __name__ == "__main__":
    sys.exit(main())
