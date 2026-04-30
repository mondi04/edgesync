# edgesync

`edgesync` is a lightweight Python library for syncing configuration across Raspberry Pi and other edge devices over MQTT.

## What it does

- `Fleet` publishes configuration updates from the control machine.
- `Agent` receives those updates on each device and keeps a local cache.
- `SyncHook` lets devices react to changes with sync or async callbacks.
- MQTT is the only transport layer, so the system stays self-hosted and broker-driven.

## Architecture

```text
Control machine
  |
  | publish config updates
  v
+------------------+        +------------------+
|      Fleet       | <----> |   MQTT Broker    |
|  (control host)  |        |  edgesync/*      |
+------------------+        +------------------+
                                     |
                                     | subscribe / ack / ping / pong
                                     v
                           +----------------------+ 
                           |       Agents         |
                           |  edge devices / Pis  |
                           +----------------------+
```

## 30-second quickstart

Install the library:

```bash
pip install edgesync
```

Push a value from the control machine:

```python
from edgesync import Fleet, FleetConfig

with Fleet(FleetConfig(broker_url="mqtt://localhost:1883")) as fleet:
    fleet.push("flask_port", 8080, targets=["pi-boot"])
```

Receive it on the device and restart a service:

```python
from edgesync import Agent, DeviceConfig, SyncHook
from edgesync.hooks import restart_service

hooks = SyncHook()
hooks.register("flask_port", restart_service("flask"))

agent = Agent(
    DeviceConfig(device_id="pi-boot", broker_url="mqtt://localhost:1883"),
    hooks=hooks,
)
agent.start()
```

## Next steps

Read the [installation guide](installation.md) if you need help setting up Mosquitto, or jump to the [quickstart](quickstart.md) for a full two-terminal walkthrough.
