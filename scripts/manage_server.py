#!/usr/bin/env python3
"""
Start or stop a local ClickHouse server for testing.

Usage:
    python scripts/manage_server.py start --source-dir /path/to/ClickHouse
    python scripts/manage_server.py stop --source-dir /path/to/ClickHouse
    python scripts/manage_server.py status
    python scripts/manage_server.py --help
"""

import argparse
import logging
import subprocess
import sys
from pathlib import Path

_project_root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_project_root))

from src.build.compiler import get_binary_path
from src.server.manager import ServerManager

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)


def cmd_start(args: argparse.Namespace) -> int:
    source_dir = args.source_dir.resolve()
    try:
        binary = get_binary_path(source_dir, args.build_dir)
    except FileNotFoundError as e:
        logger.error("%s", e)
        return 1

    config_file = source_dir / "programs" / "server" / "config.xml"
    server = ServerManager(
        binary_path=binary,
        config_file=config_file,
        tcp_port=args.tcp_port,
        http_port=args.http_port,
    )

    try:
        server.start()
        server.wait_for_ready(timeout=args.timeout)
        logger.info(
            "Server is running (PID %d, TCP=%d, HTTP=%d)",
            server._process.pid, args.tcp_port, args.http_port,
        )
        if args.foreground:
            logger.info("Press Ctrl+C to stop")
            try:
                server._process.wait()
            except KeyboardInterrupt:
                logger.info("Caught interrupt, stopping server...")
                server.stop()
        return 0
    except Exception as e:
        logger.error("Failed to start server: %s", e)
        server.stop()
        return 1


def cmd_stop(args: argparse.Namespace) -> int:
    manager = ServerManager(
        binary_path=Path("/unused"),
        config_file=Path("/unused"),
    )
    manager.stop_by_pgrep()
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    try:
        result = subprocess.run(
            ["pgrep", "-fa", "clickhouse server"],
            capture_output=True,
            text=True,
        )
        if result.returncode == 0 and result.stdout.strip():
            print("ClickHouse server processes:")
            print(result.stdout.strip())
            return 0
        else:
            print("No ClickHouse server processes found")
            return 1
    except FileNotFoundError:
        logger.error("pgrep not found")
        return 1


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    # start
    p_start = subparsers.add_parser("start", help="Start the ClickHouse server")
    p_start.add_argument("--source-dir", type=Path, required=True)
    p_start.add_argument("--build-dir", type=str, default="build")
    p_start.add_argument("--tcp-port", type=int, default=9000)
    p_start.add_argument("--http-port", type=int, default=8123)
    p_start.add_argument("--timeout", type=float, default=60)
    p_start.add_argument("--foreground", action="store_true",
                         help="Wait for server (Ctrl+C to stop)")
    p_start.set_defaults(func=cmd_start)

    # stop
    p_stop = subparsers.add_parser("stop", help="Stop all ClickHouse server processes")
    p_stop.set_defaults(func=cmd_stop)

    # status
    p_status = subparsers.add_parser("status", help="Show running ClickHouse servers")
    p_status.set_defaults(func=cmd_status)

    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
