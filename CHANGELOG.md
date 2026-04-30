# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [1.0.0] - 2026-04-30

### Added
- MkDocs Material documentation site with installation, quickstart, config, hooks, CLI, security, and performance pages.
- Benchmark suite for 1,000-key push/receive, 10,000 cache writes, and 100-agent fan-out.
- CONTRIBUTING guide and an optional Codecov gate in CI.
- Multi-broker failover for Fleet with primary and fallback broker URLs.
- Release metadata bumped to `1.0.0`.

## [0.5.0] - 2026-04-30

### Added
- CLI entrypoint with `push`, `status`, `devices`, and `cache` commands.
- TOML config loader with first-wins search order and Python 3.10 fallback support.
- Minimal Prometheus metrics server and runtime counters.
- Webhook hook helper with optional HMAC signing.
- Per-key schema validation for Fleet and Agent payloads.
- Signed payload support with shared HMAC keys.

### Changed
- Fleet and Agent now support TLS, username/password auth, QoS, retain, and LWT configuration.
- Fleet status discovery now reports live device information from pong responses.

## [0.2.0] - 2026-04-30

### Added
- Core MQTT sync primitives for Agent and Fleet, including broadcast, device, ack, ping, and pong topics.
- Atomic cache writes with a versioned on-disk envelope.
- Async hook dispatch with `run_coroutine_threadsafe`.

### Fixed
- Add missing `import asyncio` in `agent.py` (BUG-001).
- Correct paho v2 `on_disconnect` callback signature in `agent.py` and `fleet.py`.
- Simplify atomic cache tmp-path logic in `Agent._save_cache()`.
- Patch all `mqtt.Client` import paths in the test mock fixture.

### Changed
- Rewrite `test_push_wait_ack_returns_per_device_success_map` without fragile
  `threading.Event.wait` monkeypatching

## [0.1.0] - 2026-04-30

### Added

- Initial release
- Agent class for edge devices with MQTT sync and local caching
- Fleet class for pushing config from control machine
- SyncHook system with built-in helpers (`restart_service`, `write_env_file`, `log_change`)
- Offline-first caching with atomic JSON writes
- Full async support via `start_async()`
