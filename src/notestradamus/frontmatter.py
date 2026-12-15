"""A small parser for the YAML front matter Notestradamus docs use.

It handles the subset the templates need: ``key: value`` scalars, inline
lists (``[a, b]``), block lists (``- item``), quoted strings and ``#`` comments.
Keeping it dependency-free means the tool runs anywhere Python does.
"""

from __future__ import annotations

FENCE = "---"


class FrontMatterError(ValueError):
    """Raised when a doc's front matter cannot be parsed."""


def split(text: str) -> tuple[dict | None, str]:
    """Return ``(front_matter, body)``. ``front_matter`` is None when absent."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != FENCE:
        return None, text
    for end in range(1, len(lines)):
        if lines[end].strip() == FENCE:
            meta = parse(lines[1:end])
            body = "\n".join(lines[end + 1 :])
            return meta, body
    raise FrontMatterError("front matter starts with '---' but never closes")


def _strip_comment(value: str) -> str:
    quote = None
    for i, ch in enumerate(value):
        if ch in "'\"":
            quote = None if quote == ch else (quote or ch)
        elif ch == "#" and quote is None and (i == 0 or value[i - 1].isspace()):
            return value[:i].rstrip()
    return value.strip()


def _scalar(value: str):
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
        return value[1:-1]
    if value == "" or value in ("~", "null"):
        return None
    if value.startswith("[") and value.endswith("]"):
        inner = value[1:-1].strip()
        return [_scalar(part) for part in inner.split(",")] if inner else []
    return value


def parse(lines: list[str]) -> dict:
    data: dict = {}
    current_list_key = None
    for number, raw in enumerate(lines, start=2):
        line = raw.rstrip()
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        stripped = line.strip()
        if stripped.startswith("- "):
            if current_list_key is None:
                raise FrontMatterError(f"line {number}: list item without a key")
            data[current_list_key].append(_scalar(_strip_comment(stripped[2:])))
            continue
        if ":" not in line:
            raise FrontMatterError(f"line {number}: expected 'key: value'")
        key, _, rest = line.partition(":")
        key = key.strip()
        rest = _strip_comment(rest)
        if rest == "":
            data[key] = []
            current_list_key = key
        else:
            data[key] = _scalar(rest)
            current_list_key = None
    # A key with nothing after it and no list items is empty, not a list.
    return {k: (None if v == [] and k not in _LIST_KEYS else v) for k, v in data.items()}


_LIST_KEYS = {"aliases", "touches", "related", "supersedes", "superseded_by"}
