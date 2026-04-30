"""Fleet control utilities for edgesync.

The Fleet class runs on a control machine and publishes SyncPayloads to
edge devices via MQTT. It can optionally wait for acknowledgements and
query live devices.
"""

from __future__ import annotations

import json
import logging
import hashlib
import hmac as _hmac
import ssl
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Type

import paho.mqtt.client as mqtt
from pydantic import BaseModel

from .config import FleetConfig, SyncAck, SyncPayload

logger = logging.getLogger(__name__)


@dataclass
class DeviceStatus:
    """Status snapshot for a single device."""

    device_id: str
    online: bool
    last_seen: Optional[float]
    key_count: int
    cache_age_seconds: Optional[float]


class Fleet:
    """Publish configuration updates to a fleet of edge devices via MQTT.

    Args:
        config: FleetConfig describing broker and topic prefix.
    """

    def __init__(self, config: FleetConfig) -> None:
        self.config = config
        self._client: Optional[mqtt.Client] = None
        self._lock = threading.Lock()
        self._connected = threading.Event()
        self._broker_index = 0

        # Ack waiting state
        self._ack_events: Dict[str, threading.Event] = {}
        self._ack_results: Dict[str, bool] = {}

        # Devices discovered via ping/pong
        self._devices_lock = threading.Lock()
        self._seen_devices: set[str] = set()
        self._pong_data: Dict[str, Dict[str, Any]] = {}
        self._schemas: Dict[str, Type[BaseModel]] = {}

    def register_schema(self, key: str, model: Type[BaseModel]) -> None:
        """Register a Pydantic model for validating values under `key`."""
        self._schemas[key] = model

    # Connection management
    def connect(self) -> None:
        """Create and connect the internal MQTT client.

        This is idempotent: calling multiple times will reuse an existing
        connection.
        """
        if self._client is not None:
            return

        brokers = self._broker_candidates()
        if not brokers:
            raise ValueError("No MQTT brokers configured")

        start_index = self._broker_index % len(brokers)
        last_exc: Optional[Exception] = None
        for offset in range(len(brokers)):
            broker_url = brokers[(start_index + offset) % len(brokers)]
            client = mqtt.Client(
                callback_api_version=getattr(mqtt, "CallbackAPIVersion").VERSION2,
            )
            if broker_url.startswith("mqtts://") or self.config.ca_cert is not None or self.config.client_cert is not None or self.config.client_key is not None:
                client.tls_set(
                    ca_certs=str(self.config.ca_cert) if self.config.ca_cert else None,
                    certfile=str(self.config.client_cert) if self.config.client_cert else None,
                    keyfile=str(self.config.client_key) if self.config.client_key else None,
                    tls_version=ssl.PROTOCOL_TLS_CLIENT,
                )
            if self.config.username is not None:
                client.username_pw_set(self.config.username, self.config.password)
            client.on_message = self._on_message
            client.on_connect = self._on_connect
            client.on_disconnect = self._on_disconnect

            host, port = self._parse_broker(broker_url)
            try:
                client.connect(host, port)
                client.loop_start()
            except Exception as exc:
                logger.exception("Failed to connect MQTT to %s:%s", host, port)
                last_exc = exc
                continue

            self._client = client
            self._broker_index = (start_index + offset) % len(brokers)
            return

        if last_exc is not None:
            raise last_exc
        raise ConnectionError("Unable to connect to any configured MQTT broker")

    def disconnect(self) -> None:
        """Disconnect and stop the MQTT client."""
        if not self._client:
            return
        try:
            self._client.disconnect()
            self._client.loop_stop()
        finally:
            self._client = None
            brokers = self._broker_candidates()
            if brokers:
                self._broker_index = (self._broker_index + 1) % len(brokers)

    def __enter__(self) -> "Fleet":
        self.connect()
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self.disconnect()

    # Publishing
    def push(self, key: str, value: Any, targets: Optional[List[str]] = None, wait_ack: bool = False, timeout: float = 10.0, retain: bool = False) -> Dict[str, bool]:
        """Publish `value` under `key` to `targets` or broadcast when targets is None/empty.

        If `wait_ack` is True the method waits up to `timeout` seconds for
        acknowledgements from each target and returns a mapping of device_id->success.
        When `wait_ack` is False an empty dict is returned.
        Use `retain=True` for baseline config so newly joining agents receive it immediately.
        """
        if not self._client:
            self.connect()
        client = self._client
        assert client is not None

        if key in self._schemas:
            model_cls = self._schemas[key]
            try:
                if isinstance(value, dict):
                    model_cls.model_validate(value)
                else:
                    model_cls.model_validate({"value": value})
            except Exception as exc:
                raise ValueError(f"Schema validation failed for key '{key}': {exc}") from exc

        sp = SyncPayload(key=key, value=value, source="fleet", targets=targets or [], qos=self.config.qos)
        payload_data = json.loads(sp.model_dump_json())
        payload_json = json.dumps(payload_data, separators=(",", ":"), sort_keys=True)

        if self.config.signing_key:
            signature = _hmac.new(self.config.signing_key.encode("utf-8"), payload_json.encode("utf-8"), hashlib.sha256).hexdigest()
            payload_data["sig"] = signature
            payload_json = json.dumps(payload_data)

        prefix = self.config.topic_prefix.rstrip("/")

        # Determine targets: empty targets -> broadcast
        if not sp.targets:
            topic = f"{prefix}/broadcast"
            try:
                client.publish(topic, payload_json, qos=sp.qos, retain=retain)
            except Exception:
                logger.exception("Failed to publish broadcast payload")
            return {}

        # Publish to each explicit target
        for t in sp.targets:
            topic = f"{prefix}/device/{t}"
            try:
                client.publish(topic, payload_json, qos=sp.qos, retain=retain)
            except Exception:
                logger.exception("Failed to publish payload to %s", t)

        # If waiting for acks, subscribe and wait
        if not wait_ack:
            return {}

        # Prepare ack events
        with self._lock:
            self._ack_events = {t: threading.Event() for t in sp.targets}
            self._ack_results = {}

        # Subscribe to ack topic
        ack_topic = f"{prefix}/ack/#"
        try:
            client.subscribe(ack_topic, qos=sp.qos)
        except Exception:
            logger.exception("Failed to subscribe to ack topic")

        deadline = time.time() + timeout
        for device_id, ev in list(self._ack_events.items()):
            remaining = max(0.0, deadline - time.time())
            ev.wait(remaining)

        # Unsubscribe ack topic
        try:
            client.unsubscribe(ack_topic)
        except Exception:
            logger.exception("Failed to unsubscribe ack topic")

        # Build results
        with self._lock:
            results = {d: bool(self._ack_results.get(d, False)) for d in sp.targets}
            # Clear ack state
            self._ack_events = {}
            self._ack_results = {}

        return results

    def push_file(self, path: str | Path, key: Optional[str] = None, targets: Optional[List[str]] = None) -> Dict[str, bool]:
        """Read a JSON or simple YAML file and push its contents.

        If `key` is provided the entire file content is pushed under that key.
        If `key` is omitted and the file contains a top-level mapping, each
        top-level entry is pushed as a separate key.

        Note: YAML support is intentionally lightweight and supports simple
        top-level mappings with `key: value` lines. For full YAML support,
        install PyYAML and call `yaml.safe_load` yourself and use `push()`.
        """
        p = Path(path)
        if not p.exists():
            raise FileNotFoundError(p)

        text = p.read_text(encoding="utf-8")
        data: Any
        if p.suffix.lower() == ".json":
            data = json.loads(text)
        else:
            # Try JSON first (YAML is a superset); otherwise parse simple YAML
            try:
                data = json.loads(text)
            except Exception:
                # Simple YAML parser: top-level mapping only
                mapping: Dict[str, Any] = {}
                for line in text.splitlines():
                    line = line.strip()
                    if not line or line.startswith("#"):
                        continue
                    if ":" not in line:
                        continue
                    k, v = line.split(":", 1)
                    k = k.strip()
                    v = v.strip().strip('"\'')
                    mapping[k] = v
                data = mapping

        results: Dict[str, bool] = {}
        if key is not None:
            results = self.push(key, data, targets=targets)
        else:
            if not isinstance(data, dict):
                # Push whole file under filename key
                fname_key = p.stem
                results = self.push(fname_key, data, targets=targets)
            else:
                for k, v in data.items():
                    self.push(k, v, targets=targets)

        return results

    def devices(self, timeout: float = 3.0) -> List[str]:
        """Publish a ping and collect pong responses for `timeout` seconds.

        Returns a list of device_ids that responded.
        """
        if not self._client:
            self.connect()
        client = self._client
        assert client is not None

        prefix = self.config.topic_prefix.rstrip("/")
        ping_topic = f"{prefix}/ping"
        pong_topic = f"{prefix}/pong/#"

        # Clear previous seen devices
        with self._devices_lock:
            self._seen_devices.clear()
            self._pong_data.clear()

        try:
            client.subscribe(pong_topic, qos=0)
        except Exception:
            logger.exception("Failed to subscribe to pong topic")

        # Publish a simple ping payload with timestamp
        ping_payload = json.dumps({"ts": int(time.time())})
        try:
            client.publish(ping_topic, ping_payload, qos=0)
        except Exception:
            logger.exception("Failed to publish ping")

        time.sleep(timeout)

        try:
            client.unsubscribe(pong_topic)
        except Exception:
            logger.exception("Failed to unsubscribe from pong topic")

        with self._devices_lock:
            return list(self._seen_devices)

    def status(self, timeout: float = 3.0) -> List[DeviceStatus]:
        """Ping all devices and return their status snapshots."""
        self.devices(timeout=timeout)

        with self._devices_lock:
            return [
                DeviceStatus(
                    device_id=device_id,
                    online=True,
                    last_seen=pong.get("ts"),
                    key_count=pong.get("key_count", 0),
                    cache_age_seconds=pong.get("cache_age_seconds"),
                )
                for device_id, pong in self._pong_data.items()
            ]

    # MQTT callbacks
    def _on_connect(self, client: Any, userdata: Any, flags: Any, rc: int, properties: Any = None) -> None:
        logger.info("Fleet connected to MQTT (rc=%s)", rc)
        self._connected.set()

    def _on_disconnect(self, client: Any, userdata: Any, disconnect_flags: Any, reason_code: Any, properties: Any = None) -> None:
        logger.warning("Fleet disconnected from MQTT (rc=%s)", reason_code)
        self._connected.clear()

    def _on_message(self, client: Any, userdata: Any, message: Any) -> None:
        topic = message.topic
        try:
            payload_text = message.payload.decode("utf-8")
        except Exception:
            logger.exception("Failed to decode message payload on %s", topic)
            return

        prefix = self.config.topic_prefix.rstrip("/")

        # Ack messages: {prefix}/ack/{device_id}
        if topic.startswith(f"{prefix}/ack/"):
            try:
                ack = SyncAck.model_validate_json(payload_text)
            except Exception:
                logger.exception("Failed to parse SyncAck from topic %s", topic)
                return

            device_id = ack.device_id
            with self._lock:
                self._ack_results[device_id] = bool(ack.success)
                ev = self._ack_events.get(device_id)
                if ev:
                    ev.set()

            return

        # Pong messages: {prefix}/pong/{device_id} -> payload may be JSON
        if topic.startswith(f"{prefix}/pong/"):
            device_id = topic.split("/", 2)[-1]
            try:
                pong_data = json.loads(payload_text)
            except Exception:
                pong_data = {}
            with self._devices_lock:
                self._seen_devices.add(device_id)
                self._pong_data[device_id] = {
                    "ts": pong_data.get("ts", time.time()),
                    "key_count": pong_data.get("key_count", 0),
                    "cache_age_seconds": pong_data.get("cache_age_seconds"),
                }
            return

    def _broker_candidates(self) -> List[str]:
        """Return broker_url followed by broker_urls, deduplicated in order."""
        brokers: List[str] = []
        for broker_url in [self.config.broker_url, *self.config.broker_urls]:
            if broker_url not in brokers:
                brokers.append(broker_url)
        return brokers

    @staticmethod
    def _parse_broker(broker_url: str) -> tuple[str, int]:
        from urllib.parse import urlparse

        parsed = urlparse(broker_url)
        host = parsed.hostname or "localhost"
        port = parsed.port or (8883 if parsed.scheme == "mqtts" else 1883)
        return host, port
