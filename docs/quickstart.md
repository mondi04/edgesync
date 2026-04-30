# Quick Start

This walkthrough uses two terminals: one for the control machine and one for the agent running on an edge device.

## Terminal 1: start the agent

Create `agent.py`:

```python
from edgesync import Agent, DeviceConfig, SyncHook
from edgesync.hooks import restart_service

hooks = SyncHook()
hooks.register("flask_port", restart_service("flask"))

agent = Agent(
    DeviceConfig(
        device_id="pi-boot",
        broker_url="mqtt://localhost:1883",
    ),
    hooks=hooks,
)
agent.start()
```

Run it:

```bash
python agent.py
```

The agent connects to the broker, subscribes to its topics, and keeps its cache on disk.

## Terminal 2: push a change

Create `fleet.py`:

```python
from edgesync import Fleet, FleetConfig

with Fleet(FleetConfig(broker_url="mqtt://localhost:1883")) as fleet:
    fleet.push("flask_port", 8080, targets=["pi-boot"])
```

Run it:

```bash
python fleet.py
```

The agent receives the update, writes it into its local cache, and runs the matching hook. If the hook restarts a service, the service change happens on the device without touching the control machine.

## What to expect

- `Fleet.push()` publishes JSON payloads to the broker.
- `Agent` updates its in-memory state and persists the cache atomically.
- `SyncHook` callbacks run best-effort and never crash the agent loop.
- If you enable acknowledgements later, the fleet can wait for per-device success responses.
