#!/usr/bin/env python3
"""PCT Coverage Report Generator.

Runs PCT tests and generates a coverage report showing which upstream
Pure functions are supported by legend-python.

Usage:
    uv run python -m tests.pct.generate_report          # text report
    uv run python -m tests.pct.generate_report --json    # JSON report
    uv run python -m tests.pct.generate_report --md      # Markdown report
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

from tests.pct.pct_registry import REGISTRY, PCTFunction


@dataclass
class TestResult:
    function_path: str
    test_name: str
    passed: bool
    error: str = ""


@dataclass
class FunctionStatus:
    function: PCTFunction
    tests_passed: int = 0
    tests_failed: int = 0
    tests_total: int = 0
    errors: list[str] = field(default_factory=list)

    @property
    def status(self) -> str:
        if self.tests_total == 0:
            return "NOT_TESTED"
        if self.tests_failed == 0:
            return "PASS"
        if self.tests_passed == 0:
            return "FAIL"
        return "PARTIAL"


def run_tests() -> Path:
    """Run PCT tests and produce a JUnit XML report."""
    report_dir = Path("build/pct-reports")
    report_dir.mkdir(parents=True, exist_ok=True)
    xml_path = report_dir / "pct-results.xml"

    subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "tests/pct/",
            f"--junitxml={xml_path}",
            "-v",
            "--tb=line",
            "-q",
        ],
        cwd=Path(__file__).resolve().parents[2],
        # Don't check return code — we expect some failures
    )
    return xml_path


def parse_results(xml_path: Path) -> list[TestResult]:
    """Parse JUnit XML into TestResult objects."""
    results: list[TestResult] = []
    tree = ET.parse(xml_path)
    root = tree.getroot()

    for testcase in root.iter("testcase"):
        classname = testcase.get("classname", "")
        name = testcase.get("name", "")
        full_name = f"{classname}::{name}"

        failure = testcase.find("failure")
        error = testcase.find("error")
        skipped = testcase.find("skipped")

        if skipped is not None:
            continue

        passed = failure is None and error is None
        error_msg = ""
        if failure is not None:
            error_msg = failure.get("message", "")
        elif error is not None:
            error_msg = error.get("message", "")

        # Extract the PCT function from the class-level marker
        # The classname contains the test class, which maps to a function
        func_path = _extract_function_path(classname)
        results.append(TestResult(func_path, full_name, passed, error_msg))

    return results


def _extract_function_path(classname: str) -> str:
    """Map a test classname back to a PCT function path.

    Uses a reverse lookup from class name to the marker's function path.
    Falls back to classname if no mapping found.
    """
    # The classname format is: tests.pct.test_essential_math.TestPlus
    # We need to find the @pytest.mark.pct(function=...) for this class.
    # Since we can't inspect markers from XML, we use a lookup table.
    return _CLASS_TO_FUNCTION.get(classname, classname)


# Build reverse lookup from test class names to function paths.
# This is populated by scanning the test modules.
_CLASS_TO_FUNCTION: dict[str, str] = {}


def _build_class_lookup() -> None:
    """Build the class-to-function lookup by importing test modules."""
    import importlib
    import inspect

    modules = [
        "tests.pct.test_essential_boolean",
        "tests.pct.test_essential_collection",
        "tests.pct.test_essential_date",
        "tests.pct.test_essential_io",
        "tests.pct.test_essential_lang",
        "tests.pct.test_essential_math",
        "tests.pct.test_essential_meta",
        "tests.pct.test_essential_string",
        "tests.pct.test_grammar",
        "tests.pct.test_remaining",
    ]

    for mod_name in modules:
        try:
            mod = importlib.import_module(mod_name)
        except ImportError:
            continue

        for name, obj in inspect.getmembers(mod, inspect.isclass):
            # Check for pct marker
            marker = getattr(obj, "pytestmark", [])
            for m in marker:
                if m.name == "pct" and "function" in m.kwargs:
                    classname = f"{mod_name}.{name}"
                    _CLASS_TO_FUNCTION[classname] = m.kwargs["function"]


def compute_coverage(results: list[TestResult]) -> dict[str, FunctionStatus]:
    """Compute per-function coverage from test results."""
    # Group results by function path
    by_func: dict[str, list[TestResult]] = defaultdict(list)
    for r in results:
        by_func[r.function_path].append(r)

    # Build status for every registered function
    statuses: dict[str, FunctionStatus] = {}
    for func in REGISTRY.functions:
        status = FunctionStatus(function=func)
        if func.path in by_func:
            for r in by_func[func.path]:
                status.tests_total += 1
                if r.passed:
                    status.tests_passed += 1
                else:
                    status.tests_failed += 1
                    status.errors.append(r.error)
        statuses[func.path] = status

    return statuses


def _status_icon(status: str) -> str:
    return {"PASS": "+", "FAIL": "x", "PARTIAL": "~", "NOT_TESTED": "-"}[status]


def _status_icon_md(status: str) -> str:
    return {
        "PASS": "\u2705",
        "FAIL": "\u274c",
        "PARTIAL": "\u26a0\ufe0f",
        "NOT_TESTED": "\u2b1c",
    }[status]


def print_text_report(statuses: dict[str, FunctionStatus]) -> None:
    """Print a human-readable text report."""
    # Group by category/subcategory
    grouped: dict[str, dict[str, list[FunctionStatus]]] = defaultdict(lambda: defaultdict(list))
    for s in statuses.values():
        grouped[s.function.category][s.function.subcategory].append(s)

    total = len(statuses)
    passed = sum(1 for s in statuses.values() if s.status == "PASS")
    failed = sum(1 for s in statuses.values() if s.status == "FAIL")
    partial = sum(1 for s in statuses.values() if s.status == "PARTIAL")
    not_tested = sum(1 for s in statuses.values() if s.status == "NOT_TESTED")

    print("=" * 72)
    print("  LEGEND-PYTHON  PCT COVERAGE REPORT")
    print("=" * 72)
    print()
    print(f"  Total functions:  {total}")
    print(f"  [+] Passing:      {passed} ({100 * passed / total:.0f}%)")
    print(f"  [~] Partial:      {partial} ({100 * partial / total:.0f}%)")
    print(f"  [x] Failing:      {failed} ({100 * failed / total:.0f}%)")
    print(f"  [-] Not tested:   {not_tested} ({100 * not_tested / total:.0f}%)")
    print()

    for category in sorted(grouped):
        cat_statuses = [s for sub in grouped[category].values() for s in sub]
        cat_pass = sum(1 for s in cat_statuses if s.status == "PASS")
        print(f"  {category.upper()} ({cat_pass}/{len(cat_statuses)})")
        print("  " + "-" * 68)

        for subcategory in sorted(grouped[category]):
            funcs = sorted(grouped[category][subcategory], key=lambda s: s.function.name)
            for s in funcs:
                icon = _status_icon(s.status)
                test_info = ""
                if s.tests_total > 0:
                    test_info = f"  ({s.tests_passed}/{s.tests_total} tests)"
                print(f"    [{icon}] {s.function.name:<30} {subcategory:<20}{test_info}")

        print()


def print_markdown_report(statuses: dict[str, FunctionStatus]) -> None:
    """Print a Markdown-formatted report."""
    grouped: dict[str, dict[str, list[FunctionStatus]]] = defaultdict(lambda: defaultdict(list))
    for s in statuses.values():
        grouped[s.function.category][s.function.subcategory].append(s)

    total = len(statuses)
    passed = sum(1 for s in statuses.values() if s.status == "PASS")
    failed = sum(1 for s in statuses.values() if s.status == "FAIL")
    partial = sum(1 for s in statuses.values() if s.status == "PARTIAL")
    not_tested = sum(1 for s in statuses.values() if s.status == "NOT_TESTED")

    print("# Legend-Python PCT Coverage Report\n")
    print("| Metric | Count | % |")
    print("|--------|------:|--:|")
    print(f"| Total functions | {total} | 100% |")
    print(f"| Passing | {passed} | {100 * passed / total:.0f}% |")
    print(f"| Partial | {partial} | {100 * partial / total:.0f}% |")
    print(f"| Failing | {failed} | {100 * failed / total:.0f}% |")
    print(f"| Not tested | {not_tested} | {100 * not_tested / total:.0f}% |")
    print()

    for category in sorted(grouped):
        cat_statuses = [s for sub in grouped[category].values() for s in sub]
        cat_pass = sum(1 for s in cat_statuses if s.status == "PASS")
        print(f"## {category.title()} ({cat_pass}/{len(cat_statuses)})\n")
        print("| Status | Function | Subcategory | Tests |")
        print("|:------:|----------|-------------|------:|")

        for subcategory in sorted(grouped[category]):
            funcs = sorted(grouped[category][subcategory], key=lambda s: s.function.name)
            for s in funcs:
                icon = _status_icon_md(s.status)
                tests = f"{s.tests_passed}/{s.tests_total}" if s.tests_total > 0 else "-"
                print(f"| {icon} | `{s.function.name}` | {subcategory} | {tests} |")

        print()


def print_json_report(statuses: dict[str, FunctionStatus]) -> None:
    """Print a JSON report."""
    report = {
        "summary": {
            "total": len(statuses),
            "passing": sum(1 for s in statuses.values() if s.status == "PASS"),
            "failing": sum(1 for s in statuses.values() if s.status == "FAIL"),
            "partial": sum(1 for s in statuses.values() if s.status == "PARTIAL"),
            "not_tested": sum(1 for s in statuses.values() if s.status == "NOT_TESTED"),
        },
        "functions": [
            {
                "path": s.function.path,
                "name": s.function.name,
                "category": s.function.category,
                "subcategory": s.function.subcategory,
                "group": s.function.group,
                "status": s.status,
                "tests_passed": s.tests_passed,
                "tests_failed": s.tests_failed,
                "tests_total": s.tests_total,
                "errors": s.errors,
            }
            for s in sorted(statuses.values(), key=lambda s: s.function.path)
        ],
    }
    print(json.dumps(report, indent=2))


def main() -> None:
    parser = argparse.ArgumentParser(description="PCT Coverage Report Generator")
    fmt = parser.add_mutually_exclusive_group()
    fmt.add_argument("--json", action="store_true", help="JSON output")
    fmt.add_argument("--md", action="store_true", help="Markdown output")
    parser.add_argument(
        "--no-run",
        action="store_true",
        help="Skip running tests, use existing XML report",
    )
    args = parser.parse_args()

    _build_class_lookup()

    xml_path = Path("build/pct-reports/pct-results.xml")
    if not args.no_run:
        xml_path = run_tests()

    if not xml_path.exists():
        print("No test results found. Run tests first.", file=sys.stderr)
        sys.exit(1)

    results = parse_results(xml_path)
    statuses = compute_coverage(results)

    if args.json:
        print_json_report(statuses)
    elif args.md:
        print_markdown_report(statuses)
    else:
        print_text_report(statuses)


if __name__ == "__main__":
    main()
