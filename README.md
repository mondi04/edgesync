# edgesync

Lightweight Python library for syncing configuration across edge devices over MQTT.

[![PyPI version](https://img.shields.io/pypi/v/edgesync.svg)](https://pypi.org/project/edgesync/)
[![Python versions](https://img.shields.io/pypi/pyversions/edgesync.svg)](https://pypi.org/project/edgesync/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![CI](https://github.com/<org>/<repo>/actions/workflows/ci.yml/badge.svg)](https://github.com/<org>/<repo>/actions/workflows/ci.yml)

## What is edgesync?

`edgesync` is a lightweight Python library to synchronize configuration values across Raspberry Pi and other edge devices using MQTT as the transport layer. It is designed for local-first and self-hosted deployments, with no cloud dependency required. Because communication is broker-mediated, it works reliably in networks behind NAT and typical firewall boundaries.

## Installation

```bash
pip install edgesync
```

## Quick Start

### On your control machine (push config)

```python
from edgesync import Fleet, FleetConfig

config = FleetConfig(broker_url="mqtt://192.168.1.10")
with Fleet(config) as fleet:
    fleet.push("flask_port", 8080)
    fleet.push("log_level", "DEBUG", targets=["pi-boot"])
```

### On each Raspberry Pi (receive + react)

```python
from edgesync import Agent, DeviceConfig, SyncHook
from edgesync.hooks import restart_service

hooks = SyncHook()
hooks.register("flask_port", restart_service("flask"))
agent = Agent(
    DeviceConfig(device_id="pi-boot", broker_url="mqtt://192.168.1.10"),
    hooks=hooks,
)
agent.start()  # blocks
```

## Key Features

- MQTT-based config synchronization for edge fleets
- Targeted or broadcast pushes from a central controller
- Sync hooks for reacting to config changes (sync and async callbacks)
- Built-in helpers for service restart, env-file updates, and change logging
- Offline-first local caching with atomic JSON writes
- Blocking and async runtime modes (`start()` and `start_async()`)

## Architecture

```text
+------------------+      publish/subscribe      +------------------+
|      Fleet       | ---------------------------> |   MQTT Broker    |
| (control host)   | <--------------------------- |                  |
+------------------+          acks/pongs          +---------+--------+
                                                         |    |    |
                                                         |    |    |
                                                   +-----v+ +v-----+ +v-----+
                                                   |Agent1| |Agent2| |AgentN|
                                                   +------+ +------+ +------+
```

## Configuration Reference

`DeviceConfig` fields:

| Field | Type | Default |
|---|---|---|
| `device_id` | `str` | required |
| `broker_url` | `str` | required |
| `topic_prefix` | `str` | `"edgesync"` |
| `offline_cache` | `bool` | `True` |
| `cache_path` | `Path` | `Path("~/.edgesync/cache")` |
| `reconnect_interval` | `float` | `5.0` |
| `log_level` | `Literal["DEBUG", "INFO", "WARNING", "ERROR"]` | `"INFO"` |
| `ca_cert` | `Optional[Path]` | `None` |
| `client_cert` | `Optional[Path]` | `None` |
| `client_key` | `Optional[Path]` | `None` |
| `username` | `Optional[str]` | `None` |
| `password` | `Optional[str]` | `None` |
| `lwt_enabled` | `bool` | `False` |
| `lwt_payload` | `str` | `"offline"` |
| `qos` | `Literal[0, 1, 2]` | `1` |
| `metrics_port` | `Optional[int]` | `None` |
| `signing_key` | `Optional[str]` | `None` |

## Offline Behaviour

Agents maintain an in-memory state map and persist it to local disk as JSON using atomic writes (`.tmp` + rename), minimizing corruption risk on interruption. When a key is not yet present in memory, lookups can fall back to the local cache. This allows devices to continue operating with the last known configuration during broker outages or network interruptions.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for development and contribution guidelines.

## License

MIT
