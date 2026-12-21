"""Loading docs and their front matter from a repo's docs folder."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from .frontmatter import FrontMatterError, split

TYPES = ("explainer", "investigation", "plan", "decision", "status")
STATUSES = ("draft", "current", "outdated", "archived")
REQUIRED = ("title", "type", "summary", "status")
SKIP = {"INDEX.md", "GLOSSARY.md"}


@dataclass
class Doc:
    path: Path  # relative to the docs folder
    meta: dict = field(default_factory=dict)
    error: str | None = None
    body: str = ""

    @property
    def title(self) -> str:
        return str(self.meta.get("title") or self.path.stem.replace("-", " "))

    def list_field(self, name: str) -> list[str]:
        value = self.meta.get(name) or []
        return [v for v in (value if isinstance(value, list) else [value]) if v]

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


def load(docs_dir: Path) -> list[Doc]:
    """Read every markdown doc under ``docs_dir``, skipping the index, glossary
    and anything in a folder that starts with ``_`` (such as ``_templates``)."""
    docs = []
    for path in sorted(docs_dir.rglob("*.md")):
        rel = path.relative_to(docs_dir)
        if not is_doc(rel):
            continue
        try:
            meta, body = split(path.read_text(encoding="utf-8"))
        except FrontMatterError as exc:
            docs.append(Doc(rel, {}, f"bad front matter: {exc}"))
            continue
        except UnicodeDecodeError:
            docs.append(Doc(rel, {}, "not UTF-8; save it as UTF-8"))
            continue
        if meta is None:
            docs.append(Doc(rel, {}, "no front matter"))
        else:
            docs.append(Doc(rel, meta, body=body))
    return docs
