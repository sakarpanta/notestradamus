"""Claude Code hooks: what the agent is told at session start, when a helper
starts, and after it writes a doc. Each function takes the hook's JSON payload
and returns the text for the agent, or None to say nothing."""

from __future__ import annotations

import json
from pathlib import Path

from .docs import IGNORE_FILE, TYPES, STATUSES, in_other_folder, is_doc, load
from .index import is_generated, rebuild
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
        if not any(d.readable for d in load(folder)):
            return None
        return (f"Notestradamus: {folder} has markdown docs that its index doesn't list. Before searching code to "
                "learn how something works, run `nd find <words>` from the Notestradamus skill and open the docs that match.")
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
    rebuild INDEX.md if it no longer matches, and report broken details. A file
    the ignore file lists is left alone; writing the ignore file itself only
    rebuilds the index."""
    tool_input = payload.get("tool_input")
    file = tool_input.get("file_path") if isinstance(tool_input, dict) else None
    if not isinstance(file, str) or not Path(file).is_absolute():
        return None
    written = Path(file)
    if written.name != IGNORE_FILE and not file.lower().endswith(".md"):
        return None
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
    if not (is_doc(rel) or rel == Path(IGNORE_FILE)):
        return None
    lines = []
    docs = load(folder)
    doc = next((d for d in docs if d.path == rel), None)
    if doc and doc.ignored:
        return None
    problems = doc.problems() if doc else []
    index_path = folder / "INDEX.md"
    try:
        if rebuild(folder, docs)[0]:
            lines.append(f"Notestradamus: rebuilt {index_path} to match the docs.")
    except Exception:
        pass  # whatever stops the rebuild, such as a read-only index, the report on the doc still goes out
    if problems and in_other_folder(rel):  # likely another skill's file: don't push our details onto it
        lines.append(
            f"Notestradamus: {file} has no valid details: {'; '.join(problems)}. "
            "If you wrote it there because another skill's instructions said to, leave the file as it is, "
            f"add the line {rel.parts[0]}/ to {folder}/{IGNORE_FILE} and say so in your reply. "
            "Never list a folder of this repo's own docs there. "
            f"Otherwise fix its details now, laid out as the templates in {folder}/_templates/ show.")
    elif problems:
        lines.append(
            f"Notestradamus: {file} isn't a valid doc yet: {'; '.join(problems)}. Fix its details now. "
            f"Every doc in {folder} needs title, type ({_or(TYPES)}), summary and status ({_or(STATUSES)}), "
            f"laid out as the templates in {folder}/_templates/ show.")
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
