"""
ClickHouse server lifecycle management.

Handles starting, health-checking, and stopping a local ClickHouse
server instance for development testing.
"""

import logging
import signal
import subprocess
import time
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)


class ServerManager:
    """Manages a local ClickHouse server process.

    Args:
        binary_path: Path to the clickhouse binary.
        config_file: Path to the server config.xml.
        tcp_port: TCP native protocol port.
        http_port: HTTP interface port.
    """

    def __init__(
        self,
        binary_path: Path,
        config_file: Path,
        tcp_port: int = 9000,
        http_port: int = 8123,
    ) -> None:
        self.binary_path = binary_path
        self.config_file = config_file
        self.tcp_port = tcp_port
        self.http_port = http_port
        self._process: Optional[subprocess.Popen] = None

    @property
    def is_running(self) -> bool:
        """Check if the server process is still alive."""
        if self._process is None:
            return False
        return self._process.poll() is None

    def start(self) -> None:
        """Start the ClickHouse server as a background process.

        Raises:
            RuntimeError: If the server is already running.
            FileNotFoundError: If binary or config is missing.
        """
        if self.is_running:
            raise RuntimeError("Server is already running")

        if not self.binary_path.exists():
            raise FileNotFoundError(f"Binary not found: {self.binary_path}")
        if not self.config_file.exists():
            raise FileNotFoundError(f"Config not found: {self.config_file}")

        cmd = [
            str(self.binary_path),
            "server",
            "--config-file", str(self.config_file),
        ]

        logger.info("Starting ClickHouse server: %s", " ".join(cmd))
        self._process = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        logger.info("Server process started with PID %d", self._process.pid)

    def wait_for_ready(
        self,
        timeout: float = 60.0,
        poll_interval: float = 0.5,
    ) -> None:
        """Wait for the server to accept queries.

        Polls by running `clickhouse client -q "SELECT 1"` until it
        succeeds or the timeout expires.

        Args:
            timeout: Maximum seconds to wait.
            poll_interval: Seconds between readiness checks.

        Raises:
            TimeoutError: If the server does not become ready in time.
            RuntimeError: If the server process exits during startup.
        """
        logger.info(
            "Waiting for server readiness (timeout=%.1fs, port=%d)...",
            timeout, self.tcp_port,
        )

        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if not self.is_running:
                stderr = ""
                if self._process and self._process.stderr:
                    stderr = self._process.stderr.read().decode(errors="replace")
                raise RuntimeError(
                    f"Server process exited during startup "
                    f"(code={self._process.returncode}). "
                    f"Stderr: {stderr[:500]}"
                )

            try:
                result = subprocess.run(
                    [
                        str(self.binary_path), "client",
                        "--port", str(self.tcp_port),
                        "-q", "SELECT 1",
                    ],
                    capture_output=True,
                    text=True,
                    timeout=5,
                )
                if result.returncode == 0 and result.stdout.strip() == "1":
                    logger.info("Server is ready (TCP port %d)", self.tcp_port)
                    return
            except (subprocess.TimeoutExpired, OSError):
                pass

            time.sleep(poll_interval)

        raise TimeoutError(
            f"Server did not become ready within {timeout}s on port {self.tcp_port}"
        )

    def stop(self, timeout: float = 30.0) -> None:
        """Stop the ClickHouse server gracefully.

        Sends SIGTERM first, then SIGKILL if the process does not
        exit within the timeout.

        Args:
            timeout: Seconds to wait for graceful shutdown before SIGKILL.
        """
        if not self.is_running:
            logger.info("Server is not running; nothing to stop")
            return

        pid = self._process.pid
        logger.info("Stopping server (PID %d) with SIGTERM...", pid)

        try:
            self._process.send_signal(signal.SIGTERM)
            self._process.wait(timeout=timeout)
            logger.info("Server stopped gracefully")
        except subprocess.TimeoutExpired:
            logger.warning(
                "Server did not stop within %.1fs; sending SIGKILL", timeout
            )
            self._process.kill()
            self._process.wait(timeout=10)
            logger.info("Server killed")
        finally:
            self._process = None

    def stop_by_pgrep(self) -> None:
        """Stop any clickhouse server processes found via pgrep.

        Useful for cleaning up servers started outside this manager.
        """
        try:
            result = subprocess.run(
                ["pgrep", "-f", "clickhouse server"],
                capture_output=True,
                text=True,
            )
            if result.returncode != 0:
                logger.info("No clickhouse server processes found")
                return

            pids = result.stdout.strip().split("\n")
            for pid_str in pids:
                pid = int(pid_str.strip())
                logger.info("Sending SIGTERM to PID %d", pid)
                try:
                    import os
                    os.kill(pid, signal.SIGTERM)
                except ProcessLookupError:
                    logger.debug("PID %d already gone", pid)

        except FileNotFoundError:
            logger.warning("pgrep not found; cannot discover server processes")
