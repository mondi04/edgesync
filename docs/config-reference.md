# Config Reference

## DeviceConfig

| Field | Type | Default | Description |
|---|---|---|---|
| `device_id` | `str` | required | Unique identifier for the device. |
| `broker_url` | `str` | required | MQTT broker URL, for example `mqtt://localhost:1883`. |
| `topic_prefix` | `str` | `"edgesync"` | Prefix used for all MQTT topics. |
| `offline_cache` | `bool` | `True` | Enable on-disk caching while the broker is unavailable. |
| `cache_path` | `Path` | `~/.edgesync/cache` | Path to the local cache file. |
| `reconnect_interval` | `float` | `5.0` | Seconds between reconnect attempts. |
| `log_level` | `Literal["DEBUG", "INFO", "WARNING", "ERROR"]` | `"INFO"` | Logging level for the agent. |
| `ca_cert` | `Optional[Path]` | `None` | Path to the CA certificate for TLS. |
| `client_cert` | `Optional[Path]` | `None` | Path to the client certificate. |
| `client_key` | `Optional[Path]` | `None` | Path to the client private key. |
| `username` | `Optional[str]` | `None` | MQTT broker username. |
| `password` | `Optional[str]` | `None` | MQTT broker password. |
| `lwt_enabled` | `bool` | `True` | Publish a last-will message when the connection drops. |
| `lwt_payload` | `str` | `"offline"` | Payload string for the last-will message. |
| `qos` | `Literal[0, 1]` | `0` | QoS level used for device subscriptions. |
| `metrics_port` | `Optional[int]` | `None` | Expose Prometheus metrics on this TCP port. |

## FleetConfig

| Field | Type | Default | Description |
|---|---|---|---|
| `broker_url` | `str` | required | MQTT broker URL used by the fleet controller. |
| `topic_prefix` | `str` | `"edgesync"` | Prefix used for fleet-wide MQTT topics. |
| `default_targets` | `List[str]` | `[]` | Default device IDs for targeted pushes. |
| `ca_cert` | `Optional[Path]` | `None` | Path to the CA certificate for TLS. |
| `client_cert` | `Optional[Path]` | `None` | Path to the client certificate. |
| `client_key` | `Optional[Path]` | `None` | Path to the client private key. |
| `username` | `Optional[str]` | `None` | MQTT broker username. |
| `password` | `Optional[str]` | `None` | MQTT broker password. |
| `qos` | `Literal[0, 1]` | `0` | Default QoS level for fleet publish operations. |

## Notes

- `DeviceConfig` applies to a single agent process.
- `FleetConfig` applies to the control machine that publishes changes.
- Both models are Pydantic models, so they validate inputs on construction.
- Paths are stored as `Path` objects and are expanded relative to the current user.
