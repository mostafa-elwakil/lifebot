"""Shared paths for the Rakez Notch application.

When frozen by PyInstaller the bundle lives in a temporary read-only folder,
so user data stays under %APPDATA%/Rakez/data (the same folder the desktop
Rakez app uses).  When running from source we keep using the repository's
``data`` folder so development and tests stay isolated.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def resource_path(*parts: str) -> Path:
    """Locate a bundled asset (works both from source and PyInstaller)."""
    if is_frozen():
        base = Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))
        candidate = base.joinpath(*parts)
        if candidate.exists():
            return candidate
    return PROJECT_ROOT.joinpath(*parts)


def default_data_dir() -> Path:
    if is_frozen():
        if os.name == "nt":
            return Path(os.getenv("APPDATA", ".")) / "Rakez" / "data"
        return Path.home() / ".local" / "share" / "Rakez" / "data"
    return PROJECT_ROOT / "data"


def ensure_data_dir(data_dir: str | Path | None = None) -> Path:
    path = Path(data_dir) if data_dir is not None else default_data_dir()
    path.mkdir(parents=True, exist_ok=True)
    return path
