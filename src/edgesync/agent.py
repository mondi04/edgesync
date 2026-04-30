"""Agent runtime for edgesync.

The Agent connects to an MQTT broker, listens for SyncPayload messages,
maintains an in-memory state with an on-disk cache, and dispatches
hooks when values change.
"""

from __future__ import annotations

import json
import hashlib
import logging
import hmac as _hmac
import ssl
import threading
import time
from typing import Any, Dict, Optional
from urllib.parse import urlparse

import anyio
import paho.mqtt.client as mqtt

from .config import DeviceConfig, SyncAck, SyncPayload
from .hooks import SyncHook
from .metrics import MetricsStore, start_metrics_server

logger = logging.getLogger(__name__)


class Agent:
    """Runs on an edge device and synchronises config via MQTT.

    Args:
        config: DeviceConfig instance describing broker and behaviour.
        hooks: Optional SyncHook registry that will be triggered on changes.
    """

    def __init__(self, config: DeviceConfig, hooks: Optional[SyncHook] = None) -> None:
        self.config = config
        self.hooks = hooks

        # Initialize state and threading primitives
        self._state: Dict[str, Any] = {}
        self._versions: Dict[str, int] = {}
        self._schemas: Dict[str, Any] = {}
        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._connected = threading.Event()
        self._metrics: Optional[MetricsStore] = None

        # Cache file
        self._cache_path = self.config.cache_path.expanduser()

        # MQTT client (use paho callback API v2)
        self._client = mqtt.Client(
            client_id=self.config.device_id,
            callback_api_version=getattr(mqtt, "CallbackAPIVersion").VERSION2,
        )
        if self.config.broker_url.startswith("mqtts://") or self.config.ca_cert is not None or self.config.client_cert is not None or self.config.client_key is not None:
            self._client.tls_set(
                ca_certs=str(self.config.ca_cert) if self.config.ca_cert else None,
                certfile=str(self.config.client_cert) if self.config.client_cert else None,
                keyfile=str(self.config.client_key) if self.config.client_key else None,
                tls_version=ssl.PROTOCOL_TLS_CLIENT,
            )
        if self.config.username is not None:
            self._client.username_pw_set(self.config.username, self.config.password)
        if self.config.lwt_enabled:
            prefix = self.config.topic_prefix.rstrip("/")
            self._client.will_set(
                topic=f"{prefix}/status/{self.config.device_id}",
                payload=self.config.lwt_payload,
                qos=1,
                retain=True,
            )
        self._client.on_message = self._on_message
        self._client.on_connect = self._on_connect
        self._client.on_disconnect = self._on_disconnect

        # Load existing cache into memory
        try:
            self._state = self._load_cache()
        except Exception:
            self._state = {}

        if self.config.metrics_port is not None:
            self._metrics = MetricsStore(self.config.device_id)
            start_metrics_server(self.config.metrics_port, self._metrics)

    # Public API
    def start(self) -> None:
        """Start the agent and block until `stop()` is called.

        The method manages connection and reconnection loops and subscribes
        to the broadcast and device-specific topics.
        """
        broker_host, broker_port = self._parse_broker(self.config.broker_url)

        # Start network loop
        try:
            self._client.connect(broker_host, broker_port)
            self._client.loop_start()
        except Exception as exc:
            logger.exception("Initial MQTT connect failed: %s", exc)

        # Main loop: attempt reconnection when disconnected
        while not self._stop_event.is_set():
            if not self._connected.is_set():
                try:
                    logger.info("Attempting MQTT reconnect to %s:%s", broker_host, broker_port)
                    self._client.reconnect()
                except Exception:
                    # Sleep before next attempt
                    time.sleep(self.config.reconnect_interval)
                    continue
            # Wait a short period to allow callbacks to run
            self._stop_event.wait(0.5)

        # Stop requested: perform graceful shutdown
        try:
            self._client.disconnect()
            self._client.loop_stop()
        finally:
            self._save_cache()

    async def start_async(self) -> None:
        """Async wrapper around `start()` that runs it in a thread.

        This allows starting the agent from an asyncio program without
        blocking the event loop.
        """
        await anyio.to_thread.run_sync(self.start)

    def stop(self) -> None:
        """Signal the agent to stop and save cache.

        This method returns immediately; `start()` will complete shortly
        afterwards.
        """
        self._stop_event.set()

    def get(self, key: str, default: Any = None) -> Any:
        """Return the in-memory value for `key`, falling back to cache file.

        The method is thread-safe.
        """
        with self._lock:
            if key in self._state:
                return self._state[key]

        # Not in memory: try loading from cache on disk
        cache = self._load_cache()
        return cache.get(key, default)

    def get_all(self) -> Dict[str, Any]:
        """Return a shallow copy of the full in-memory state.

        The method is thread-safe.
        """
        with self._lock:
            return dict(self._state)

    def snapshot(self) -> Dict[str, Any]:
        """Return state merged with on-disk cache.

        Disk values fill in missing keys, while in-memory state wins for keys
        currently held by the agent.
        """
        disk = self._load_cache()
        with self._lock:
            return {**disk, **self._state}

    def register_schema(self, key: str, model: Any) -> None:
        """Register a Pydantic model for incoming payload validation."""
        self._schemas[key] = model

    # Internal helpers
    def _on_connect(self, client, userdata, flags, rc, properties=None) -> None:  # type: ignore[no-untyped-def]
        """Paho on_connect callback: subscribe to topics.

        Sets the connected event so the main loop stops attempting reconnects.
        """
        logger.info("Connected to MQTT broker (rc=%s)", rc)
        self._connected.set()

        prefix = self.config.topic_prefix.rstrip("/")
        try:
            client.subscribe(f"{prefix}/broadcast", qos=self.config.qos)
            client.subscribe(f"{prefix}/device/{self.config.device_id}", qos=self.config.qos)
            client.subscribe(f"{prefix}/ping", qos=self.config.qos)
        except Exception:
            logger.exception("Failed to subscribe to topics")

        if self.config.lwt_enabled:
            try:
                self._client.publish(
                    f"{prefix}/status/{self.config.device_id}",
                    "online",
                    qos=1,
                    retain=True,
                )
            except Exception:
                logger.exception("Failed to publish online status")

    def _on_disconnect(self, client, userdata, disconnect_flags, reason_code, properties=None) -> None:  # type: ignore[no-untyped-def]
        """Paho on_disconnect callback: mark disconnected and log."""
        logger.warning("Disconnected from MQTT (rc=%s)", reason_code)
        self._connected.clear()

    def _on_message(self, client, userdata, message) -> None:  # type: ignore[no-untyped-def]
        """Handle incoming MQTT messages, update state and run hooks.

        The message payload is expected to be JSON matching `SyncPayload`.
        """
        try:
            payload_text = message.payload.decode("utf-8")
            data = json.loads(payload_text)
        except Exception as exc:
            logger.exception("Failed to decode incoming message: %s", exc)
            return

        prefix = self.config.topic_prefix.rstrip("/")

        if message.topic == f"{prefix}/ping":
            with self._lock:
                key_count = len(self._state)
            cache_age_seconds: Optional[float] = None
            if self._cache_path.exists():
                try:
                    cache_age_seconds = round(time.time() - self._cache_path.stat().st_mtime, 1)
                except Exception:
                    cache_age_seconds = None

            pong_payload = json.dumps(
                {
                    "ts": int(time.time()),
                    "key_count": key_count,
                    "cache_age_seconds": cache_age_seconds,
                }
            )
            try:
                self._client.publish(f"{prefix}/pong/{self.config.device_id}", pong_payload)
            except Exception:
                logger.exception("Failed to publish pong for ping topic")
            return

        if self.config.signing_key:
            sig = data.pop("sig", None)
            if not sig:
                logger.warning(
                    "Dropping unsigned payload for key %s (signing_key configured)",
                    data.get("key"),
                )
                return
            raw = json.dumps(data, separators=(",", ":"), sort_keys=True)
            expected = _hmac.new(
                self.config.signing_key.encode("utf-8"),
                raw.encode("utf-8"),
                hashlib.sha256,
            ).hexdigest()
            if not _hmac.compare_digest(sig, expected):
                logger.warning("Dropping payload with invalid signature for key %s", data.get("key"))
                return

        try:
            sp = SyncPayload.from_dict(data)
        except Exception as exc:
            logger.exception("Invalid SyncPayload received: %s", exc)
            return

        # Check targets: empty == broadcast
        if sp.targets and self.config.device_id not in sp.targets:
            return

        if sp.key in self._schemas:
            try:
                model = self._schemas[sp.key]
                if isinstance(sp.value, dict):
                    model.model_validate(sp.value)
                else:
                    model.model_validate({"value": sp.value})
            except Exception as exc:
                logger.warning("Schema validation rejected payload for key %s: %s", sp.key, exc)
                return

        with self._lock:
            current_version = self._versions.get(sp.key, 0)
            if sp.version <= current_version:
                logger.debug(
                    "Skipping stale payload for key %s (v%s <= v%s)",
                    sp.key,
                    sp.version,
                    current_version,
                )
                return

            old = self._state.get(sp.key)
            self._versions[sp.key] = sp.version
            self._state[sp.key] = sp.value

        # Update state and persist cache
        try:
            self._save_cache()
        except Exception:
            logger.exception("Failed to save cache after update")

        if self._metrics:
            with self._lock:
                cache_key_count = len(self._state)
            self._metrics.record_sync(sp.key)
            self._metrics.set_cache_keys(cache_key_count)

        # Trigger hooks (best-effort)
        ack_success = True
        ack_error: Optional[str] = None
        if self.hooks:
            try:
                errors = self.hooks.trigger(sp.key, old, sp.value)
                if errors:
                    ack_success = False
                    ack_error = str(errors[0])
            except Exception as exc:
                ack_success = False
                ack_error = str(exc)
                logger.exception("Hooks triggered exception for key %s", sp.key)

        if self._metrics and not ack_success:
            self._metrics.record_hook_error(sp.key)

        ack = SyncAck(
            key=sp.key,
            version=sp.version,
            device_id=self.config.device_id,
            success=ack_success,
            error=ack_error,
        )
        prefix = self.config.topic_prefix.rstrip("/")
        try:
            self._client.publish(
                f"{prefix}/ack/{self.config.device_id}",
                ack.model_dump_json(),
            )
        except Exception:
            logger.exception("Failed to publish ACK for key %s", sp.key)

    def _load_cache(self) -> Dict[str, Any]:
        """Load the JSON cache from disk, supporting legacy and envelope formats.

        Returns an empty dict if the cache file is missing or corrupt.
        """
        try:
            if not self._cache_path.exists():
                return {}
            text = self._cache_path.read_text(encoding="utf-8")
            if not text.strip():
                return {}
            data = json.loads(text)
            if isinstance(data, dict) and data.get("schema_version") == 1:
                state = data.get("state", {})
                return state if isinstance(state, dict) else {}
            if isinstance(data, dict):
                return data
            return {}
        except Exception:
            logger.exception("Failed to load cache from %s", self._cache_path)
            return {}

    def _save_cache(self) -> None:
        """Atomically write the in-memory state using the versioned envelope format."""
        try:
            with self._lock:
                state = dict(self._state)

            envelope = {
                "schema_version": 1,
                "device_id": self.config.device_id,
                "updated_at": int(time.time()),
                "state": state,
            }
            parent = self._cache_path.parent
            parent.mkdir(parents=True, exist_ok=True)
            tmp = self._cache_path.with_name(self._cache_path.name + ".tmp")
            tmp.write_text(json.dumps(envelope, indent=2), encoding="utf-8")
            tmp.replace(self._cache_path)
        except Exception:
            logger.exception("Failed to write cache to %s", self._cache_path)

    @staticmethod
    def _parse_broker(broker_url: str) -> tuple[str, int]:
        """Parse a broker URL like mqtt://host:port and return (host, port)."""
        parsed = urlparse(broker_url)
        host = parsed.hostname or "localhost"
        port = parsed.port or (8883 if parsed.scheme == "mqtts" else 1883)
        return host, port
