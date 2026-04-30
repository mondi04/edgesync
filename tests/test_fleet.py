import json
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from edgesync.config import FleetConfig
from edgesync.fleet import Fleet


def test_push_serialises_syncpayload(mock_mqtt_client, sample_fleet_config):
    f = Fleet(sample_fleet_config)
    # monkeypatched client is returned on connect
    f.connect()
    # capture publish payload
    published = []

    def _pub(topic, payload):
        published.append((topic, payload))

    mock_mqtt_client.publish.side_effect = _pub
    f.push("k", {"a": 1}, targets=["dev1"], wait_ack=False)
    assert published, "no publish recorded"
    topic, payload = published[0]
    data = json.loads(payload)
    assert data["key"] == "k"
    assert data["value"]["a"] == 1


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


def test_context_manager_calls_connect_disconnect(mock_mqtt_client, sample_fleet_config):
    f = Fleet(sample_fleet_config)
    with f:
        assert f._client is not None
    assert f._client is None
