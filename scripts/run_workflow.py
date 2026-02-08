#!/usr/bin/env python3
"""
Run the full ClickHouse stateless test workflow.

Orchestrates all five steps: build, start server, run tests,
analyze results, and stop server.

Usage:
    python scripts/run_workflow.py --source-dir /path/to/ClickHouse
    python scripts/run_workflow.py --source-dir . --config config/default.yaml
    python scripts/run_workflow.py --source-dir . --skip-build --test 00001_select_1
    python scripts/run_workflow.py --help
"""

import argparse
import logging
import sys
from pathlib import Path

# Add project root to path so src/ is importable
_project_root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_project_root))

from src.build.compiler import compile_clickhouse, configure_build, get_binary_path
from src.server.manager import ServerManager
from src.testing.runner import run_tests
from src.analysis.results import (
    format_summary_json,
    format_summary_text,
    parse_test_output,
)
from src.config_loader import load_config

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
        "--config",
        type=Path,
        default=_project_root / "config" / "default.yaml",
        help="Path to workflow configuration YAML",
    )
    parser.add_argument(
        "--build-dir",
        type=str,
        default=None,
        help="Build directory name (overrides config)",
    )
    parser.add_argument(
        "--skip-build",
        action="store_true",
        help="Skip the build step (use existing binary)",
    )
    parser.add_argument(
        "--skip-server",
        action="store_true",
        help="Skip starting/stopping server (assume already running)",
    )
    parser.add_argument(
        "--test",
        nargs="*",
        default=None,
        help="Test name patterns to run (overrides config)",
    )
    parser.add_argument(
        "--record",
        action="store_true",
        help="Auto-update .reference files on mismatch",
    )
    parser.add_argument(
        "--no-random-settings",
        action="store_true",
        help="Disable settings randomization",
    )
    parser.add_argument(
        "--output-format",
        choices=["text", "json"],
        default=None,
        help="Results output format (overrides config)",
    )
    parser.add_argument(
        "--results-file",
        type=Path,
        default=None,
        help="Write results summary to this file",
    )

    args = parser.parse_args()
    cfg = load_config(args.config)

    source_dir = args.source_dir.resolve()
    build_dir_name = args.build_dir or cfg["build"]["build_dir"]
    build_dir = source_dir / build_dir_name

    # --- Step 1: Build ---
    if not args.skip_build:
        logger.info("=" * 60)
        logger.info("STEP 1: Building ClickHouse")
        logger.info("=" * 60)
        try:
            configure_build(
                source_dir=source_dir,
                build_dir=build_dir,
                build_type=cfg["build"]["build_type"],
                sanitizer=cfg["build"]["sanitizer"],
                cmake_flags=cfg["build"].get("cmake_flags"),
            )
            binary_path = compile_clickhouse(build_dir)
        except Exception as e:
            logger.error("Build failed: %s", e)
            return 1
    else:
        logger.info("Skipping build step")
        try:
            binary_path = get_binary_path(source_dir, build_dir_name)
        except FileNotFoundError as e:
            logger.error("%s", e)
            return 1

    # --- Step 2: Start Server ---
    server = None
    if not args.skip_server:
        logger.info("=" * 60)
        logger.info("STEP 2: Starting ClickHouse Server")
        logger.info("=" * 60)
        config_file = source_dir / cfg["server"]["config_file"]
        server = ServerManager(
            binary_path=binary_path,
            config_file=config_file,
            tcp_port=cfg["server"]["tcp_port"],
            http_port=cfg["server"]["http_port"],
        )
        try:
            server.start()
            server.wait_for_ready(
                timeout=cfg["server"]["startup_timeout"],
                poll_interval=cfg["server"]["poll_interval"],
            )
        except Exception as e:
            logger.error("Server startup failed: %s", e)
            if server:
                server.stop()
            return 1
    else:
        logger.info("Skipping server start (assuming already running)")

    # --- Step 3: Execute Tests ---
    logger.info("=" * 60)
    logger.info("STEP 3: Executing Stateless Tests")
    logger.info("=" * 60)
    try:
        test_runner = source_dir / cfg["testing"]["test_runner"]
        test_patterns = args.test if args.test is not None else cfg["testing"]["test_patterns"]

        result = run_tests(
            test_runner=test_runner,
            tcp_port=cfg["server"]["tcp_port"],
            http_port=cfg["server"]["http_port"],
            test_patterns=test_patterns or None,
            no_random_settings=args.no_random_settings or cfg["testing"]["no_random_settings"],
            no_random_merge_tree_settings=cfg["testing"]["no_random_merge_tree_settings"],
            record=args.record or cfg["testing"]["record"],
            jobs=cfg["testing"]["jobs"],
            timeout=cfg["testing"]["timeout"],
        )

        # Print raw test output
        if result.stdout:
            print(result.stdout)
        if result.stderr:
            print(result.stderr, file=sys.stderr)

    except Exception as e:
        logger.error("Test execution failed: %s", e)
        if server:
            server.stop()
        return 1

    # --- Step 4: Analyze Results ---
    logger.info("=" * 60)
    logger.info("STEP 4: Analyzing Test Results")
    logger.info("=" * 60)

    summary = parse_test_output(result.stdout)
    output_format = args.output_format or cfg["analysis"]["output_format"]

    if output_format == "json":
        report = format_summary_json(summary)
    else:
        report = format_summary_text(summary)

    print(report)

    results_file = args.results_file or cfg["analysis"].get("results_file")
    if results_file:
        results_path = Path(results_file)
        results_path.write_text(report)
        logger.info("Results written to %s", results_path)

    # --- Step 5: Stop Server ---
    if server:
        logger.info("=" * 60)
        logger.info("STEP 5: Stopping ClickHouse Server")
        logger.info("=" * 60)
        server.stop()

    return 0 if summary.success else 1


if __name__ == "__main__":
    sys.exit(main())
