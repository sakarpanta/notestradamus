"""Which docs folder is in use: ``--docs``, then the repo's git setting, then ``docs/``."""

from __future__ import annotations

import os
import subprocess
from dataclasses import dataclass
from pathlib import Path

KEY = "notestradamus.docs"


@dataclass(frozen=True)
class Location:
    path: Path
    source: str  # "--docs", "git config notestradamus.docs" or "default"


def _setting(repo: Path) -> str | None:
    result = subprocess.run(["git", "-C", str(repo), "config", "--get", KEY], capture_output=True, text=True)
    if result.returncode != 0:  # unset, or not a git repo
        return None
    return result.stdout.strip() or None


def toplevel(path: Path) -> Path:
    """The git repo's top folder when ``path`` is inside one, else ``path``."""
    result = subprocess.run(["git", "-C", str(path), "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    return Path(result.stdout.strip()) if result.returncode == 0 and result.stdout.strip() else path


def resolve(repo: Path, flag: str | None) -> Location:
    if flag:
        return Location(repo / Path(flag).expanduser(), "--docs")
    value = _setting(repo)
    if value:
        return Location(repo / Path(value).expanduser(), f"git config {KEY}")
    return Location(repo / "docs", "default")


def show(path: Path, repo: Path) -> str:
    """``path`` relative to the repo when it's inside it, else in full."""
    path = Path(os.path.normpath(path))
    try:
        return path.relative_to(os.path.normpath(repo)).as_posix()
    except ValueError:
        return str(path)
