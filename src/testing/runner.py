"""
Stateless test execution via the clickhouse-test runner.

Wraps the clickhouse-test Python script to execute tests from
tests/queries/0_stateless/ against a running ClickHouse server.
"""

import logging
import os
import subprocess
from pathlib import Path
from typing import List, Optional

logger = logging.getLogger(__name__)


def build_test_command(
    test_runner: Path,
    test_patterns: Optional[List[str]] = None,
    no_random_settings: bool = False,
    no_random_merge_tree_settings: bool = False,
    record: bool = False,
    jobs: int = 0,
    timeout: int = 180,
    extra_args: Optional[List[str]] = None,
) -> List[str]:
    """Construct the clickhouse-test command line.

    Args:
        test_runner: Path to the clickhouse-test script.
        test_patterns: Test name patterns to run (regex). Empty = all.
        no_random_settings: Disable randomized settings.
        no_random_merge_tree_settings: Disable MergeTree settings randomization.
        record: Update .reference files on mismatch.
        jobs: Parallel job count (0 = auto).
        timeout: Per-test timeout in seconds.
        extra_args: Additional command-line arguments.

    Returns:
        Command as a list of strings.
    """
    cmd = [str(test_runner)]

    if test_patterns:
        cmd.extend(test_patterns)

    if no_random_settings:
        cmd.append("--no-random-settings")
    if no_random_merge_tree_settings:
        cmd.append("--no-random-merge-tree-settings")
    if record:
        cmd.append("--record")
    if jobs > 0:
        cmd.extend(["-j", str(jobs)])
    if timeout != 180:
        cmd.extend(["--timeout", str(timeout)])

    if extra_args:
        cmd.extend(extra_args)

    return cmd


def run_tests(
    test_runner: Path,
    tcp_port: int = 9000,
    http_port: int = 8123,
    test_patterns: Optional[List[str]] = None,
    no_random_settings: bool = False,
    no_random_merge_tree_settings: bool = False,
    record: bool = False,
    jobs: int = 0,
    timeout: int = 180,
    extra_args: Optional[List[str]] = None,
) -> subprocess.CompletedProcess:
    """Execute stateless tests against a running ClickHouse server.

    Sets the required port environment variables and invokes
    clickhouse-test with the specified options.

    Args:
        test_runner: Path to the clickhouse-test script.
        tcp_port: ClickHouse TCP native port.
        http_port: ClickHouse HTTP interface port.
        test_patterns: Test name patterns (regex).
        no_random_settings: Disable settings randomization.
        no_random_merge_tree_settings: Disable MergeTree randomization.
        record: Auto-update .reference files.
        jobs: Parallel job count.
        timeout: Per-test timeout in seconds.
        extra_args: Additional arguments passed through.

    Returns:
        CompletedProcess with stdout/stderr and return code.
    """
    cmd = build_test_command(
        test_runner=test_runner,
        test_patterns=test_patterns,
        no_random_settings=no_random_settings,
        no_random_merge_tree_settings=no_random_merge_tree_settings,
        record=record,
        jobs=jobs,
        timeout=timeout,
        extra_args=extra_args,
    )

    env = os.environ.copy()
    env["CLICKHOUSE_PORT_TCP"] = str(tcp_port)
    env["CLICKHOUSE_PORT_HTTP"] = str(http_port)

    logger.info("Running tests: %s", " ".join(cmd))
    logger.info(
        "Environment: CLICKHOUSE_PORT_TCP=%d CLICKHOUSE_PORT_HTTP=%d",
        tcp_port, http_port,
    )

    result = subprocess.run(
        cmd,
        env=env,
        capture_output=True,
        text=True,
    )

    logger.info("Test runner exited with code %d", result.returncode)
    return result
