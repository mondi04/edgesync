import json
from unittest.mock import MagicMock

import pytest

from edgesync.agent import Agent
from edgesync.config import DeviceConfig, SyncPayload
from edgesync.hooks import SyncHook


def test_load_cache_missing(tmp_path, mock_mqtt_client):
    cfg = DeviceConfig(device_id="d", broker_url="mqtt://localhost:1883", cache_path=tmp_path / "nope.json")
    a = Agent(cfg, hooks=None)
    assert a._load_cache() == {}


def test_save_cache_writes_atomically(tmp_path, mock_mqtt_client):
    p = tmp_path / "cache.json"
    cfg = DeviceConfig(device_id="d", broker_url="mqtt://localhost:1883", cache_path=p)
    a = Agent(cfg, hooks=None)
    a._state = {"k": "v"}
    a._save_cache()
    assert p.exists()
    data = json.loads(p.read_text(encoding="utf-8"))
    assert data["k"] == "v"


def test_on_message_updates_state_and_triggers_hook(tmp_path, mock_mqtt_client):
    cfg = DeviceConfig(device_id="d", broker_url="mqtt://localhost:1883", cache_path=tmp_path / "cache.json")
    hook = SyncHook()
    called = []

    def cb(key, old, new):
        called.append((key, old, new))

    hook.register("foo", cb)

    a = Agent(cfg, hooks=hook)

    sp = SyncPayload(key="foo", value=123, source="x", targets=[])
    class Msg:
        payload = sp.model_dump_json().encode('utf-8')
        topic = "edgesync/broadcast"

    a._on_message(None, None, Msg)
    assert a.get("foo") == 123
    assert called == [("foo", None, 123)]


def test_on_message_ignores_not_targeting_device(tmp_path, mock_mqtt_client):
    cfg = DeviceConfig(device_id="d", broker_url="mqtt://localhost:1883", cache_path=tmp_path / "cache.json")
    a = Agent(cfg, hooks=None)
    sp = SyncPayload(key="foo", value=1, source="x", targets=["other"])

    class Msg:
        payload = sp.model_dump_json().encode('utf-8')
        topic = "edgesync/device/other"

    a._on_message(None, None, Msg)
    assert a.get("foo", "def") == "def"


def test_get_returns_default_when_missing(tmp_path, mock_mqtt_client):
    cfg = DeviceConfig(device_id="d", broker_url="mqtt://localhost:1883", cache_path=tmp_path / "cache.json")
    a = Agent(cfg)
    assert a.get("nope", "x") == "x"
