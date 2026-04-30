from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from edgesync.agent import Agent
from edgesync.config import DeviceConfig, FleetConfig
from edgesync.fleet import Fleet


def test_push_1k_keys(benchmark, tmp_path):
    fleet_client = MagicMock()
    agent_client = MagicMock()
    fleet_client.publish.return_value = MagicMock(rc=0)
    agent_client.publish.return_value = MagicMock(rc=0)

    with patch("paho.mqtt.client.Client", return_value=MagicMock()):
        fleet = Fleet(FleetConfig(broker_url="mqtt://localhost:1883"))
        agent = Agent(
            DeviceConfig(
                device_id="bench-agent",
                broker_url="mqtt://localhost:1883",
                cache_path=tmp_path / "cache.json",
            )
        )
        fleet._client = fleet_client
        agent._client = agent_client

        def deliver(topic: str, payload: str, **kwargs):
            deliveries["count"] += 1
            agent._on_message(
                None,
                None,
                SimpleNamespace(topic=topic, payload=payload.encode("utf-8")),
            )
            return MagicMock(rc=0)

        fleet_client.publish.side_effect = deliver
        messages = {f"key-{index}": index for index in range(1000)}
        deliveries = {"count": 0}

        def workload() -> None:
            for key, value in messages.items():
                fleet.push(key, value)

        benchmark(workload)

    assert deliveries["count"] >= 1000