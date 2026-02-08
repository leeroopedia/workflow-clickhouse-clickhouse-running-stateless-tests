"""Tests for the results parser and analysis module."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.analysis.results import (
    TestStatus,
    TestSummary,
    format_summary_json,
    format_summary_text,
    load_blacklist,
    parse_test_output,
)


def test_parse_empty_output():
    summary = parse_test_output("")
    assert summary.total == 0
    assert summary.success is True


def test_parse_passing_tests():
    output = (
        "OK    00001_select_1 [  0.12 sec]\n"
        "OK    00002_system_numbers [  0.34 sec]\n"
    )
    summary = parse_test_output(output)
    assert summary.total == 2
    assert summary.passed == 2
    assert summary.failed == 0
    assert summary.success is True


def test_parse_mixed_results():
    output = (
        "OK       00001_select_1 [  0.12 sec]\n"
        "FAIL     00050_broken_test [  1.45 sec]\n"
        "SKIPPED  00100_skipped_test [  0.00 sec]\n"
    )
    summary = parse_test_output(output)
    assert summary.total == 3
    assert summary.passed == 1
    assert summary.failed == 1
    assert summary.skipped == 1
    assert summary.success is False


def test_parse_not_failed():
    output = "NOT_FAILED  00200_blacklisted_test [  0.50 sec]\n"
    summary = parse_test_output(output)
    assert summary.total == 1
    assert summary.not_failed == 1


def test_format_text_includes_failures():
    output = "FAIL  broken_test [  2.00 sec]\n"
    summary = parse_test_output(output)
    text = format_summary_text(summary)
    assert "FAIL" in text
    assert "broken_test" in text


def test_format_json_roundtrip():
    output = "OK  test_a [  0.10 sec]\n"
    summary = parse_test_output(output)
    json_str = format_summary_json(summary)
    import json
    data = json.loads(json_str)
    assert data["total"] == 1
    assert data["success"] is True
    assert data["results"][0]["name"] == "test_a"


def test_load_blacklist_nonexistent(tmp_path):
    entries = load_blacklist(tmp_path / "missing.txt")
    assert entries == []


def test_load_blacklist(tmp_path):
    bl = tmp_path / "blacklist.txt"
    bl.write_text("# comment\ntest_one  some reason\ntest_two\n\n")
    entries = load_blacklist(bl)
    assert entries == ["test_one", "test_two"]
