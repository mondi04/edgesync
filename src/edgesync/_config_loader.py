"""edgesync TOML configuration file loader.

Load order (first match wins):
1. Explicit argument passed to Agent() / Fleet()
2. EDGESYNC_CONFIG environment variable path
3. ./edgesync.toml
4. ~/.config/edgesync/config.toml
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any, Dict, Optional


def _load_toml(path: Path) -> Dict[str, Any]:
    """Load a TOML file using tomllib (>=3.11) or tomli (3.10 dev fallback)."""
    if sys.version_info >= (3, 11):
        import tomllib
    else:
        try:
            import tomli as tomllib  # type: ignore[import,no-redef]
        except ImportError as exc:
            raise ImportError(
                "Python 3.10 requires 'tomli' for TOML support. Install it as a dev dependency: pip install tomli"
            ) from exc

    with path.open("rb") as handle:
        return tomllib.load(handle)


def _search_paths() -> list[Path]:
    """Return the default TOML config search paths in priority order."""
    paths: list[Path] = []
    env_path = os.environ.get("EDGESYNC_CONFIG")
    if env_path:
        paths.append(Path(env_path))
    paths.append(Path("edgesync.toml"))
    paths.append(Path.home() / ".config" / "edgesync" / "config.toml")
    return paths


def load_config_file(explicit: Optional[Path] = None) -> Dict[str, Any]:
    """Load edgesync configuration from a TOML file.

    Args:
        explicit: If provided, load exactly this file (no search).

    Returns:
        A dict of configuration values, or an empty dict if no file was found.
    """
    candidates = [explicit] if explicit else _search_paths()
    for candidate in candidates:
        if candidate and candidate.exists():
            return _load_toml(candidate)
    return {}
