# Getting Started

This guide shows a complete local setup with one controller and two edge agents.

## 1. Run an MQTT broker

Install Mosquitto directly, or run it with Docker:

```bash
docker run --rm -it -p 1883:1883 eclipse-mosquitto:2
```

With this command, the broker listens on `mqtt://localhost:1883`.

## 2. Full example with two agents

Create a file named `demo_sync.py`:

```python
import threading
import time

from edgesync import Agent, DeviceConfig, Fleet, FleetConfig, SyncHook
from edgesync.hooks import log_change


def run_agent(device_id: str) -> Agent:
    hooks = SyncHook()
    hooks.register_any(log_change())
    agent = Agent(
        DeviceConfig(
            device_id=device_id,
            broker_url="mqtt://localhost:1883",
            topic_prefix="edgesync",
        ),
        hooks=hooks,
    )
    threading.Thread(target=agent.start, daemon=True).start()
    return agent


if __name__ == "__main__":
    agent_a = run_agent("pi-a")
    agent_b = run_agent("pi-b")

    time.sleep(1.0)

    fleet = Fleet(FleetConfig(broker_url="mqtt://localhost:1883", topic_prefix="edgesync"))
    fleet.connect()
    try:
        fleet.push("flask_port", 8080)
        fleet.push("log_level", "DEBUG", targets=["pi-a"])
        time.sleep(1.0)

        print("pi-a flask_port:", agent_a.get("flask_port"))
        print("pi-a log_level:", agent_a.get("log_level"))
        print("pi-b flask_port:", agent_b.get("flask_port"))
        print("pi-b log_level:", agent_b.get("log_level", "not-set"))
    finally:
        fleet.disconnect()
        agent_a.stop()
        agent_b.stop()
```

Run it:

```bash
python demo_sync.py
```

## 3. Async usage

Use `start_async()` when integrating in an asyncio application:

```python
import asyncio

from edgesync import Agent, DeviceConfig


async def main() -> None:
    agent = Agent(
        DeviceConfig(device_id="pi-async", broker_url="mqtt://localhost:1883")
    )

    task = asyncio.create_task(agent.start_async())
    try:
        await asyncio.sleep(10)
    finally:
        agent.stop()
        await task


if __name__ == "__main__":
    asyncio.run(main())
```
