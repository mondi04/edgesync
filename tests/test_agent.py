import json
import threading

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
    assert data["schema_version"] == 1
    assert data["device_id"] == "d"
    assert data["state"] == {"k": "v"}


def test_load_cache_reads_legacy_format(tmp_path, mock_mqtt_client):
    p = tmp_path / "cache.json"
    p.write_text(json.dumps({"legacy": 1}), encoding="utf-8")
    cfg = DeviceConfig(device_id="d", broker_url="mqtt://localhost:1883", cache_path=p)
    a = Agent(cfg, hooks=None)

    assert a._load_cache() == {"legacy": 1}


def test_load_cache_reads_envelope_format(tmp_path, mock_mqtt_client):
    p = tmp_path / "cache.json"
    p.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "device_id": "d",
                "updated_at": 1,
                "state": {"wrapped": 1},
            }
        ),
        encoding="utf-8",
    )
    cfg = DeviceConfig(device_id="d", broker_url="mqtt://localhost:1883", cache_path=p)
    a = Agent(cfg, hooks=None)

    assert a._load_cache() == {"wrapped": 1}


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


def test_start_exits_on_stop(tmp_path, mock_mqtt_client, monkeypatch):
    cfg = DeviceConfig(device_id="d", broker_url="mqtt://localhost:1883", cache_path=tmp_path / "cache.json")
    a = Agent(cfg)
    a._connected.set()

    def _wait(timeout: float) -> bool:
        a.stop()
        return True

    monkeypatch.setattr(a._stop_event, "wait", _wait)

    thread = threading.Thread(target=a.start)
    thread.start()
    thread.join(timeout=2.0)

    assert not thread.is_alive()
    assert mock_mqtt_client.disconnect.called
    assert mock_mqtt_client.loop_stop.called


def test_get_all_returns_copy(tmp_path, mock_mqtt_client):
    cfg = DeviceConfig(device_id="d", broker_url="mqtt://localhost:1883", cache_path=tmp_path / "cache.json")
    a = Agent(cfg)
    a._state = {"foo": "bar"}

    snapshot = a.get_all()
    snapshot["foo"] = "changed"

    assert a.get("foo") == "bar"
    assert snapshot["foo"] == "changed"


def test_snapshot_merges_disk_and_memory(tmp_path, mock_mqtt_client):
    cache_path = tmp_path / "cache.json"
    cache_path.write_text(json.dumps({"disk_only": 1, "shared": "disk"}), encoding="utf-8")
    cfg = DeviceConfig(device_id="d", broker_url="mqtt://localhost:1883", cache_path=cache_path)
    a = Agent(cfg)
    a._state = {"memory_only": 2, "shared": "memory"}

    merged = a.snapshot()

    assert merged == {"disk_only": 1, "memory_only": 2, "shared": "memory"}


def test_snapshot_works_with_envelope_cache(tmp_path, mock_mqtt_client):
    cache_path = tmp_path / "cache.json"
    cache_path.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "device_id": "d",
                "updated_at": 1,
                "state": {"disk_only": 1, "shared": "disk"},
            }
        ),
        encoding="utf-8",
    )
    cfg = DeviceConfig(device_id="d", broker_url="mqtt://localhost:1883", cache_path=cache_path)
    a = Agent(cfg)
    a._state = {"memory_only": 2, "shared": "memory"}

    assert a.snapshot() == {"disk_only": 1, "memory_only": 2, "shared": "memory"}


def test_on_message_publishes_ack_and_updates_versions(tmp_path, mock_mqtt_client):
    cfg = DeviceConfig(device_id="d", broker_url="mqtt://localhost:1883", cache_path=tmp_path / "cache.json")
    a = Agent(cfg, hooks=None)

    sp = SyncPayload(key="foo", value=123, source="x", targets=[], version=5)

    class Msg:
        payload = sp.model_dump_json().encode("utf-8")
        topic = "edgesync/broadcast"

    a._on_message(None, None, Msg)

    assert a.get("foo") == 123
    assert a._versions["foo"] == 5
    assert mock_mqtt_client.publish.call_count == 1
    topic, payload = mock_mqtt_client.publish.call_args.args[:2]
    assert topic == "edgesync/ack/d"
    assert json.loads(payload)["success"] is True


def test_on_message_skips_stale_payload(tmp_path, mock_mqtt_client):
    cfg = DeviceConfig(device_id="d", broker_url="mqtt://localhost:1883", cache_path=tmp_path / "cache.json")
    a = Agent(cfg, hooks=None)

    fresh = SyncPayload(key="foo", value=123, source="x", targets=[], version=5)
    stale = SyncPayload(key="foo", value=999, source="x", targets=[], version=4)

    class FreshMsg:
        payload = fresh.model_dump_json().encode("utf-8")
        topic = "edgesync/broadcast"

    class StaleMsg:
        payload = stale.model_dump_json().encode("utf-8")
        topic = "edgesync/broadcast"

    a._on_message(None, None, FreshMsg)
    mock_mqtt_client.publish.reset_mock()
    a._on_message(None, None, StaleMsg)

    assert a.get("foo") == 123
    assert mock_mqtt_client.publish.call_count == 0


def test_tls_set_called_when_mqtts_scheme(tmp_path, mock_mqtt_client):
    cfg = DeviceConfig(
        device_id="d",
        broker_url="mqtts://localhost:8883",
        cache_path=tmp_path / "cache.json",
    )

    Agent(cfg)

    assert mock_mqtt_client.tls_set.called


def test_tls_not_called_for_plain_mqtt(tmp_path, mock_mqtt_client):
    cfg = DeviceConfig(
        device_id="d",
        broker_url="mqtt://localhost:1883",
        cache_path=tmp_path / "cache.json",
    )

    Agent(cfg)

    assert not mock_mqtt_client.tls_set.called


def test_username_pw_set_called_when_configured(tmp_path, mock_mqtt_client):
    cfg = DeviceConfig(
        device_id="d",
        broker_url="mqtt://localhost:1883",
        cache_path=tmp_path / "cache.json",
        username="user",
        password="secret",
    )

    Agent(cfg)

    mock_mqtt_client.username_pw_set.assert_called_once_with("user", "secret")


def test_username_pw_not_called_when_not_configured(tmp_path, mock_mqtt_client):
    cfg = DeviceConfig(
        device_id="d",
        broker_url="mqtt://localhost:1883",
        cache_path=tmp_path / "cache.json",
    )

    Agent(cfg)

    assert not mock_mqtt_client.username_pw_set.called


def test_lwt_will_set_called_on_init(tmp_path, mock_mqtt_client):
    cfg = DeviceConfig(
        device_id="d",
        broker_url="mqtt://localhost:1883",
        cache_path=tmp_path / "cache.json",
    )

    Agent(cfg)

    mock_mqtt_client.will_set.assert_called_once()


def test_lwt_online_published_on_connect(tmp_path, mock_mqtt_client):
    cfg = DeviceConfig(
        device_id="d",
        broker_url="mqtt://localhost:1883",
        cache_path=tmp_path / "cache.json",
    )
    a = Agent(cfg)

    a._on_connect(mock_mqtt_client, None, None, 0, None)

    mock_mqtt_client.publish.assert_called_with(
        "edgesync/status/d",
        "online",
        qos=1,
        retain=True,
    )


def test_lwt_disabled_skips_will_set(tmp_path, mock_mqtt_client):
    cfg = DeviceConfig(
        device_id="d",
        broker_url="mqtt://localhost:1883",
        cache_path=tmp_path / "cache.json",
        lwt_enabled=False,
    )

    Agent(cfg)

    assert not mock_mqtt_client.will_set.called


def test_subscribe_uses_config_qos(tmp_path, mock_mqtt_client):
    cfg = DeviceConfig(
        device_id="d",
        broker_url="mqtt://localhost:1883",
        cache_path=tmp_path / "cache.json",
        qos=1,
    )
    a = Agent(cfg)

    a._on_connect(mock_mqtt_client, None, None, 0, None)

    mock_mqtt_client.subscribe.assert_any_call("edgesync/broadcast", qos=1)
    mock_mqtt_client.subscribe.assert_any_call("edgesync/device/d", qos=1)


def test_register_schema_rejects_invalid_value(tmp_path, mock_mqtt_client):
    from pydantic import BaseModel

    class PortModel(BaseModel):
        value: int

    cfg = DeviceConfig(device_id="d", broker_url="mqtt://localhost:1883", cache_path=tmp_path / "cache.json")
    a = Agent(cfg)
    a.register_schema("port", PortModel)

    sp = SyncPayload(key="port", value="not_an_int", source="x", targets=[])

    class Msg:
        payload = sp.model_dump_json().encode("utf-8")
        topic = "edgesync/broadcast"

    a._on_message(None, None, Msg)

    assert a.get("port", None) is None


def test_signed_payload_accepted(tmp_path, mock_mqtt_client):
    cfg = DeviceConfig(
        device_id="d",
        broker_url="mqtt://localhost:1883",
        cache_path=tmp_path / "cache.json",
        signing_key="shared-secret",
    )
    agent = Agent(cfg)
    sp = SyncPayload(key="flask_port", value=8080, source="sender", targets=[])
    payload_data = json.loads(sp.model_dump_json())
    payload_json = json.dumps(payload_data, separators=(",", ":"), sort_keys=True)

    import hashlib
    import hmac

    payload_data["sig"] = hmac.new(
        b"shared-secret",
        payload_json.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()

    class Msg:
        payload = json.dumps(payload_data).encode("utf-8")
        topic = "edgesync/broadcast"

    agent._on_message(None, None, Msg)

    assert agent.get("flask_port") == 8080


def test_unsigned_payload_rejected_when_signing_key_set(tmp_path, mock_mqtt_client):
    cfg = DeviceConfig(
        device_id="d",
        broker_url="mqtt://localhost:1883",
        cache_path=tmp_path / "cache.json",
        signing_key="shared-secret",
    )
    agent = Agent(cfg)
    sp = SyncPayload(key="flask_port", value=8080, source="sender", targets=[])

    class Msg:
        payload = sp.model_dump_json().encode("utf-8")
        topic = "edgesync/broadcast"

    agent._on_message(None, None, Msg)

    assert agent.get("flask_port", None) is None


def test_tampered_payload_rejected(tmp_path, mock_mqtt_client):
    cfg = DeviceConfig(
        device_id="d",
        broker_url="mqtt://localhost:1883",
        cache_path=tmp_path / "cache.json",
        signing_key="shared-secret",
    )
    agent = Agent(cfg)
    payload_data = {"key": "flask_port", "value": 8080, "version": 1, "source": "sender", "targets": [], "sig": "bad"}

    class Msg:
        payload = json.dumps(payload_data).encode("utf-8")
        topic = "edgesync/broadcast"

    agent._on_message(None, None, Msg)

    assert agent.get("flask_port", None) is None
