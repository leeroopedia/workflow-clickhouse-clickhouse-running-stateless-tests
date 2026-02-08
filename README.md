# ClickHouse Stateless Test Workflow

> Build ClickHouse from source, start a local server, and run stateless functional tests to validate query correctness.

## Overview

### What is this?

This workflow automates the standard developer testing loop for [ClickHouse](https://github.com/ClickHouse/ClickHouse), the open-source columnar database. It takes you from a compiled binary to validated test results in a single command, orchestrating the build, server startup, test execution, result analysis, and server shutdown.

### Why use this?

ClickHouse has thousands of stateless tests in `tests/queries/0_stateless/` that validate SQL query behavior and correctness. Running these tests manually requires multiple terminal sessions, environment variable setup, and careful process management. This workflow handles all of that — you point it at the ClickHouse source tree and it does the rest.

### When to use this?

Use this workflow when you:
- Modify ClickHouse source code and need to verify nothing is broken
- Develop new features and want to run targeted tests
- Need to validate a build under different sanitizer configurations (ASan, TSan, UBSan)
- Want to update `.reference` files after intentional output changes

**Example use cases:**
- Run a single test after changing a SQL function: `python scripts/run_tests_only.py --source-dir ~/ClickHouse 00001_select_1`
- Run the full workflow end-to-end: `python scripts/run_workflow.py --source-dir ~/ClickHouse`
- Update reference files after an intentional change: `python scripts/run_tests_only.py --source-dir ~/ClickHouse --record 00050_test_name`

---

## Quick Start

### Prerequisites

- **ClickHouse source tree** — cloned with submodules initialized
- **Build toolchain** — CMake >= 3.25, Clang, Ninja
- **Python 3.10+**
- **PyYAML** (for configuration loading)

### Installation

```bash
git clone https://github.com/leeroopedia/workflow-clickhouse-clickhouse-running-stateless-tests.git
cd workflow-clickhouse-clickhouse-running-stateless-tests
pip install -r requirements.txt
```

### Basic Usage

**Full workflow** (build + server + tests + analysis):
```bash
python scripts/run_workflow.py --source-dir /path/to/ClickHouse
```

**Tests only** (server already running):
```bash
python scripts/run_tests_only.py --source-dir /path/to/ClickHouse 00001_select_1
```

**Server management:**
```bash
python scripts/manage_server.py start --source-dir /path/to/ClickHouse --foreground
python scripts/manage_server.py status
python scripts/manage_server.py stop
```

---

## Project Structure

```
workflow-clickhouse-clickhouse-running-stateless-tests/
├── README.md
├── requirements.txt
├── .gitignore
├── config/
│   └── default.yaml              # Workflow configuration (ports, timeouts, flags)
├── src/
│   ├── __init__.py
│   ├── config_loader.py           # YAML config loading with defaults
│   ├── build/
│   │   ├── __init__.py
│   │   └── compiler.py            # CMake configuration and Ninja compilation
│   ├── server/
│   │   ├── __init__.py
│   │   └── manager.py             # Server start, readiness check, stop
│   ├── testing/
│   │   ├── __init__.py
│   │   └── runner.py              # clickhouse-test invocation
│   └── analysis/
│       ├── __init__.py
│       └── results.py             # Output parsing, blacklists, reports
├── scripts/
│   ├── run_workflow.py            # Full 5-step workflow orchestrator
│   ├── run_tests_only.py          # Run tests against existing server
│   └── manage_server.py           # Start/stop/status for the server
└── tests/
    ├── test_results_parser.py     # Unit tests for result analysis
    ├── test_runner_command.py      # Unit tests for command building
    └── sample_tests/              # Example test + reference file pairs
        ├── 00001_select_1.sql
        ├── 00001_select_1.reference
        ├── 00002_system_numbers.sql
        └── 00002_system_numbers.reference
```

**Why this structure?** This is an evaluation/testing workflow, so the code is organized by the five workflow stages: build, server management, test execution, and result analysis. Each stage is a separate module under `src/`, with `scripts/` providing user-facing entry points that compose these modules. The `config/` directory holds YAML-based configuration so build types, ports, and test flags can be adjusted without editing code.

---

## Configuration

All settings live in `config/default.yaml`. Override them via command-line flags or by providing a custom YAML file with `--config`.

### Key Parameters

| Parameter | Description | Default |
|-----------|-------------|---------|
| `build.build_type` | CMake build type | `RelWithDebInfo` |
| `build.sanitizer` | Sanitizer to enable (`none`, `address`, `thread`, `undefined`, `memory`) | `none` |
| `server.tcp_port` | ClickHouse TCP native protocol port | `9000` |
| `server.http_port` | ClickHouse HTTP interface port | `8123` |
| `server.startup_timeout` | Max seconds to wait for server readiness | `60` |
| `testing.timeout` | Per-test timeout in seconds | `180` |
| `testing.no_random_settings` | Disable settings randomization | `false` |
| `testing.record` | Auto-update `.reference` files on mismatch | `false` |
| `testing.max_retries` | Retry count for transient failures | `3` |
| `analysis.output_format` | Results format: `text` or `json` | `text` |

---

## Detailed Usage

### Step-by-Step Guide

The workflow follows five sequential steps:

1. **Build ClickHouse** — Runs `cmake` to configure, then `ninja clickhouse` to compile. Produces the `clickhouse` binary in the build directory.

2. **Start ClickHouse Server** — Launches `clickhouse server --config-file programs/server/config.xml` as a background process, then polls with `clickhouse client -q "SELECT 1"` until the server is ready.

3. **Execute Stateless Tests** — Runs `clickhouse-test` with the correct `CLICKHOUSE_PORT_TCP` and `CLICKHOUSE_PORT_HTTP` environment variables. Each test file (`.sql`, `.sh`, `.py`, or `.expect`) is executed against the server and its stdout is compared to the corresponding `.reference` file.

4. **Analyze Test Results** — Parses the test runner output to produce a structured summary showing pass/fail counts, failed test names, and blacklisted-but-passing tests.

5. **Stop the Server** — Sends SIGTERM to the server process, with a SIGKILL fallback if it doesn't exit within the timeout.

### Advanced Options

**Skip the build** (use an existing binary):
```bash
python scripts/run_workflow.py --source-dir ~/ClickHouse --skip-build
```

**Skip server management** (connect to an already-running server):
```bash
python scripts/run_workflow.py --source-dir ~/ClickHouse --skip-build --skip-server
```

**Use a different build directory:**
```bash
python scripts/run_workflow.py --source-dir ~/ClickHouse --build-dir build_asan
```

**Output results as JSON:**
```bash
python scripts/run_workflow.py --source-dir ~/ClickHouse --skip-build --output-format json
```

**Write results to a file:**
```bash
python scripts/run_workflow.py --source-dir ~/ClickHouse --results-file results.txt
```

### Test File Conventions

ClickHouse stateless tests follow these conventions:
- **Extensions**: `.sql` (SQL query), `.sql.j2` (Jinja2 template), `.sh` (shell script), `.py` (Python), `.expect` (expect script)
- **Reference files**: `.reference` contains expected stdout output
- **Tags**: First-line comment `-- Tags: no-parallel, no-fasttest` controls execution
- **Database names**: The runner creates a random temp database; names are normalized to `default` before comparison with `.reference`

---

## Development

### Running Tests

```bash
pip install -r requirements.txt
pytest tests/
```

### Code Style

The project uses standard Python conventions with type hints on all function signatures.

---

## References

- [ClickHouse Repository](https://github.com/ClickHouse/ClickHouse)
- [ClickHouse Testing Guide](https://clickhouse.com/docs/development/tests)
- [ClickHouse Build Instructions](https://clickhouse.com/docs/development/build)

---

## License

This workflow is provided as a reference implementation. See the [ClickHouse repository](https://github.com/ClickHouse/ClickHouse) for the upstream project's license (Apache 2.0).
