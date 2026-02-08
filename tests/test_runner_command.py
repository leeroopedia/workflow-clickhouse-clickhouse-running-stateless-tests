"""Tests for the test runner command builder."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.testing.runner import build_test_command


def test_basic_command():
    cmd = build_test_command(Path("/tests/clickhouse-test"))
    assert cmd == ["/tests/clickhouse-test"]


def test_command_with_patterns():
    cmd = build_test_command(
        Path("/tests/clickhouse-test"),
        test_patterns=["00001_select_1", "00002_system"],
    )
    assert "00001_select_1" in cmd
    assert "00002_system" in cmd


def test_command_with_flags():
    cmd = build_test_command(
        Path("/tests/clickhouse-test"),
        no_random_settings=True,
        no_random_merge_tree_settings=True,
        record=True,
    )
    assert "--no-random-settings" in cmd
    assert "--no-random-merge-tree-settings" in cmd
    assert "--record" in cmd


def test_command_with_jobs():
    cmd = build_test_command(
        Path("/tests/clickhouse-test"),
        jobs=4,
    )
    assert "-j" in cmd
    assert "4" in cmd


def test_command_with_timeout():
    cmd = build_test_command(
        Path("/tests/clickhouse-test"),
        timeout=300,
    )
    assert "--timeout" in cmd
    assert "300" in cmd


def test_default_timeout_not_included():
    cmd = build_test_command(
        Path("/tests/clickhouse-test"),
        timeout=180,
    )
    assert "--timeout" not in cmd
