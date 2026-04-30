from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from edgesync.agent import Agent
from edgesync.config import DeviceConfig, SyncPayload


def test_broadcast_to_100_agents(benchmark, tmp_path):
    agents = []

    with patch("edgesync.agent.mqtt.Client") as client_factory:
        client_factory.side_effect = lambda *args, **kwargs: MagicMock()
        for index in range(100):
            agent = Agent(
                DeviceConfig(
                    device_id=f"bench-agent-{index}",
                    broker_url="mqtt://localhost:1883",
                    cache_path=tmp_path / f"cache-{index}.json",
                )
            )
            agent._client.publish.return_value = MagicMock(rc=0)
            agents.append(agent)

    message = SimpleNamespace(
        topic="edgesync/broadcast",
        payload=SyncPayload(key="feature_flag", value=1, source="fleet", targets=[]).model_dump_json().encode("utf-8"),
    )

    def workload() -> None:
        for agent in agents:
            agent._on_message(None, None, message)

    benchmark(workload)

    assert all(agent.get("feature_flag") == 1 for agent in agents)