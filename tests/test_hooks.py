import asyncio
import logging
from unittest.mock import patch

import pytest

from edgesync.hooks import SyncHook, restart_service, write_env_file, log_change


def test_sync_callback_called():
    hook = SyncHook()
    calls = []

    def cb(key, old, new):
        calls.append((key, old, new))

    hook.register("foo", cb)
    hook.trigger("foo", 1, 2)
    assert calls == [("foo", 1, 2)]


def test_async_callback_awaited():
    hook = SyncHook()
    called = {}

    async def acb(key, old, new):
        called["v"] = (key, old, new)

    hook.register("a", acb)
    hook.trigger("a", None, 5)
    assert called.get("v") == ("a", None, 5)


def test_exceptions_caught():
    hook = SyncHook()

    def bad(key, old, new):
        raise RuntimeError("boom")

    hook.register("x", bad)
    # should not raise
    hook.trigger("x", 1, 2)


def test_register_any():
    hook = SyncHook()
    calls = []

    def anycb(key, old, new):
        calls.append((key, old, new))

    hook.register_any(anycb)
    hook.trigger("k", 0, 1)
    hook.trigger("other", 2, 3)
    assert calls == [("k", 0, 1), ("other", 2, 3)]


def test_restart_service_returns_callable(monkeypatch):
    with patch("subprocess.run") as mock_run:
        cb = restart_service("myservice")
        cb("k", 1, 2)
    mock_run.assert_called_once_with(["systemctl", "restart", "myservice"], check=True)


def test_write_env_file(tmp_path):
    p = tmp_path / "envfile"
    p.write_text("X=old\nY=1\n", encoding="utf-8")
    cb = write_env_file(p)
    cb("X", "old", "new")
    text = p.read_text(encoding="utf-8")
    assert "X=new" in text
    assert "Y=1" in text


def test_log_change(caplog):
    caplog.set_level(logging.INFO)
    cb = log_change()
    cb("k", "old", "new")
    assert any("Config change: k" in r.message for r in caplog.records)
