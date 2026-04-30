"""Tests for the edgesync CLI."""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from edgesync.cli import _build_parser, cmd_cache


def test_parser_push_defaults() -> None:
    parser = _build_parser()
    args = parser.parse_args(["push", "key=value"])

    assert args.kv == "key=value"
    assert args.broker == "mqtt://localhost:1883"
    assert args.retain is False


def test_parser_push_with_targets() -> None:
    parser = _build_parser()
    args = parser.parse_args(["push", "k=1", "--targets", "dev1,dev2", "--retain"])

    assert args.targets == "dev1,dev2"
    assert args.retain is True


def test_parser_devices_timeout() -> None:
    parser = _build_parser()
    args = parser.parse_args(["devices", "--timeout", "5.0"])

    assert args.timeout == 5.0


def test_cmd_cache_prints_json(tmp_path, capsys) -> None:
    cache_path = tmp_path / "cache"
    cache_path.write_text(json.dumps({"schema_version": 1, "state": {"k": 1}}), encoding="utf-8")

    cmd_cache(SimpleNamespace(cache_path=str(cache_path)))

    assert "schema_version" in capsys.readouterr().out


def test_cmd_cache_missing_file(tmp_path) -> None:
    with pytest.raises(SystemExit):
        cmd_cache(SimpleNamespace(cache_path=str(tmp_path / "nope")))
