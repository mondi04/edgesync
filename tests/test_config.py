import json
import time

import pytest
from pydantic import ValidationError

from edgesync.config import SyncPayload, DeviceConfig, SyncAck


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


def test_deviceconfig_validates_broker_url():
    # valid
    DeviceConfig(device_id="x", broker_url="mqtt://127.0.0.1:1883")

    # invalid should raise
    with pytest.raises(ValidationError):
        DeviceConfig(device_id="x", broker_url="localhost")


def test_syncack_rejects_invalid_data():
    with pytest.raises(ValidationError):
        SyncAck.model_validate({"key": "k"})
