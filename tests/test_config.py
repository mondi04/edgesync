import json
import time

import pytest
from pydantic import ValidationError

from edgesync.config import DeviceConfig, FleetConfig, SyncAck, SyncPayload


def test_syncpayload_autosets_version():
    before = int(time.time())
    sp = SyncPayload(key="k", value=1, source="d")
    after = int(time.time())
    assert before <= sp.version <= after


def test_syncpayload_from_dict_roundtrip():
    data = {"key": "k", "value": {"a": 1}, "source": "d", "targets": ["a"]}
    sp = SyncPayload.from_dict(data)
    dumped = json.loads(sp.model_dump_json())
    assert dumped["key"] == data["key"]
    assert dumped["value"] == data["value"]
    assert dumped["source"] == data["source"]


def test_syncpayload_version_advances_for_later_events(monkeypatch):
    monkeypatch.setattr("edgesync.config.time.time", lambda: 1000)
    first = SyncPayload(key="k", value=1, source="d")
    monkeypatch.setattr("edgesync.config.time.time", lambda: 1001)
    second = SyncPayload(key="k", value=2, source="d")

    assert second.version > first.version


def test_deviceconfig_validates_broker_url():
    # valid
    DeviceConfig(device_id="x", broker_url="mqtt://127.0.0.1:1883")

    # invalid should raise
    with pytest.raises(ValidationError):
        DeviceConfig(device_id="x", broker_url="localhost")


def test_deviceconfig_accepts_ca_cert_path(tmp_path):
    ca_cert = tmp_path / "ca.pem"
    cfg = DeviceConfig(
        device_id="x",
        broker_url="mqtt://127.0.0.1:1883",
        ca_cert=ca_cert,
        client_cert=tmp_path / "client.pem",
        client_key=tmp_path / "client.key",
    )

    assert cfg.ca_cert == ca_cert
    assert cfg.client_cert == tmp_path / "client.pem"
    assert cfg.client_key == tmp_path / "client.key"


def test_deviceconfig_accepts_username_password():
    cfg = DeviceConfig(
        device_id="x",
        broker_url="mqtt://127.0.0.1:1883",
        username="user",
        password="secret",
    )

    assert cfg.username == "user"
    assert cfg.password == "secret"


def test_fleetconfig_accepts_tls_fields(tmp_path):
    ca_cert = tmp_path / "ca.pem"
    cfg = FleetConfig(
        broker_url="mqtt://127.0.0.1:1883",
        ca_cert=ca_cert,
        client_cert=tmp_path / "client.pem",
        client_key=tmp_path / "client.key",
    )

    assert cfg.ca_cert == ca_cert
    assert cfg.client_cert == tmp_path / "client.pem"
    assert cfg.client_key == tmp_path / "client.key"


def test_fleetconfig_accepts_username_password():
    cfg = FleetConfig(
        broker_url="mqtt://127.0.0.1:1883",
        username="user",
        password="secret",
    )

    assert cfg.username == "user"
    assert cfg.password == "secret"


def test_deviceconfig_accepts_signing_key():
    cfg = DeviceConfig(
        device_id="x",
        broker_url="mqtt://127.0.0.1:1883",
        signing_key="shared-secret",
    )

    assert cfg.signing_key == "shared-secret"


def test_fleetconfig_accepts_signing_key():
    cfg = FleetConfig(
        broker_url="mqtt://127.0.0.1:1883",
        signing_key="shared-secret",
    )

    assert cfg.signing_key == "shared-secret"


def test_fleetconfig_accepts_broker_urls():
    cfg = FleetConfig(
        broker_url="mqtt://127.0.0.1:1883",
        broker_urls=["mqtt://127.0.0.2:1883"],
    )

    assert cfg.broker_urls == ["mqtt://127.0.0.2:1883"]


def test_syncpayload_accepts_qos():
    sp = SyncPayload(key="k", value=1, source="d", qos=1)

    assert sp.qos == 1


def test_syncack_rejects_invalid_data():
    with pytest.raises(ValidationError):
        SyncAck.model_validate({"key": "k"})


def test_syncack_accepts_success_and_error_fields():
    ack = SyncAck(key="k", version=1, device_id="d", success=False, error="boom")

    assert ack.success is False
    assert ack.error == "boom"
