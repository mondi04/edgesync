"""Tests for the edgesync CLI."""

from __future__ import annotations

import json
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from edgesync.cli import _build_parser, cmd_cache, cmd_devices, cmd_push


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


def test_cmd_push_calls_fleet_push(monkeypatch, capsys) -> None:
    """Test that cmd_push calls fleet.push with correct arguments."""
    mock_fleet = MagicMock()
    mock_fleet_class = MagicMock(return_value=mock_fleet)
    mock_fleet.__enter__ = MagicMock(return_value=mock_fleet)
    mock_fleet.__exit__ = MagicMock(return_value=False)

    monkeypatch.setattr("edgesync.cli.Fleet", mock_fleet_class)

    args = SimpleNamespace(
        kv="key=value",
        broker="mqtt://broker:1883",
        targets=None,
        retain=False,
    )
    cmd_push(args)

    mock_fleet.push.assert_called_once()
    call_args = mock_fleet.push.call_args
    assert call_args[0][0] == "key"
    assert call_args[0][1] == "value"
    assert "broadcast" in capsys.readouterr().out


def test_cmd_push_parses_json_types(monkeypatch, capsys) -> None:
    """Test that cmd_push parses JSON-typed values correctly."""
    mock_fleet = MagicMock()
    mock_fleet_class = MagicMock(return_value=mock_fleet)
    mock_fleet.__enter__ = MagicMock(return_value=mock_fleet)
    mock_fleet.__exit__ = MagicMock(return_value=False)

    monkeypatch.setattr("edgesync.cli.Fleet", mock_fleet_class)

    args = SimpleNamespace(
        kv="count=42",
        broker="mqtt://broker:1883",
        targets=None,
        retain=False,
    )
    cmd_push(args)

    call_args = mock_fleet.push.call_args
    assert call_args[0][1] == 42  # JSON-parsed int
    assert isinstance(call_args[0][1], int)


def test_cmd_push_with_targets_output(monkeypatch, capsys) -> None:
    """Test that cmd_push outputs correct message with targets."""
    mock_fleet = MagicMock()
    mock_fleet_class = MagicMock(return_value=mock_fleet)
    mock_fleet.__enter__ = MagicMock(return_value=mock_fleet)
    mock_fleet.__exit__ = MagicMock(return_value=False)

    monkeypatch.setattr("edgesync.cli.Fleet", mock_fleet_class)

    args = SimpleNamespace(
        kv="key=123",
        broker="mqtt://broker:1883",
        targets="device1,device2",
        retain=False,
    )
    cmd_push(args)

    output = capsys.readouterr().out
    assert "device1" in output
    assert "device2" in output


def test_cmd_devices_prints_device_list(monkeypatch, capsys) -> None:
    """Test that cmd_devices prints list of online devices."""
    mock_fleet = MagicMock()
    mock_fleet.devices.return_value = ["device1", "device2", "device3"]
    mock_fleet_class = MagicMock(return_value=mock_fleet)
    mock_fleet.__enter__ = MagicMock(return_value=mock_fleet)
    mock_fleet.__exit__ = MagicMock(return_value=False)

    monkeypatch.setattr("edgesync.cli.Fleet", mock_fleet_class)

    args = SimpleNamespace(
        broker="mqtt://broker:1883",
        timeout=3.0,
    )
    cmd_devices(args)

    output = capsys.readouterr().out
    assert "device1" in output
    assert "device2" in output
    assert "device3" in output


def test_cmd_devices_no_devices(monkeypatch, capsys) -> None:
    """Test that cmd_devices prints message when no devices found."""
    mock_fleet = MagicMock()
    mock_fleet.devices.return_value = []
    mock_fleet_class = MagicMock(return_value=mock_fleet)
    mock_fleet.__enter__ = MagicMock(return_value=mock_fleet)
    mock_fleet.__exit__ = MagicMock(return_value=False)

    monkeypatch.setattr("edgesync.cli.Fleet", mock_fleet_class)

    args = SimpleNamespace(
        broker="mqtt://broker:1883",
        timeout=3.0,
    )
    cmd_devices(args)

    output = capsys.readouterr().out
    assert "No devices found" in output


def test_cmd_push_retain_flag(monkeypatch) -> None:
    """Test that cmd_push passes retain flag correctly to fleet.push."""
    mock_fleet = MagicMock()
    mock_fleet_class = MagicMock(return_value=mock_fleet)
    mock_fleet.__enter__ = MagicMock(return_value=mock_fleet)
    mock_fleet.__exit__ = MagicMock(return_value=False)

    monkeypatch.setattr("edgesync.cli.Fleet", mock_fleet_class)

    args = SimpleNamespace(
        kv="key=value",
        broker="mqtt://broker:1883",
        targets=None,
        retain=True,
    )
    cmd_push(args)

    call_kwargs = mock_fleet.push.call_args[1]
    assert call_kwargs.get("retain") is True


def test_cmd_devices_passes_timeout(monkeypatch) -> None:
    """Test that cmd_devices passes timeout to fleet.devices."""
    mock_fleet = MagicMock()
    mock_fleet.devices.return_value = []
    mock_fleet_class = MagicMock(return_value=mock_fleet)
    mock_fleet.__enter__ = MagicMock(return_value=mock_fleet)
    mock_fleet.__exit__ = MagicMock(return_value=False)

    monkeypatch.setattr("edgesync.cli.Fleet", mock_fleet_class)

    args = SimpleNamespace(
        broker="mqtt://broker:1883",
        timeout=7.5,
    )
    cmd_devices(args)

    mock_fleet.devices.assert_called_once_with(timeout=7.5)
