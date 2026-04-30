"""edgesync command-line interface.

Usage:
    edgesync push  <key>=<value> [--broker URL] [--targets d1,d2] [--retain]
    edgesync status               [--broker URL]
    edgesync devices              [--broker URL] [--timeout 3]
    edgesync cache                [--cache-path PATH]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def cmd_push(args: argparse.Namespace) -> None:
    """Push a key=value pair to the fleet."""
    from edgesync import Fleet, FleetConfig

    if "=" not in args.kv:
        print(f"Error: expected key=value, got: {args.kv!r}", file=sys.stderr)
        sys.exit(1)

    key, _, raw_value = args.kv.partition("=")
    try:
        value = json.loads(raw_value)
    except json.JSONDecodeError:
        value = raw_value

    targets = [target.strip() for target in args.targets.split(",")] if args.targets else None
    config = FleetConfig.model_validate({"broker_url": args.broker})

    with Fleet(config) as fleet:
        fleet.push(key, value, targets=targets, retain=args.retain)
    print(f"pushed {key}={value!r}" + (f" -> {targets}" if targets else " (broadcast)"))


def cmd_devices(args: argparse.Namespace) -> None:
    """List devices that respond to a ping."""
    from edgesync import Fleet, FleetConfig

    config = FleetConfig.model_validate({"broker_url": args.broker})
    with Fleet(config) as fleet:
        devices = fleet.devices(timeout=args.timeout)

    if devices:
        for device_id in sorted(devices):
            print(device_id)
    else:
        print("No devices found.")


def cmd_status(args: argparse.Namespace) -> None:
    """Show fleet connectivity status."""
    from edgesync import Fleet, FleetConfig

    config = FleetConfig.model_validate({"broker_url": args.broker})
    with Fleet(config) as fleet:
        devices = fleet.devices(timeout=3.0)

    print(f"Online devices ({len(devices)}):")
    for device_id in sorted(devices):
        print(f"  {device_id}")


def cmd_cache(args: argparse.Namespace) -> None:
    """Print the contents of a local device cache file."""
    path = Path(args.cache_path).expanduser()
    if not path.exists():
        print(f"Cache file not found: {path}", file=sys.stderr)
        sys.exit(1)

    content = path.read_text(encoding="utf-8")
    try:
        data = json.loads(content)
    except json.JSONDecodeError:
        print(content)
    else:
        print(json.dumps(data, indent=2))


def _build_parser() -> argparse.ArgumentParser:
    """Build the CLI argument parser."""
    parser = argparse.ArgumentParser(
        prog="edgesync",
        description="edgesync - sync config across edge device fleets via MQTT",
    )
    subcommands = parser.add_subparsers(dest="command", metavar="COMMAND")
    subcommands.required = True

    push_parser = subcommands.add_parser("push", help="Push a key=value pair to the fleet")
    push_parser.add_argument("kv", metavar="key=value", help="Key-value pair to push")
    push_parser.add_argument("--broker", default="mqtt://localhost:1883", help="MQTT broker URL")
    push_parser.add_argument("--targets", default="", help="Comma-separated device IDs")
    push_parser.add_argument("--retain", action="store_true", help="Publish as retained message")
    push_parser.set_defaults(func=cmd_push)

    devices_parser = subcommands.add_parser("devices", help="List online devices")
    devices_parser.add_argument("--broker", default="mqtt://localhost:1883", help="MQTT broker URL")
    devices_parser.add_argument("--timeout", type=float, default=3.0, help="Ping timeout in seconds")
    devices_parser.set_defaults(func=cmd_devices)

    status_parser = subcommands.add_parser("status", help="Show fleet status")
    status_parser.add_argument("--broker", default="mqtt://localhost:1883", help="MQTT broker URL")
    status_parser.set_defaults(func=cmd_status)

    cache_parser = subcommands.add_parser("cache", help="Print local cache file contents")
    cache_parser.add_argument("--cache-path", default="~/.edgesync/cache", help="Path to the cache file")
    cache_parser.set_defaults(func=cmd_cache)

    return parser


def main() -> None:
    """CLI entrypoint."""
    parser = _build_parser()
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
