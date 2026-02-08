"""
Test result parsing and analysis.

Parses output from clickhouse-test to extract per-test pass/fail
status, handles blacklist logic, and generates summary reports.
"""

import json
import logging
import re
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)


class TestStatus(Enum):
    """Possible outcomes for a single test."""
    OK = "OK"
    FAIL = "FAIL"
    SKIPPED = "SKIPPED"
    UNKNOWN = "UNKNOWN"
    NOT_FAILED = "NOT_FAILED"


@dataclass
class TestResult:
    """Result of a single test execution."""
    name: str
    status: TestStatus
    duration_seconds: float = 0.0
    message: str = ""
    retries: int = 0


@dataclass
class TestSummary:
    """Aggregated test results."""
    total: int = 0
    passed: int = 0
    failed: int = 0
    skipped: int = 0
    not_failed: int = 0
    unknown: int = 0
    results: List[TestResult] = field(default_factory=list)

    @property
    def success(self) -> bool:
        """True if no tests failed."""
        return self.failed == 0


_RESULT_PATTERN = re.compile(
    r"^(OK|FAIL|SKIPPED|UNKNOWN|NOT_FAILED)\s+"
    r"(\S+)\s+"
    r"\[.*?(?:(\d+(?:\.\d+)?)\s*sec)?\]",
)


def parse_test_output(output: str) -> TestSummary:
    """Parse clickhouse-test stdout into a structured summary.

    The test runner outputs lines like:
        OK    00001_select_1 [  0.12 sec]
        FAIL  00050_some_test [  1.45 sec]

    Args:
        output: Raw stdout from clickhouse-test.

    Returns:
        Aggregated TestSummary with per-test results.
    """
    summary = TestSummary()

    for line in output.splitlines():
        line = line.strip()
        match = _RESULT_PATTERN.match(line)
        if not match:
            continue

        status_str, name, duration_str = match.groups()
        status = TestStatus(status_str)
        duration = float(duration_str) if duration_str else 0.0

        result = TestResult(name=name, status=status, duration_seconds=duration)
        summary.results.append(result)
        summary.total += 1

        if status == TestStatus.OK:
            summary.passed += 1
        elif status == TestStatus.FAIL:
            summary.failed += 1
        elif status == TestStatus.SKIPPED:
            summary.skipped += 1
        elif status == TestStatus.NOT_FAILED:
            summary.not_failed += 1
        else:
            summary.unknown += 1

    return summary


def load_blacklist(path: Path) -> List[str]:
    """Load a test blacklist file.

    Blacklist files contain one test name per line, with optional
    comments (lines starting with #) and blank lines.

    Args:
        path: Path to the blacklist file.

    Returns:
        List of blacklisted test names.
    """
    if not path.exists():
        logger.debug("Blacklist file not found: %s", path)
        return []

    entries = []
    for line in path.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            # Take only the test name (first whitespace-delimited token)
            name = line.split()[0]
            entries.append(name)

    logger.info("Loaded %d entries from blacklist %s", len(entries), path.name)
    return entries


def format_summary_text(summary: TestSummary) -> str:
    """Format test summary as human-readable text.

    Args:
        summary: Aggregated test results.

    Returns:
        Formatted multi-line string.
    """
    lines = [
        "=" * 60,
        "TEST RESULTS SUMMARY",
        "=" * 60,
        f"Total:      {summary.total}",
        f"Passed:     {summary.passed}",
        f"Failed:     {summary.failed}",
        f"Skipped:    {summary.skipped}",
        f"Not-Failed: {summary.not_failed}",
        f"Unknown:    {summary.unknown}",
        "-" * 60,
        f"Status:     {'PASS' if summary.success else 'FAIL'}",
        "=" * 60,
    ]

    if summary.failed > 0:
        lines.append("")
        lines.append("FAILED TESTS:")
        for r in summary.results:
            if r.status == TestStatus.FAIL:
                lines.append(f"  - {r.name} ({r.duration_seconds:.2f}s)")

    if summary.not_failed > 0:
        lines.append("")
        lines.append("NOT-FAILED (blacklisted but passing; consider removing from blacklist):")
        for r in summary.results:
            if r.status == TestStatus.NOT_FAILED:
                lines.append(f"  - {r.name}")

    return "\n".join(lines)


def format_summary_json(summary: TestSummary) -> str:
    """Format test summary as JSON.

    Args:
        summary: Aggregated test results.

    Returns:
        JSON string.
    """
    data = {
        "total": summary.total,
        "passed": summary.passed,
        "failed": summary.failed,
        "skipped": summary.skipped,
        "not_failed": summary.not_failed,
        "unknown": summary.unknown,
        "success": summary.success,
        "results": [
            {
                "name": r.name,
                "status": r.status.value,
                "duration_seconds": r.duration_seconds,
            }
            for r in summary.results
        ],
    }
    return json.dumps(data, indent=2)
