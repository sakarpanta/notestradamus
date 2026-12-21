"""Claude Code hooks: what the agent is told at session start, when a helper
starts, and after it writes a doc. Each function takes the hook's JSON payload
and returns the text for the agent, or None to say nothing."""

from __future__ import annotations

from pathlib import Path

from .index import is_generated
from .location import resolve, toplevel

CAP = 4000  # characters of index loaded whole, about 1,000 tokens


def docs_folder(start: Path) -> Path | None:
    """The docs folder for the repo around ``start``, when Notestradamus set it up:
    its INDEX.md starts with the header ``nd index`` writes."""
    folder = resolve(toplevel(start), None).path
    try:
        return folder if is_generated((folder / "INDEX.md").read_text(encoding="utf-8")) else None
    except (OSError, UnicodeDecodeError):
        return None


def index_context(payload: dict) -> str | None:
    """The docs index for session start and for helpers: the whole file while it's
    at most CAP characters, else one line naming it. None when there are no docs."""
    cwd = payload.get("cwd")
    if not isinstance(cwd, str) or not cwd:
        return None
    folder = docs_folder(Path(cwd))
    if folder is None:
        return None
    index_path = folder / "INDEX.md"
    text = index_path.read_text(encoding="utf-8")
    count = sum(1 for line in text.splitlines() if line.startswith("- ["))
    if not count:
        return None
    if len(text) <= CAP:
        return (f"Notestradamus: this repo's docs index, loaded from {index_path}. "
                "This is the whole file, so don't read it again. "
                f"Its links are relative to {folder}. "
                "Before searching code to learn how something works, open the docs below that match.\n\n" + text)
    return (f"Notestradamus: this repo's working docs are indexed at {index_path} ({count} docs). "
            "Before searching code to learn how something works, read it and open the docs that match.")
