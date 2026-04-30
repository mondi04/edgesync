from __future__ import annotations

from pathlib import Path
from typing import Any, List, Optional, Literal
import time

from pydantic import Field, ConfigDict, field_validator
from pydantic import BaseModel


class DeviceConfig(BaseModel):
    """Configuration for a single edge device (agent).

    Fields
    - device_id: Unique identifier for the device (required).
    - broker_url: MQTT broker URL (e.g. "mqtt://192.168.1.10:1883").
    - topic_prefix: Topic prefix used for all edgesync topics.
    - offline_cache: Whether to keep an on-disk cache when offline.
    - cache_path: Filesystem path used for offline cache storage.
    - reconnect_interval: Seconds between reconnect attempts.
    - log_level: Logging level used by the agent.
    """

    model_config = ConfigDict(frozen=False, validate_assignment=True)

    device_id: str = Field(..., description="Unique identifier for the device")
    broker_url: str = Field(..., description='MQTT broker URL, e.g. "mqtt://192.168.1.10:1883"')
    topic_prefix: str = Field("edgesync", description="Topic prefix used for edgesync messages")
    offline_cache: bool = Field(True, description="Enable on-disk caching while offline")
    cache_path: Path = Field(default_factory=lambda: Path("~/.edgesync/cache").expanduser(), description="Path to store offline cache files")
    reconnect_interval: float = Field(5.0, description="Reconnect interval in seconds")
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = Field("INFO", description="Logging level")
    ca_cert: Optional[Path] = Field(None, description="Path to CA certificate for TLS")
    client_cert: Optional[Path] = Field(None, description="Path to client certificate")
    client_key: Optional[Path] = Field(None, description="Path to client private key")
    username: Optional[str] = Field(None, description="MQTT broker username")
    password: Optional[str] = Field(None, description="MQTT broker password")
    lwt_enabled: bool = Field(True, description="Publish LWT when connection drops")
    lwt_payload: str = Field("offline", description="LWT payload string")
    qos: Literal[0, 1] = Field(0, description="MQTT QoS level for this device")
    metrics_port: Optional[int] = Field(None, description="Expose Prometheus metrics on this port")
    signing_key: Optional[str] = Field(None, description="Shared HMAC-SHA256 key for payload signing")

    @field_validator("broker_url")
    @classmethod
    def _validate_broker_url(cls, v: str) -> str:
        """Ensure that the broker URL contains a scheme and hostname."""
        from urllib.parse import urlparse

        parsed = urlparse(v)
        if not parsed.scheme or not parsed.hostname:
            raise ValueError("broker_url must be a valid URL, e.g. 'mqtt://host:1883'")
        return v


class FleetConfig(BaseModel):
    """Configuration that applies to a fleet of devices.

    Fields
    - broker_url: MQTT broker URL used by the fleet manager.
    - topic_prefix: Topic prefix used for fleet-wide messaging.
    - default_targets: Default target device ids; empty list means broadcast to all.
    """

    model_config = ConfigDict(frozen=False, validate_assignment=True)

    broker_url: str = Field(..., description='MQTT broker URL for the fleet')
    topic_prefix: str = Field("edgesync", description="Topic prefix used for fleet messages")
    default_targets: List[str] = Field(default_factory=list, description="Default targets for sync operations; empty = broadcast to all")
    broker_urls: List[str] = Field(default_factory=list, description="Fallback broker URLs tried after broker_url")
    ca_cert: Optional[Path] = Field(None, description="Path to CA certificate for TLS")
    client_cert: Optional[Path] = Field(None, description="Path to client certificate")
    client_key: Optional[Path] = Field(None, description="Path to client private key")
    username: Optional[str] = Field(None, description="MQTT broker username")
    password: Optional[str] = Field(None, description="MQTT broker password")
    qos: Literal[0, 1] = Field(0, description="Default QoS for fleet publish operations")
    signing_key: Optional[str] = Field(None, description="Shared HMAC-SHA256 key for payload signing")

    @field_validator("broker_url")
    @classmethod
    def _validate_broker_url(cls, v: str) -> str:
        """Validate fleet broker_url similarly to DeviceConfig."""
        from urllib.parse import urlparse

        parsed = urlparse(v)
        if not parsed.scheme or not parsed.hostname:
            raise ValueError("broker_url must be a valid URL, e.g. 'mqtt://host:1883'")
        return v


class SyncPayload(BaseModel):
    """Payload describing a single key/value sync operation.

    Fields
    - key: The configuration key being synced.
    - value: The value to sync (may be any JSON-compatible type).
    - version: Integer unix timestamp representing the version; auto-set if not provided.
    - source: The originating device_id.
    - targets: List of target device_ids; empty means all devices.
    """

    model_config = ConfigDict(frozen=False, validate_assignment=True)

    key: str = Field(..., description="Configuration key being synced")
    value: Any = Field(..., description="Value to sync; may be any JSON-compatible type")
    version: int = Field(default_factory=lambda: int(time.time()), description="Unix timestamp version; auto-set if omitted")
    source: str = Field(..., description="Device id of the message sender")
    targets: List[str] = Field(default_factory=list, description="Target device ids; empty = all devices")
    qos: Literal[0, 1] = Field(0, description="MQTT QoS level for this payload")

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "SyncPayload":
        """Create and validate a SyncPayload from a plain dictionary.

        This helper runs full model validation and will raise on invalid data.
        """
        return cls.model_validate(data)


class SyncAck(BaseModel):
    """Acknowledgement for a sync operation from a device.

    Fields
    - key: The configuration key that was synced.
    - version: The version that was applied/acknowledged.
    - device_id: The device sending the acknowledgement.
    - success: Whether the operation succeeded.
    - error: Optional error message when success is False.
    """

    model_config = ConfigDict(frozen=False, validate_assignment=True)

    key: str = Field(..., description="Configuration key this ack refers to")
    version: int = Field(..., description="Version (unix timestamp) acknowledged")
    device_id: str = Field(..., description="Device id sending the acknowledgement")
    success: bool = Field(..., description="Whether the operation succeeded")
    error: Optional[str] = Field(None, description="Optional error message when success is False")

