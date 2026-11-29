"""Resolve application resources from source checkouts and PyInstaller bundles."""

from pathlib import Path
import sys


def application_root() -> Path:
    """Return the directory that contains the packaged resource folders."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)
    return Path(__file__).resolve().parent


def resource_path(*parts: str) -> str:
    """Build an absolute path to an application resource."""
    return str(application_root().joinpath(*parts))
