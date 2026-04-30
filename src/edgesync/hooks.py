from __future__ import annotations

import asyncio
import inspect
import logging
import subprocess
from pathlib import Path
from typing import Any, Callable, Dict, List, Union

logger = logging.getLogger(__name__)

_Callback = Callable[[str, Any, Any], Any]


class SyncHook:
    """Registry and dispatcher for configuration-change callbacks.

    Callbacks are stored per-key and there is a separate list of "any" callbacks
    that fire for every key change. Both synchronous and asynchronous
    callables are supported.
    """

    def __init__(self) -> None:
        self._callbacks: Dict[str, List[_Callback]] = {}
        self._any_callbacks: List[_Callback] = []

    def register(self, key: str, callback: _Callback) -> None:
        """Register `callback` for a specific configuration `key`.

        The callback signature must be `(key: str, old_value: Any, new_value: Any) -> None`.
        Both sync and async callables are accepted.
        """
        self._callbacks.setdefault(key, []).append(callback)

    def register_any(self, callback: _Callback) -> None:
        """Register a callback that fires on any key change.

        The callback signature is the same as for `register`.
        """
        self._any_callbacks.append(callback)

    def trigger(self, key: str, old_value: Any, new_value: Any) -> List[Exception]:
        """Invoke all callbacks matching `key` and all registered "any" callbacks.

        Exceptions raised by callbacks are caught and logged; they never
        propagate to the caller.

        Returns:
            A list of exceptions raised by callbacks.
        """

        callbacks: List[_Callback] = []
        callbacks.extend(self._callbacks.get(key, []))
        callbacks.extend(self._any_callbacks)
        errors: List[Exception] = []

        for cb in callbacks:
            try:
                if inspect.iscoroutinefunction(cb):
                    coro = cb(key, old_value, new_value)
                    try:
                        loop = asyncio.get_running_loop()
                    except RuntimeError:
                        # No running loop — run synchronously until complete
                        loop = asyncio.new_event_loop()
                        asyncio.set_event_loop(loop)

                        try:
                            loop.run_until_complete(coro)
                        except Exception as exc:  # pragma: no cover - defensive
                            errors.append(exc)
                            logger.exception("Async hook raised while running synchronously: %s", exc)
                    else:
                        # Running loop — schedule task and attach exception handler
                        task = loop.create_task(coro)

                        def _on_done(t: asyncio.Task[Any]) -> None:
                            try:
                                t.result()
                            except Exception as exc:  # pragma: no cover - defensive
                                errors.append(exc)
                                logger.exception("Async hook raised in task: %s", exc)

                        task.add_done_callback(_on_done)
                else:
                    cb(key, old_value, new_value)
            except Exception as exc:
                errors.append(exc)
                logger.exception("Hook for key '%s' raised: %s", key, exc)

        return errors


def restart_service(service_name: str) -> _Callback:
    """Return a callback that restarts a system service using systemctl.

    The returned callback matches the signature `(key, old_value, new_value)`.
    """

    def _callback(key: str, old_value: Any, new_value: Any) -> None:
        try:
            subprocess.run(["systemctl", "restart", service_name], check=True)
        except Exception as exc:
            logger.exception("Failed to restart service %s: %s", service_name, exc)

    return _callback


def write_env_file(path: Union[str, Path]) -> _Callback:
    """Return a callback that writes `key=value` to a .env-style file at `path`.

    If the key exists it is updated; otherwise it is appended. The function
    performs best-effort I/O and logs errors instead of raising.
    """

    p = Path(path)

    def _callback(key: str, old_value: Any, new_value: Any) -> None:
        try:
            lines: Dict[str, str] = {}
            if p.exists():
                try:
                    content = p.read_text(encoding="utf-8")
                except Exception:
                    content = ""
                for line in content.splitlines():
                    if "=" in line:
                        k, v = line.split("=", 1)
                        lines[k] = v

            lines[key] = str(new_value)

            # Write atomically
            tmp = p.with_suffix(p.suffix + ".tmp")
            tmp.write_text("\n".join(f"{k}={v}" for k, v in lines.items()), encoding="utf-8")
            tmp.replace(p)
        except Exception as exc:
            logger.exception("Failed to write env file '%s': %s", p, exc)

    return _callback


def log_change() -> _Callback:
    """Return a callback that logs a configuration change.

    The callback logs the key, old and new values at INFO level.
    """

    def _callback(key: str, old_value: Any, new_value: Any) -> None:
        logger.info("Config change: %s: %r -> %r", key, old_value, new_value)

    return _callback

