#!/usr/bin/env python3
"""Fail CI when the PRD-to-test traceability matrix drifts from source.

This is a documentation integrity check, not a claim of runtime/live acceptance.
"""
from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PRD_PATH = ROOT / "docs" / "PRODUCT_REQUIREMENTS.md"
MATRIX_PATH = ROOT / "docs" / "requirements" / "TRACEABILITY_MATRIX.md"
TESTS_DIR = ROOT / "tests"
SOURCE_MAP_HEADING = "## Canonical PRD source-line map"
CROSSWALK_HEADING = "## Requirement-by-requirement positive/negative test crosswalk (automatically checked)"
RESERVED = {"28", "29", "30"}
DUPLICATED_CONTEXT_IDS = {f"{number:02d}" for number in range(42, 49)}


def fail(errors: list[str]) -> None:
    for error in errors:
        print(f"TRACEABILITY ERROR: {error}", file=sys.stderr)
    raise SystemExit(1)


def section(text: str, heading: str) -> str:
    start = text.find(heading)
    if start < 0:
        raise ValueError(f"missing required heading: {heading}")
    start = text.find("\n", start) + 1
    end = text.find("\n## ", start)
    return text[start:] if end < 0 else text[start:end]


def main() -> None:
    errors: list[str] = []
    prd = PRD_PATH.read_text(encoding="utf-8")
    matrix = MATRIX_PATH.read_text(encoding="utf-8")
    prd_lines = prd.splitlines()
    defined_ids = set(re.findall(r"(?m)^\s*- FR-(\d{2})\b", prd))
    expected_ids = defined_ids - RESERVED

    # Verify every normative FR has a source-line pointer that lands on its PRD line.
    source_section = section(matrix, SOURCE_MAP_HEADING)
    source_refs: dict[str, list[tuple[str, int]]] = {}
    for line in source_section.splitlines():
        if not line.startswith("| FR-"):
            continue
        cells = line.split("|")
        match = re.search(r"FR-(\d{2})", cells[1] if len(cells) > 1 else "")
        anchor = re.search(r"PRODUCT_REQUIREMENTS\.md#L(\d+)", line)
        if not match:
            continue
        requirement_id = match.group(1)
        context = cells[2].strip() if len(cells) > 2 else ""
        if requirement_id in RESERVED:
            if "NO SOURCE" not in line:
                errors.append(f"FR-{requirement_id}: reserved row must say NO SOURCE")
            continue
        if not anchor:
            errors.append(f"FR-{requirement_id}: missing exact PRODUCT_REQUIREMENTS.md line anchor")
            continue
        line_number = int(anchor.group(1))
        if not 1 <= line_number <= len(prd_lines):
            errors.append(f"FR-{requirement_id}: PRD line anchor {line_number} is out of range")
            continue
        if f"FR-{requirement_id}" not in prd_lines[line_number - 1]:
            errors.append(f"FR-{requirement_id}: anchor L{line_number} does not contain that requirement")
        source_refs.setdefault(requirement_id, []).append((context, line_number))

    for requirement_id in sorted(expected_ids):
        if requirement_id not in source_refs:
            errors.append(f"FR-{requirement_id}: no source-line mapping")
    for requirement_id in sorted(DUPLICATED_CONTEXT_IDS):
        contexts = [context for context, _ in source_refs.get(requirement_id, [])]
        if not any("ADR-0023" in context for context in contexts):
            errors.append(f"FR-{requirement_id}: missing ADR-0023 source context")
        if not any("ADR-0025" in context for context in contexts):
            errors.append(f"FR-{requirement_id}: missing ADR-0025 source context")

    # Verify each non-reserved FR has a crosswalk row and non-empty dispositions.
    crosswalk = section(matrix, CROSSWALK_HEADING)
    row_ids: set[str] = set()
    for line in crosswalk.splitlines():
        if not line.startswith("| FR-"):
            continue
        cells = line.split("|", 4)
        match = re.search(r"FR-(\d{2})", cells[1] if len(cells) > 1 else "")
        if not match:
            continue
        requirement_id = match.group(1)
        row_ids.add(requirement_id)
        if len(cells) < 5:
            errors.append(f"FR-{requirement_id}: malformed crosswalk row")
            continue
        positive = cells[2].strip()
        negative = cells[3].strip()
        if not positive:
            errors.append(f"FR-{requirement_id}: positive/implementation column is empty")
        if not negative:
            errors.append(f"FR-{requirement_id}: negative/fail-closed column is empty")
        if requirement_id in RESERVED and ("Reserved identifier" not in positive or "N/A" not in negative):
            errors.append(f"FR-{requirement_id}: reserved gap must remain explicit")
    for requirement_id in sorted(expected_ids | RESERVED):
        if requirement_id not in row_ids:
            errors.append(f"FR-{requirement_id}: missing crosswalk row")

    # Resolve every test function name cited anywhere in the matrix against actual Python ASTs.
    defined_tests: set[str] = set()
    for path in sorted(TESTS_DIR.rglob("*.py")):
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        except (SyntaxError, UnicodeDecodeError) as exc:
            errors.append(f"{path.relative_to(ROOT)}: test source cannot be parsed: {exc}")
            continue
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test_"):
                defined_tests.add(node.name)
    cited_tests: set[str] = set()
    for code_span in re.findall(r"`([^`]+)`", matrix):
        exact = re.fullmatch(r"(test_[A-Za-z0-9_]+)", code_span)
        qualified = re.search(r"::(test_[A-Za-z0-9_]+)$", code_span)
        if exact:
            cited_tests.add(exact.group(1))
        elif qualified:
            cited_tests.add(qualified.group(1))
    missing_tests = sorted(cited_tests - defined_tests)
    for name in missing_tests:
        errors.append(f"matrix cites undefined test function: {name}")

    if errors:
        fail(errors)
    print(
        "Traceability validation passed: "
        f"{len(expected_ids)} normative FR IDs, "
        f"{len(defined_ids)} source requirement identifiers including duplicates, "
        f"{len(row_ids)} crosswalk rows, "
        f"{len(cited_tests)} cited test names resolved."
    )


if __name__ == "__main__":
    main()
