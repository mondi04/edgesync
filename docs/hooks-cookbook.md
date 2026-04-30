# Hooks Cookbook

`SyncHook` lets you attach behavior to key changes without coupling the agent to a specific action.

## `restart_service()`

Restart a local service with `systemctl`:

```python
from edgesync import SyncHook
from edgesync.hooks import restart_service

hooks = SyncHook()
hooks.register("flask_port", restart_service("flask"))
```

Use this when a config change requires a service restart on the device.

## `write_env_file()`

Update an `.env`-style file atomically:

```python
from edgesync.hooks import write_env_file

hook = write_env_file("/etc/edgesync/app.env")
hook("FLASK_PORT", 5000, 8080)
```

The helper rewrites the file through a temporary file and rename, so partial writes do not corrupt the environment file.

## `log_change()`

Log every change without performing a side effect:

```python
from edgesync.hooks import log_change

hook = log_change()
hook("log_level", "INFO", "DEBUG")
```

This is useful for observability or for debugging a rollout.

## `notify_webhook()`

Send configuration events to an HTTP endpoint:

```python
from edgesync.hooks import notify_webhook

hook = notify_webhook("https://example.com/edgesync-hook", secret="shared-secret")
hook("flask_port", 5000, 8080)
```

The callback POSTs JSON with the key, old value, new value, and timestamp. If you provide a secret, the request includes an HMAC signature header.

## Custom async hooks

Async callbacks are supported directly. If you already use `async def`, register the coroutine function and `SyncHook` will await it safely.

```python
from edgesync import SyncHook

hooks = SyncHook()

async def reload_dashboard(key, old_value, new_value):
    ...

hooks.register("dashboard_url", reload_dashboard)
```

Keep hooks fast. If a hook needs longer-running I/O, delegate that work to another service or background task.
