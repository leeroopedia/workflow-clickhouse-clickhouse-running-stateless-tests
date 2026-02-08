"""
Configuration loading from YAML files.

Provides a simple config loader that merges YAML config with
command-line overrides for the workflow.
"""

import logging
from pathlib import Path
from typing import Any, Dict

logger = logging.getLogger(__name__)

try:
    import yaml
    HAS_YAML = True
except ImportError:
    HAS_YAML = False


# Default configuration values (used when no YAML file is provided)
DEFAULTS: Dict[str, Dict[str, Any]] = {
    "build": {
        "source_dir": ".",
        "build_dir": "build",
        "build_type": "RelWithDebInfo",
        "cmake_flags": [],
        "sanitizer": "none",
    },
    "server": {
        "config_file": "programs/server/config.xml",
        "tcp_port": 9000,
        "http_port": 8123,
        "startup_timeout": 60,
        "poll_interval": 0.5,
    },
    "testing": {
        "test_dir": "tests/queries/0_stateless",
        "test_runner": "tests/clickhouse-test",
        "test_patterns": [],
        "jobs": 0,
        "timeout": 180,
        "no_random_settings": False,
        "no_random_merge_tree_settings": False,
        "record": False,
        "max_retries": 3,
    },
    "analysis": {
        "show_diff": True,
        "output_format": "text",
        "results_file": "",
    },
}


def load_config(config_path: Path) -> Dict[str, Dict[str, Any]]:
    """Load configuration from a YAML file, merged with defaults.

    Args:
        config_path: Path to the YAML configuration file.

    Returns:
        Nested dict with sections: build, server, testing, analysis.
    """
    config = _deep_copy_defaults()

    if not config_path.exists():
        logger.warning("Config file not found: %s; using defaults", config_path)
        return config

    if not HAS_YAML:
        logger.warning(
            "PyYAML not installed; cannot read %s. Using defaults.", config_path
        )
        return config

    with open(config_path) as f:
        user_config = yaml.safe_load(f) or {}

    for section, values in user_config.items():
        if section in config and isinstance(values, dict):
            config[section].update(values)
        else:
            config[section] = values

    logger.info("Loaded configuration from %s", config_path)
    return config


def _deep_copy_defaults() -> Dict[str, Dict[str, Any]]:
    """Create a deep copy of the default configuration."""
    return {
        section: dict(values) for section, values in DEFAULTS.items()
    }
