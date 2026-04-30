"""Minimal Prometheus text-format metrics server for edgesync agents.

Activated by setting DeviceConfig.metrics_port to a port number.
Uses only stdlib - no prometheus_client dependency.
"""

from __future__ import annotations

import http.server
import logging
import threading
import time
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)

_METRIC_HELP: Dict[str, str] = {
    "edgesync_syncs_total": "Total successful syncs by key",
    "edgesync_hook_errors_total": "Total hook errors by key",
    "edgesync_last_sync_timestamp": "Unix timestamp of last sync",
    "edgesync_cache_keys": "Number of keys in local cache",
}

_METRIC_TYPE: Dict[str, str] = {
    "edgesync_syncs_total": "counter",
    "edgesync_hook_errors_total": "counter",
    "edgesync_last_sync_timestamp": "gauge",
    "edgesync_cache_keys": "gauge",
}


class MetricsStore:
    """Thread-safe in-memory store for Prometheus metrics."""

    def __init__(self, device_id: str) -> None:
        self.device_id = device_id
        self._lock = threading.Lock()
        self._syncs: Dict[str, int] = {}
        self._hook_errors: Dict[str, int] = {}
        self._last_sync: Optional[float] = None
        self._cache_keys: int = 0

    def record_sync(self, key: str) -> None:
        """Record a successful sync for `key`."""
        with self._lock:
            self._syncs[key] = self._syncs.get(key, 0) + 1
            self._last_sync = time.time()

    def record_hook_error(self, key: str) -> None:
        """Record a hook error for `key`."""
        with self._lock:
            self._hook_errors[key] = self._hook_errors.get(key, 0) + 1

    def set_cache_keys(self, count: int) -> None:
        """Update the number of keys stored in the local cache."""
        with self._lock:
            self._cache_keys = count

    def render(self) -> str:
        """Render all metrics in Prometheus text format 0.0.4."""
        with self._lock:
            syncs = dict(self._syncs)
            errors = dict(self._hook_errors)
            last_sync = self._last_sync
            cache_keys = self._cache_keys
            device_id = self.device_id

        lines: list[str] = []

        def _header(name: str) -> None:
            lines.append(f"# HELP {name} {_METRIC_HELP[name]}")
            lines.append(f"# TYPE {name} {_METRIC_TYPE[name]}")

        _header("edgesync_syncs_total")
        for key, count in syncs.items():
            lines.append(f'edgesync_syncs_total{{device_id="{device_id}",key="{key}"}} {count}')

        _header("edgesync_hook_errors_total")
        for key, count in errors.items():
            lines.append(f'edgesync_hook_errors_total{{device_id="{device_id}",key="{key}"}} {count}')

        _header("edgesync_last_sync_timestamp")
        if last_sync is not None:
            lines.append(f'edgesync_last_sync_timestamp{{device_id="{device_id}"}} {last_sync:.3f}')

        _header("edgesync_cache_keys")
        lines.append(f'edgesync_cache_keys{{device_id="{device_id}"}} {cache_keys}')

        lines.append("")
        return "\n".join(lines)


class _MetricsHandler(http.server.BaseHTTPRequestHandler):
    """HTTP handler that serves metrics in Prometheus text format."""

    store: MetricsStore

    def do_GET(self) -> None:  # noqa: N802
        if self.path not in ("/metrics", "/"):
            self.send_response(404)
            self.end_headers()
            return

        body = self.store.render().encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; version=0.0.4; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt: str, *args: Any) -> None:
        logger.debug("metrics: " + fmt, *args)


def start_metrics_server(port: int, store: MetricsStore) -> threading.Thread:
    """Start a daemon HTTP server exposing Prometheus metrics on `port`."""

    class Handler(_MetricsHandler):
        pass

    Handler.store = store
    server = http.server.HTTPServer(("", port), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True, name="edgesync-metrics")
    thread.start()
    logger.info("Metrics server started on :%s/metrics", port)
    return thread
