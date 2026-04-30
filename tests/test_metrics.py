"""Tests for the Prometheus metrics module."""

from __future__ import annotations

from edgesync.metrics import MetricsStore


def test_record_sync_increments_counter() -> None:
    store = MetricsStore("pi-1")
    store.record_sync("flask_port")
    store.record_sync("flask_port")

    output = store.render()

    assert 'edgesync_syncs_total{device_id="pi-1",key="flask_port"} 2' in output


def test_hook_error_counter() -> None:
    store = MetricsStore("pi-1")
    store.record_hook_error("bad_key")

    output = store.render()

    assert 'edgesync_hook_errors_total{device_id="pi-1",key="bad_key"} 1' in output


def test_cache_keys_gauge() -> None:
    store = MetricsStore("pi-1")
    store.set_cache_keys(7)

    output = store.render()

    assert 'edgesync_cache_keys{device_id="pi-1"} 7' in output


def test_render_includes_help_and_type_lines() -> None:
    store = MetricsStore("pi-1")

    output = store.render()

    assert "# HELP edgesync_syncs_total" in output
    assert "# TYPE edgesync_syncs_total counter" in output


def test_last_sync_timestamp_present_after_sync() -> None:
    store = MetricsStore("pi-1")
    store.record_sync("k")

    output = store.render()

    assert "edgesync_last_sync_timestamp" in output
