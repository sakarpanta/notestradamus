"""A small parser for the details Notestradamus docs carry.

A doc's details (title, type, summary, status, aliases and so on) sit in its
details block: an HTML comment that opens with a ``<!-- notestradamus`` line
and ends the file. Markdown viewers hide it, so the rendered page starts with
the doc itself. YAML front matter at the top of the file is read too, for
people whose other tools use it, and the two are read as one set.

Both hold the same small subset of YAML: ``key: value`` scalars, inline lists
(``[a, b]``), block lists (``- item``), quoted strings and ``#`` comments.
Keeping it dependency-free means the tool runs anywhere Python does.
"""

from __future__ import annotations

import re

FENCE = "---"
BLOCK_OPEN = "<!-- notestradamus"
BLOCK_CLOSE = "-->"
_MULTILINE = re.compile(r"^[|>][+-]?$")


class FrontMatterError(ValueError):
    """Raised when a doc's details cannot be parsed."""


def split(text: str) -> tuple[dict | None, str]:
    """Return ``(details, body)``. ``details`` is None when the doc has neither
    a details block nor front matter. The body leaves both out."""
    lines = text.splitlines()
    top, body_start = None, 0
    if lines and lines[0].strip() == FENCE:
        end = next((i for i in range(1, len(lines)) if lines[i].strip() == FENCE), None)
        if end is None:
            raise FrontMatterError("front matter starts with '---' but never closes")
        top, body_start = parse(lines[1:end]), end + 1
    start = _block_start(lines, body_start)
    if start is None:
        return top, text if top is None else "\n".join(lines[body_start:])
    block = parse(lines[start + 1 : _last_content(lines)], first=start + 2)
    for key in block:
        if key in (top or {}):
            raise FrontMatterError(f"'{key}' is in both the front matter and the details block; keep one")
    return {**(top or {}), **block}, "\n".join(lines[body_start:start]).rstrip()


def _last_content(lines: list[str]) -> int:
    """Index of the last line that isn't blank."""
    return max(i for i, line in enumerate(lines) if line.strip())


def _block_start(lines: list[str], after: int) -> int | None:
    """Index of the line that opens the details block, or None when the doc has
    none. A block inside a code fence is an example, so it stays body text."""
    start, fenced = None, False
    for i in range(after, len(lines)):
        stripped = lines[i].strip()
        if stripped.startswith(("```", "~~~")):
            fenced = not fenced
        elif stripped == BLOCK_OPEN and not fenced:
            start = i
            break
    if start is None:
        return None
    closes = [i for i in range(start + 1, len(lines)) if lines[i].strip() == BLOCK_CLOSE]
    if not closes:
        raise FrontMatterError(f"line {start + 1}: the '{BLOCK_OPEN}' details block never closes; end it with a '{BLOCK_CLOSE}' line")
    if closes[0] != _last_content(lines):
        raise FrontMatterError(f"line {start + 1}: the '{BLOCK_OPEN}' details block must end the file; move the text after it above it")
    return start


def _unquoted(value: str, in_list: bool = False):
    """Yield ``(index, char)`` for characters outside quotes. A quote opens
    only at the start of a value, or of an item when ``in_list`` is true, so
    an apostrophe inside a word or after a comma in a plain value stays
    literal. Inside double quotes, a backslash escapes the next character;
    inside single quotes, a doubled apostrophe is a literal one."""
    openers = ("", "[", ",") if in_list else ("",)
    quote = None
    escaped = False
    for i, ch in enumerate(value):
        if quote:
            if escaped:
                escaped = False
            elif quote == '"' and ch == "\\":
                escaped = True
            elif quote == "'" and value[i : i + 2] == "''":
                escaped = True
            elif ch == quote:
                quote = None
            continue
        if ch in "'\"" and value[:i].rstrip()[-1:] in openers:
            quote = ch
            continue
        yield i, ch
    if quote:
        raise FrontMatterError("unterminated quote")


def _strip_comment(value: str) -> str:
    for i, ch in _unquoted(value, in_list=value.lstrip().startswith("[")):
        if ch == "#" and (i == 0 or value[i - 1].isspace()):
            return value[:i].strip()
    return value.strip()


def _split_list(inner: str) -> list[str]:
    cuts = [i for i, ch in _unquoted(inner, in_list=True) if ch == ","]
    starts = [0] + [c + 1 for c in cuts]
    ends = cuts + [len(inner)]
    return [inner[s:e] for s, e in zip(starts, ends)]


def _unescape(value: str) -> str:
    out, i = [], 0
    while i < len(value):
        if value[i] == "\\" and i + 1 < len(value) and value[i + 1] in "\"\\":
            i += 1
        out.append(value[i])
        i += 1
    return "".join(out)


def _scalar(value: str, key: str):
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
        return _unescape(value[1:-1]) if value[0] == '"' else value[1:-1].replace("''", "'")
    if value == "" or value in ("~", "null"):
        return None
    if value.startswith("[") and value.endswith("]"):
        inner = value[1:-1].strip()
        return [_scalar(part, key) for part in _split_list(inner)] if inner else []
    if ": " in value or value.endswith(":"):
        raise FrontMatterError(
            f"'{key}' has \": \" or a final \":\" in an unquoted value, which YAML reads as a nested key;"
            " wrap the value in double quotes"
        )
    return value


def parse(lines: list[str], first: int = 2) -> dict:
    """Parse the lines of a details block or front matter. ``first`` is the file line number of the first one, for error messages."""
    data: dict = {}
    current_list_key = None
    for number, raw in enumerate(lines, start=first):
        line = raw.rstrip()
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        try:
            stripped = line.strip()
            if stripped.startswith("- "):
                if current_list_key is None:
                    raise FrontMatterError("list item without a key")
                item = _strip_comment(stripped[2:])
                if _MULTILINE.match(item):
                    raise FrontMatterError(f"'{current_list_key}' uses a multi-line value; keep it on one line")
                data[current_list_key].append(_scalar(item, current_list_key))
                continue
            if ":" not in line:
                raise FrontMatterError("expected 'key: value'")
            key, _, rest = line.partition(":")
            key = key.strip()
            rest = _strip_comment(rest)
            if _MULTILINE.match(rest):
                raise FrontMatterError(f"'{key}' uses a multi-line value; keep it on one line")
            if rest == "":
                data[key] = []
                current_list_key = key
            else:
                data[key] = _scalar(rest, key)
                current_list_key = None
        except FrontMatterError as exc:
            raise FrontMatterError(f"line {number}: {exc}") from None
    # A key with nothing after it and no list items is empty, not a list.
    return {k: (None if v == [] and k not in _LIST_KEYS else v) for k, v in data.items()}


_LIST_KEYS = {"aliases", "touches", "related", "supersedes", "superseded_by"}
