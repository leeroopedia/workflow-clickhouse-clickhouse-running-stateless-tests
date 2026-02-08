#!/usr/bin/env python3
"""
Run stateless tests against an already-running ClickHouse server.

This is a convenience script for the common case where you already
have a server running and just want to execute tests.

Usage:
    python scripts/run_tests_only.py --source-dir /path/to/ClickHouse 00001_select_1
    python scripts/run_tests_only.py --source-dir . --no-random-settings 00050_some_test
    python scripts/run_tests_only.py --source-dir . --record 00001_select_1
    python scripts/run_tests_only.py --help
"""

import argparse
import logging
import sys
from pathlib import Path

_project_root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_project_root))

from src.testing.runner import run_tests
from src.analysis.results import format_summary_text, parse_test_output

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--source-dir",
        type=Path,
        required=True,
        help="Path to the ClickHouse source tree",
    )
    parser.add_argument(
        "test_patterns",
        nargs="*",
        help="Test name patterns (regex) to run",
    )
    parser.add_argument(
        "--tcp-port", type=int, default=9000,
        help="ClickHouse TCP port (default: 9000)",
    )
    parser.add_argument(
        "--http-port", type=int, default=8123,
        help="ClickHouse HTTP port (default: 8123)",
    )
    parser.add_argument(
        "--no-random-settings", action="store_true",
        help="Disable settings randomization",
    )
    parser.add_argument(
        "--no-random-merge-tree-settings", action="store_true",
        help="Disable MergeTree settings randomization",
    )
    parser.add_argument(
        "--record", action="store_true",
        help="Update .reference files on mismatch",
    )
    parser.add_argument(
        "-j", "--jobs", type=int, default=0,
        help="Parallel jobs (0 = auto)",
    )

    args = parser.parse_args()
    source_dir = args.source_dir.resolve()
    test_runner = source_dir / "tests" / "clickhouse-test"

    if not test_runner.exists():
        logger.error("Test runner not found: %s", test_runner)
        return 1

    result = run_tests(
        test_runner=test_runner,
        tcp_port=args.tcp_port,
        http_port=args.http_port,
        test_patterns=args.test_patterns or None,
        no_random_settings=args.no_random_settings,
        no_random_merge_tree_settings=args.no_random_merge_tree_settings,
        record=args.record,
        jobs=args.jobs,
    )

    if result.stdout:
        print(result.stdout)
    if result.stderr:
        print(result.stderr, file=sys.stderr)

    summary = parse_test_output(result.stdout)
    print(format_summary_text(summary))

    return 0 if summary.success else 1


if __name__ == "__main__":
    sys.exit(main())
