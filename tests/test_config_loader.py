"""Tests for the edgesync TOML configuration loader."""

from __future__ import annotations

from edgesync._config_loader import load_config_file


def test_load_explicit_toml(tmp_path) -> None:
    config_file = tmp_path / "my.toml"
    config_file.write_bytes(b'[device]\ndevice_id = "pi"\n')

    result = load_config_file(explicit=config_file)

    assert result["device"]["device_id"] == "pi"


def test_load_env_var(tmp_path, monkeypatch) -> None:
    config_file = tmp_path / "edgesync.toml"
    config_file.write_bytes(b'[device]\ndevice_id = "env-pi"\n')
    monkeypatch.setenv("EDGESYNC_CONFIG", str(config_file))

    result = load_config_file()

    assert result["device"]["device_id"] == "env-pi"


def test_load_returns_empty_when_no_file(tmp_path, monkeypatch) -> None:
    monkeypatch.delenv("EDGESYNC_CONFIG", raising=False)
    monkeypatch.chdir(tmp_path)

    assert load_config_file() == {}


def test_explicit_path_not_found_returns_empty(tmp_path) -> None:
    assert load_config_file(explicit=tmp_path / "missing.toml") == {}
