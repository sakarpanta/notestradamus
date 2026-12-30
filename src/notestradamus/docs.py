"""Loading docs and their details from a repo's docs folder."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import re

from .frontmatter import BLOCK_OPEN, FENCE, FrontMatterError, _outside_fences, split

TYPES = ("explainer", "investigation", "plan", "decision", "status")
STATUSES = ("draft", "current", "outdated", "archived")
REQUIRED = ("title", "type", "summary", "status")
SKIP = {"INDEX.md", "GLOSSARY.md"}
FOLDERS = ("explainers", "investigations", "plans", "decisions", "status", "archive")
IGNORE_FILE = ".notestradamus-ignore"  # in the docs folder: files that don't need details


@dataclass
class Doc:
    path: Path  # relative to the docs folder
    meta: dict = field(default_factory=dict)
    error: str | None = None
    body: str = ""
    heading: str | None = None  # the first heading, kept when the details give no title
    readable: bool = True  # False for a file that isn't UTF-8 or can't be opened
    ignored: bool = False  # listed in the ignore file: searched, but not checked or indexed

    @property
    def _name(self) -> str:
        return self.path.stem.replace("-", " ").replace("_", " ")

    @property
    def title(self) -> str:
        return str(self.meta.get("title") or self.heading or self._name)

    @property
    def search_title(self) -> str:
        """What a search matches as the title: the file name's words count too
        when the details give no title."""
        return self.title if self.meta.get("title") or not self.heading else f"{self.heading} {self._name}"

    @property
    def valid(self) -> bool:
        return not self.problems()

    def list_field(self, name: str) -> list[str]:
        value = self.meta.get(name) or []
        return [str(v) for v in (value if isinstance(value, list) else [value]) if v]

    def problems(self) -> list[str]:
        if self.error:
            return [self.error]
        found = [f"missing '{key}'" for key in REQUIRED if not self.meta.get(key)]
        if self.meta.get("type") and self.meta["type"] not in TYPES:
            found.append(f"unknown type '{self.meta['type']}'")
        if self.meta.get("status") and self.meta["status"] not in STATUSES:
            found.append(f"unknown status '{self.meta['status']}'")
        return found


def is_doc(rel: Path) -> bool:
    """Whether a path relative to the docs folder is a doc: a markdown file other
    than the index and glossary at the top, outside any folder starting with ``_``."""
    if rel.suffix != ".md" or (rel.name in SKIP and rel.parent == Path(".")):
        return False
    return not any(part.startswith("_") for part in rel.parts[:-1])


def in_other_folder(rel: Path) -> bool:
    """Whether a doc sits inside a folder that isn't one of ours, such as
    ``superpowers/plans/x.md``: the place another tool's files turn up."""
    return len(rel.parts) > 1 and rel.parts[0] not in FOLDERS


def read_ignore(docs_dir: Path) -> list[str]:
    """The ignore file's lines: folders ending in ``/`` and single files, relative
    to the docs folder. Blank lines and ``#`` comments are skipped. A folder
    written ``/adr/``, ``adr\\`` or plain ``adr`` is read as ``adr/``, so a line
    someone wrote from habit doesn't quietly do nothing."""
    try:
        text = (docs_dir / IGNORE_FILE).read_text(encoding="utf-8-sig", errors="replace")
    except OSError:
        return []
    lines = []
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        line = line.replace("\\", "/")
        while line.startswith(("./", "/")):
            line = line[line.index("/") + 1:]
        if line and not line.endswith("/") and (docs_dir / line).is_dir():
            line += "/"
        if line:
            lines.append(line)
    return lines


def ignored(rel: Path, lines: list[str]) -> bool:
    """Whether a path relative to the docs folder is covered by an ignore line:
    under a listed folder, or exactly a listed file. Case matters."""
    path = rel.as_posix()
    return any(path.startswith(line) if line.endswith("/") else path == line for line in lines)


def _heading(text: str) -> str | None:
    """The first ``#`` heading outside a code fence. Front matter and the details
    block are skipped, since a ``#`` line there is a YAML comment."""
    lines = text.splitlines()
    start = 0
    if lines and lines[0].strip() == FENCE:
        start = next((i + 1 for i in range(1, len(lines)) if lines[i].strip() == FENCE), 0)
    for _, line in _outside_fences(lines, start):
        if line.strip() == BLOCK_OPEN:
            break
        match = re.match(r" {0,3}#[ \t]+(.*)", line)  # markdown allows three spaces before, a tab after
        title = re.sub(r"\s+#+\s*$", "", match.group(1)).strip() if match else ""
        if title:
            return title
    return None


def load(docs_dir: Path) -> list[Doc]:
    """Read every markdown doc under ``docs_dir``, skipping the index, glossary
    and anything in a folder that starts with ``_`` (such as ``_templates``).
    A doc whose details are missing or broken keeps its whole text as its body,
    so it can still be searched."""
    docs = []
    lines = read_ignore(docs_dir)
    for path in sorted(docs_dir.rglob("*.md")):
        rel = path.relative_to(docs_dir)
        if not is_doc(rel) or not path.is_file():  # a folder named x.md, or a link to nowhere
            continue
        skip = ignored(rel, lines)
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            docs.append(Doc(rel, {}, "not UTF-8; save it as UTF-8", readable=False, ignored=skip))
            continue
        except OSError as exc:  # no permission, say; the other docs still load
            docs.append(Doc(rel, {}, f"can't be read: {exc.strerror}", readable=False, ignored=skip))
            continue
        try:
            meta, body = split(text)
            error = "no details" if meta is None else None
        except FrontMatterError as exc:
            meta, body, error = None, text, f"bad details: {exc}"
        meta = meta or {}
        docs.append(Doc(rel, meta, error, body, None if meta.get("title") else _heading(body), ignored=skip))
    return docs
