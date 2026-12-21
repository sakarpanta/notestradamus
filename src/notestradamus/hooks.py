"""Claude Code hooks: what the agent is told at session start, when a helper
starts, and after it writes a doc. Each function takes the hook's JSON payload
and returns the text for the agent, or None to say nothing."""

from __future__ import annotations

import json
from pathlib import Path

from .docs import TYPES, STATUSES, is_doc, load
from .index import is_generated, render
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


def _or(words) -> str:
    return ", ".join(words[:-1]) + " or " + words[-1]


def post_write(payload: dict) -> str | None:
    """After the agent writes a file: when it's a doc in a set-up docs folder,
    rebuild INDEX.md if it no longer matches, and report broken front matter."""
    tool_input = payload.get("tool_input")
    file = tool_input.get("file_path") if isinstance(tool_input, dict) else None
    if not isinstance(file, str) or not file.lower().endswith(".md") or not Path(file).is_absolute():
        return None
    written = Path(file)
    starts = [Path(c) for c in (payload.get("cwd"),) if isinstance(c, str) and c] + [written.parent]
    for start in starts:
        folder = docs_folder(start)
        if folder is None:
            continue
        try:
            rel = written.resolve().relative_to(folder.resolve())
        except ValueError:
            continue
        break
    else:
        return None
    if not is_doc(rel):
        return None
    lines = []
    docs = load(folder)
    problems = next((d.problems() for d in docs if d.path == rel), [])
    index_path = folder / "INDEX.md"
    new = render(docs)
    try:
        if new != index_path.read_text(encoding="utf-8"):
            index_path.write_text(new, encoding="utf-8")
            lines.append(f"Notestradamus: rebuilt {index_path} to match the docs.")
    except OSError:
        pass  # a read-only index stays as it is; the front matter report still goes out
    if problems:
        lines.append(
            f"Notestradamus: {file} isn't a valid doc yet: {'; '.join(problems)}. Fix its front matter now. "
            f"Every doc in {folder} needs title, type ({_or(TYPES)}), summary and status ({_or(STATUSES)}); "
            f"{folder}/_templates/ has a template for each type.")
    return "\n".join(lines) or None


EVENTS = {
    "post-write": ("PostToolUse", post_write),
    "session-start": ("SessionStart", index_context),
    "subagent-start": ("SubagentStart", index_context),
}


def run(event: str, stream) -> str:
    """Read a hook's JSON payload from ``stream`` and return Claude Code's JSON
    reply as one line, or "" when there's nothing to say. Never raises: a hook
    that fails would put an error on every write in every repo."""
    try:
        name, handler = EVENTS[event]
        payload = json.loads(stream.read())
        if not isinstance(payload, dict):
            return ""
        text = handler(payload)
        if not text:
            return ""
        return json.dumps({"hookSpecificOutput": {"hookEventName": name, "additionalContext": text}})
    except Exception:
        return ""
