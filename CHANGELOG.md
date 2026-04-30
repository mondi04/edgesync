# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Fixed
- Add missing `import asyncio` in `agent.py` (BUG-001)
- Correct paho v2 `on_disconnect` callback signature in `agent.py` and `fleet.py`
- Simplify atomic cache tmp-path logic in `Agent._save_cache()`
- Use `run_coroutine_threadsafe` for async hooks called from paho callback threads
- Patch all `mqtt.Client` import paths in test mock fixture

### Changed
- Rewrite `test_push_wait_ack_returns_per_device_success_map` without fragile
  `threading.Event.wait` monkeypatching

## [1.0.0] - 2026-04-30

### Added
- Release marker for the v1.0.0 milestone.

## [0.5.0] - 2026-04-30

### Added
- Release marker for the v0.5.0 milestone.

## [0.2.0] - 2026-04-30

### Added
- Release marker for the v0.2.0 milestone.

## [0.1.0] - 2026-04-30

### Added

- Initial release
- Agent class for edge devices with MQTT sync and local caching
- Fleet class for pushing config from control machine
- SyncHook system with built-in helpers (`restart_service`, `write_env_file`, `log_change`)
- Offline-first caching with atomic JSON writes
- Full async support via `start_async()`
