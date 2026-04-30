import pytest
from unittest.mock import MagicMock, patch

from edgesync.config import DeviceConfig, FleetConfig


@pytest.fixture
def sample_device_config() -> DeviceConfig:
    return DeviceConfig(device_id="test-pi", broker_url="mqtt://localhost:1883")


@pytest.fixture
def sample_fleet_config() -> FleetConfig:
    return FleetConfig(broker_url="mqtt://localhost:1883")


@pytest.fixture
def mock_mqtt_client(monkeypatch) -> MagicMock:
    """Patch paho.mqtt.client.Client to return a MagicMock instance."""
    mock_client = MagicMock()
    mock_client.connect.return_value = None
    mock_client.loop_start.return_value = None
    mock_client.loop_stop.return_value = None
    mock_client.disconnect.return_value = None
    mock_client.publish.return_value = MagicMock(rc=0)
    mock_client.subscribe.return_value = (None, 1)
    mock_client.unsubscribe.return_value = (None, 1)
    mock_client.reconnect.return_value = None

    # Patch all import paths where paho.mqtt.client.Client is accessed
    monkeypatch.setattr("paho.mqtt.client.Client", lambda *a, **k: mock_client)
    monkeypatch.setattr("edgesync.agent.mqtt.Client", lambda *a, **k: mock_client)
    monkeypatch.setattr("edgesync.fleet.mqtt.Client", lambda *a, **k: mock_client)
    return mock_client
