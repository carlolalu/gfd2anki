"""Helpers for loading step parameters from YAML configuration files."""

from __future__ import annotations

from collections.abc import Collection
from pathlib import Path
from typing import Any

import yaml


def load_yaml_config(
    config_path: Path,
    *,
    allowed_keys: Collection[str],
    required_keys: Collection[str],
    path_keys: Collection[str],
    int_keys: Collection[str],
    str_keys: Collection[str] = (),
) -> dict[str, Any]:
    """Load and validate step parameters from a YAML mapping.

    Relative paths under *path_keys* are resolved against the directory that
    contains *config_path*. Non-path values in *str_keys* must be non-empty
    strings. Optional keys set to ``null`` yield ``None``.
    """
    if not config_path.is_file():
        raise FileNotFoundError(f"Config file not found: {config_path}")

    try:
        data = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise ValueError(f"Invalid YAML in config file {config_path}: {exc}") from exc

    if not isinstance(data, dict) or not data:
        raise ValueError(
            "YAML config must be a non-empty mapping of parameter names to values: "
            f"{config_path}"
        )

    unknown_keys = set(data) - set(allowed_keys)
    if unknown_keys:
        unknown_list = ", ".join(sorted(str(key) for key in unknown_keys))
        raise ValueError(
            f"Unknown parameter key(s) in YAML config {config_path}: {unknown_list}. "
            f"Allowed keys: {', '.join(sorted(allowed_keys))}"
        )

    missing_keys = [
        key for key in required_keys if key not in data or data[key] is None
    ]
    if missing_keys:
        raise ValueError(
            f"Missing required parameter(s) in YAML config {config_path}: "
            f"{', '.join(sorted(missing_keys))}"
        )

    base_dir = config_path.resolve().parent
    resolved: dict[str, Any] = {}

    for key, value in data.items():
        if value is None:
            resolved[key] = None
            continue

        if key in path_keys:
            if not isinstance(value, str) or not value.strip():
                raise ValueError(
                    f"YAML config parameter {key!r} must be a non-empty string, "
                    f"got {value!r} ({type(value).__name__}): {config_path}"
                )
            path = Path(value)
            if not path.is_absolute():
                path = base_dir / path
            resolved[key] = path.resolve()
        elif key in int_keys:
            if not isinstance(value, int) or isinstance(value, bool):
                raise ValueError(
                    f"YAML config parameter {key!r} must be an integer, "
                    f"got {value!r} ({type(value).__name__}): {config_path}"
                )
            resolved[key] = value
        elif key in str_keys:
            if not isinstance(value, str) or not value.strip():
                raise ValueError(
                    f"YAML config parameter {key!r} must be a non-empty string, "
                    f"got {value!r} ({type(value).__name__}): {config_path}"
                )
            resolved[key] = value
        else:
            resolved[key] = value

    return resolved
