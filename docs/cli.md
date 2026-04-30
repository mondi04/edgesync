# CLI Reference

`edgesync` exposes a small argparse-based command-line interface.

## `edgesync push`

Push a single key/value pair to the fleet.

```bash
edgesync push flask_port=8080 --broker mqtt://localhost:1883 --targets pi-boot --retain
```

Flags:

- `--broker URL`: MQTT broker URL. Defaults to `mqtt://localhost:1883`.
- `--targets d1,d2`: Comma-separated device IDs. Omit it for a broadcast push.
- `--retain`: Publish the payload as a retained message.

The value is parsed as JSON when possible. For example, `push enabled=true` sends a boolean, while `push label=hello` sends a string.

## `edgesync devices`

List devices that respond to a ping.

```bash
edgesync devices --broker mqtt://localhost:1883 --timeout 3
```

Flags:

- `--broker URL`: MQTT broker URL.
- `--timeout SECONDS`: Seconds to wait for pong responses.

Expected output is one device ID per line, or `No devices found.` if nobody responds.

## `edgesync status`

Show a status snapshot for the devices that answered the ping.

```bash
edgesync status --broker mqtt://localhost:1883
```

The command prints a short summary followed by one line per device.

## `edgesync cache`

Print a local cache file.

```bash
edgesync cache --cache-path ~/.edgesync/cache.json
```

Flags:

- `--cache-path PATH`: Path to the cache file to inspect.

If the file contains JSON, the CLI pretty-prints it. If it contains plain text, the CLI prints it as-is.
