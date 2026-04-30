import json
import threading
import time

import pytest

from edgesync.config import FleetConfig
from edgesync.fleet import Fleet


def test_push_serialises_syncpayload(mock_mqtt_client, sample_fleet_config):
    f = Fleet(sample_fleet_config)
    # monkeypatched client is returned on connect
    f.connect()
    # capture publish payload
    published = []

    def _pub(topic, payload, **kwargs):
        published.append((topic, payload, kwargs))

    mock_mqtt_client.publish.side_effect = _pub
    f.push("k", {"a": 1}, targets=["dev1"], wait_ack=False)
    assert published, "no publish recorded"
    topic, payload, kwargs = published[0]
    data = json.loads(payload)
    assert data["key"] == "k"
    assert data["value"]["a"] == 1


def test_push_wait_ack_returns_per_device_success_map(mock_mqtt_client, sample_fleet_config):
    f = Fleet(sample_fleet_config)
    f.connect()

    def _deliver_acks():
        time.sleep(0.05)  # Wait for push() to set up events

        class AckMsg:
            payload = json.dumps(
                {
                    "key": "k",
                    "version": 1,
                    "device_id": "dev1",
                    "success": True,
                    "error": None,
                }
            ).encode("utf-8")
            topic = "edgesync/ack/dev1"

        class AckMsg2:
            payload = json.dumps(
                {
                    "key": "k",
                    "version": 1,
                    "device_id": "dev2",
                    "success": False,
                    "error": "boom",
                }
            ).encode("utf-8")
            topic = "edgesync/ack/dev2"

        f._on_message(None, None, AckMsg)
        f._on_message(None, None, AckMsg2)

    t = threading.Thread(target=_deliver_acks, daemon=True)
    t.start()

    results = f.push("k", 1, targets=["dev1", "dev2"], wait_ack=True, timeout=0.5)
    t.join(timeout=1.0)

    assert results == {"dev1": True, "dev2": False}


def test_push_file_reads_yaml_and_calls_push(monkeypatch, tmp_path, sample_fleet_config):
    f = Fleet(sample_fleet_config)
    p = tmp_path / "data.yaml"
    p.write_text("a: 1\nb: 2\n")

    calls = []

    def fake_push(k, v, targets=None, wait_ack=False, timeout=10.0):
        calls.append((k, v))
        return {}

    monkeypatch.setattr(f, "push", fake_push)
    f.push_file(p)
    assert ("a", "1") in calls or ("a", 1) in calls


def test_push_file_reads_json_and_calls_push(monkeypatch, tmp_path, sample_fleet_config):
    f = Fleet(sample_fleet_config)
    p = tmp_path / "data.json"
    p.write_text(json.dumps({"a": 1, "b": 2}), encoding="utf-8")

    calls = []

    def fake_push(k, v, targets=None, wait_ack=False, timeout=10.0):
        calls.append((k, v))
        return {}

    monkeypatch.setattr(f, "push", fake_push)
    f.push_file(p)

    assert ("a", 1) in calls
    assert ("b", 2) in calls


def test_devices_returns_discovered_ids(mock_mqtt_client, sample_fleet_config, monkeypatch):
    f = Fleet(sample_fleet_config)

    def fake_sleep(timeout):
        class PongMsg:
            payload = b'{"ts": 1}'
            topic = "edgesync/pong/pi-a"

        class PongMsg2:
            payload = b'{"ts": 1}'
            topic = "edgesync/pong/pi-b"

        f._on_message(None, None, PongMsg)
        f._on_message(None, None, PongMsg2)

    monkeypatch.setattr("edgesync.fleet.time.sleep", fake_sleep)

    devices = f.devices(timeout=0.01)

    assert set(devices) == {"pi-a", "pi-b"}


def test_context_manager_calls_connect_disconnect(mock_mqtt_client, sample_fleet_config):
    f = Fleet(sample_fleet_config)
    with f:
        assert f._client is not None
    assert f._client is None


def test_tls_set_called_when_mqtts_scheme(mock_mqtt_client, sample_fleet_config):
    cfg = sample_fleet_config.model_copy(update={"broker_url": "mqtts://localhost:8883"})
    f = Fleet(cfg)

    f.connect()

    assert mock_mqtt_client.tls_set.called


def test_tls_not_called_for_plain_mqtt(mock_mqtt_client, sample_fleet_config):
    f = Fleet(sample_fleet_config)

    f.connect()

    assert not mock_mqtt_client.tls_set.called


def test_push_uses_config_qos(mock_mqtt_client, sample_fleet_config):
    cfg = sample_fleet_config.model_copy(update={"qos": 1})
    f = Fleet(cfg)
    f.connect()

    f.push("k", 1, targets=["dev1"])

    assert mock_mqtt_client.publish.call_args.kwargs["qos"] == 1


def test_push_retain_flag_passed_to_publish(mock_mqtt_client, sample_fleet_config):
    f = Fleet(sample_fleet_config)
    f.connect()

    f.push("k", 1, targets=["dev1"], retain=True)

    assert mock_mqtt_client.publish.call_args.kwargs["retain"] is True


def test_devices_uses_qos_zero(mock_mqtt_client, sample_fleet_config):
    f = Fleet(sample_fleet_config)
    f.connect()

    f.devices(timeout=0.01)

    assert mock_mqtt_client.subscribe.call_args.kwargs["qos"] == 0


def test_status_returns_device_status_list(mock_mqtt_client, sample_fleet_config, monkeypatch):
    f = Fleet(sample_fleet_config)

    def fake_sleep(timeout):
        class PongMsg:
            payload = b'{"ts": 10, "key_count": 3, "cache_age_seconds": 12.3}'
            topic = "edgesync/pong/pi-a"

        f._on_message(None, None, PongMsg)

    monkeypatch.setattr("edgesync.fleet.time.sleep", fake_sleep)

    statuses = f.status(timeout=0.01)

    assert len(statuses) == 1
    status = statuses[0]
    assert status.device_id == "pi-a"
    assert status.online is True
    assert status.last_seen == 10
    assert status.key_count == 3
    assert status.cache_age_seconds == 12.3


def test_status_empty_when_no_devices_respond(mock_mqtt_client, sample_fleet_config, monkeypatch):
    f = Fleet(sample_fleet_config)
    monkeypatch.setattr("edgesync.fleet.time.sleep", lambda timeout: None)

    assert f.status(timeout=0.01) == []


def test_register_schema_rejects_invalid_value(sample_fleet_config, mock_mqtt_client):
    from pydantic import BaseModel

    class PortModel(BaseModel):
        value: int

    f = Fleet(sample_fleet_config)
    f.register_schema("port", PortModel)

    with pytest.raises(ValueError, match="Schema validation failed"):
        f.push("port", "not_an_int")


def test_register_schema_accepts_valid_value(sample_fleet_config, mock_mqtt_client):
    from pydantic import BaseModel

    class PortModel(BaseModel):
        value: int

    f = Fleet(sample_fleet_config)
    f.connect()
    f.register_schema("port", PortModel)

    f.push("port", 8080)


def test_username_pw_set_called_when_configured(mock_mqtt_client, sample_fleet_config):
    cfg = sample_fleet_config.model_copy(update={"username": "user", "password": "secret"})
    f = Fleet(cfg)

    f.connect()

    mock_mqtt_client.username_pw_set.assert_called_once_with("user", "secret")


def test_username_pw_not_called_when_not_configured(mock_mqtt_client, sample_fleet_config):
    f = Fleet(sample_fleet_config)

    f.connect()

    assert not mock_mqtt_client.username_pw_set.called


def test_connect_falls_back_to_secondary_broker(mock_mqtt_client):
    cfg = FleetConfig(
        broker_url="mqtt://primary.example:1883",
        broker_urls=["mqtt://secondary.example:1883"],
    )
    mock_mqtt_client.connect.side_effect = [Exception("boom"), None]

    f = Fleet(cfg)
    f.connect()

    assert mock_mqtt_client.connect.call_args_list[0].args == ("primary.example", 1883)
    assert mock_mqtt_client.connect.call_args_list[1].args == ("secondary.example", 1883)


def test_disconnect_rotates_to_next_broker(mock_mqtt_client):
    cfg = FleetConfig(
        broker_url="mqtt://primary.example:1883",
        broker_urls=["mqtt://secondary.example:1883"],
    )

    f = Fleet(cfg)
    f.connect()
    f.disconnect()

    mock_mqtt_client.connect.reset_mock()
    f.connect()

    assert mock_mqtt_client.connect.call_args_list[0].args == ("secondary.example", 1883)
