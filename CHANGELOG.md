# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.1.0] - 2026-04-30

### Added

- Initial release
- Agent class for edge devices with MQTT sync and local caching
- Fleet class for pushing config from control machine
- SyncHook system with built-in helpers (`restart_service`, `write_env_file`, `log_change`)
- Offline-first caching with atomic JSON writes
- Full async support via `start_async()`
