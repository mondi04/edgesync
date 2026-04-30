from __future__ import annotations

from unittest.mock import MagicMock, patch

from edgesync.agent import Agent
from edgesync.config import DeviceConfig


def test_cache_write_10k(benchmark, tmp_path):
    with patch("edgesync.agent.mqtt.Client", return_value=MagicMock()):
        agent = Agent(
            DeviceConfig(
                device_id="bench-agent",
                broker_url="mqtt://localhost:1883",
                cache_path=tmp_path / "cache.json",
            )
        )

    def workload() -> None:
        for index in range(10_000):
            agent._state["key"] = index
            agent._versions["key"] = index
            agent._save_cache()

    benchmark(workload)

    assert agent.get("key") == 9_999