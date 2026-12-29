"""Unit tests for YAML config loading and mutual exclusivity in step 01."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from typing import Any

import pytest
import yaml

# Since the python file start with an integer, cannot be imported classically
SPEC = importlib.util.spec_from_file_location(
    "parse_json_entries",
    Path(__file__).resolve().parents[1] / "src" / "01_parse_json_entries.py",
)
assert SPEC is not None and SPEC.loader is not None
step01 = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(step01)

BASE_CONFIG: dict[str, Any] = {
    "input": "pdfs/dict.pdf",
    "first_page_dict": 15,
    "last_page_dict": 30,
    "output": "out/entries.json",
}


def _parse(monkeypatch: pytest.MonkeyPatch, argv: list[str]) -> Any:
    monkeypatch.setattr(sys, "argv", ["01_parse_json_entries.py", *argv])
    return step01.parse_args()


def _parse_config(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, yaml_text: str
) -> Any:
    config_path = tmp_path / "cfg" / "step01.yaml"
    config_path.parent.mkdir(parents=True, exist_ok=True)
    config_path.write_text(yaml_text, encoding="utf-8")
    return _parse(monkeypatch, ["--config", str(config_path)])


@pytest.mark.parametrize(
    "extra",
    [{}, {"credentials": None}, {"credentials": "creds.txt"}],
    ids=["omitted", "null", "set"],
)
def test_valid_yaml_config(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, extra: dict[str, Any]
) -> None:
    cwd_dir = tmp_path / "cwd"
    cwd_dir.mkdir()
    monkeypatch.chdir(cwd_dir)

    args = _parse_config(
        monkeypatch,
        tmp_path,
        yaml.safe_dump({**BASE_CONFIG, **extra}, sort_keys=False),
    )

    assert args.input == (tmp_path / "cfg" / "pdfs" / "dict.pdf").resolve()
    assert args.output == (tmp_path / "cfg" / "out" / "entries.json").resolve()
    assert args.first_page_dict == 15
    assert args.last_page_dict == 30
    if extra.get("credentials"):
        assert args.credentials == (tmp_path / "cfg" / "creds.txt").resolve()
    else:
        assert args.credentials is None


def test_missing_config_file_raises(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    with pytest.raises(FileNotFoundError):
        _parse(monkeypatch, ["--config", str(tmp_path / "missing.yaml")])


@pytest.mark.parametrize(
    ("flag", "value"),
    [
        ("--input", "other.pdf"),
        ("--credentials", "creds.txt"),
        ("--first-page-dict", "20"),
        ("--last-page-dict", "40"),
        ("--output", "other.json"),
    ],
)
def test_config_mutually_exclusive_with_parameter_flags(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, flag: str, value: str
) -> None:
    yaml_text = yaml.safe_dump(BASE_CONFIG)
    config_path = tmp_path / "step01.yaml"
    config_path.write_text(yaml_text, encoding="utf-8")

    with pytest.raises(SystemExit) as exc_info:
        _parse(monkeypatch, ["--config", str(config_path), flag, value])

    assert exc_info.value.code == 2


@pytest.mark.parametrize("missing_key", list(BASE_CONFIG))
def test_config_missing_required_key_raises(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, missing_key: str
) -> None:
    data = {k: v for k, v in BASE_CONFIG.items() if k != missing_key}

    with pytest.raises(ValueError, match="Missing required parameter"):
        _parse_config(monkeypatch, tmp_path, yaml.safe_dump(data))


@pytest.mark.parametrize(
    ("yaml_text", "match"),
    [
        pytest.param(
            yaml.safe_dump({**BASE_CONFIG, "input": None}),
            "Missing required parameter",
            id="null-required-input",
        ),
        pytest.param(
            yaml.safe_dump({**BASE_CONFIG, "first_page": 1}),
            "Unknown parameter key",
            id="unknown-key",
        ),
        *[
            pytest.param(
                yaml.safe_dump({**BASE_CONFIG, "first_page_dict": value}),
                "must be an integer",
                id=case_id,
            )
            for case_id, value in [("quoted-int", "15"), ("bool", True), ("float", 1.5)]
        ],
        pytest.param(
            yaml.safe_dump({**BASE_CONFIG, "input": 123}),
            "must be a non-empty string",
            id="int-path",
        ),
        pytest.param(
            yaml.safe_dump({**BASE_CONFIG, "input": ""}),
            "must be a non-empty string",
            id="empty-path",
        ),
        pytest.param("", "non-empty mapping", id="empty-file"),
        pytest.param("{}", "non-empty mapping", id="empty-mapping"),
        pytest.param("[]", "non-empty mapping", id="list-root"),
        pytest.param("just a string", "non-empty mapping", id="scalar-root"),
        pytest.param("input: [unclosed", "Invalid YAML", id="bad-syntax"),
    ],
)
def test_invalid_yaml_config_raises(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, yaml_text: str, match: str
) -> None:
    with pytest.raises(ValueError, match=match):
        _parse_config(monkeypatch, tmp_path, yaml_text)
