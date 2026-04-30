# Installation

`edgesync` targets Python 3.10 through 3.12 and only depends on `paho-mqtt`, `pydantic`, and `anyio` at runtime.

## Install the library

```bash
pip install edgesync
```

For local development, install the editable project plus dev tools:

```bash
pip install -e ".[dev]"
```

## Set up Mosquitto

A local MQTT broker is the fastest way to try `edgesync`.

### Linux

```bash
sudo apt update
sudo apt install mosquitto mosquitto-clients
sudo systemctl enable --now mosquitto
```

### macOS

```bash
brew install mosquitto
brew services start mosquitto
```

### Verify the broker

Open one terminal and subscribe to a test topic:

```bash
mosquitto_sub -h localhost -t edgesync/# -v
```

In another terminal, publish a test message:

```bash
mosquitto_pub -h localhost -t edgesync/test -m '{"ok": true}'
```

## Python versions

`edgesync` is tested on Python 3.10, 3.11, and 3.12. If you run Python 3.10, install the development dependencies for TOML support when you want to load config files from disk.
