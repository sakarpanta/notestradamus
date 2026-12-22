"""Setting up a docs folder, and pointing a clone at private notes outside it."""

from __future__ import annotations

import subprocess
from pathlib import Path

from .docs import load
from .frontmatter import BLOCK_CLOSE, BLOCK_OPEN, FENCE
from .index import render
from .location import KEY

TEMPLATES = Path(__file__).parent / "templates"
GLOSSARY_HEADING = "# Glossary\n\nShared terms and their synonyms. A search for any word on a line also searches the others.\n"


def scaffold(docs_dir: Path, front_matter: bool | None = None) -> list[tuple[Path, str]]:
    """Create the folder, INDEX.md (listing any docs already there), GLOSSARY.md
    and _templates/, keeping any file that's already there. Returns each file
    and what happened to it: created, kept or updated.

    Templates keep a doc's details in a hidden block at the end, or in YAML
    front matter at the top when ``front_matter`` is true. None follows the
    form most of the folder's templates have. True or False also switches the
    templates already there, except those someone has edited."""
    templates_dir = docs_dir / "_templates"
    shipped = {templates_dir / t.name: t.read_text(encoding="utf-8") for t in sorted(TEMPLATES.glob("*.md"))}
    current = {path: _read(path) for path in shipped if path.exists()}
    at_top = sum(1 for text in current.values() if text.startswith(FENCE + "\n"))
    top = at_top * 2 > len(current) if front_matter is None else front_matter
    files = {docs_dir / "INDEX.md": render(load(docs_dir)), docs_dir / "GLOSSARY.md": GLOSSARY_HEADING}
    files.update({path: as_front_matter(text) if top else text for path, text in shipped.items()})
    entries = []
    for path, text in files.items():
        if not path.exists():
            state = "created"
        elif (front_matter is not None and path in shipped and current[path] != text
              and _content(current[path]) == _content(shipped[path])):
            state = "updated"
        else:
            state = "kept"
        if state != "kept":
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        entries.append((path, state))
    return entries


def _content(template: str) -> tuple[list[str], str]:
    """A template's details, in any order, and its body. Equal for every form it
    has shipped in, including the empty ``last_checked`` field of versions up to
    0.2.0, and different once someone edits it."""
    if template.startswith(FENCE + "\n"):
        details, _, body = template[len(FENCE) + 1 :].partition(f"\n{FENCE}\n")
    else:
        body, _, block = template.partition(f"\n{BLOCK_OPEN}\n")
        details, _, after = block.rpartition(BLOCK_CLOSE)
        body += after  # text someone added below the block is an edit too
    return sorted(l for l in details.splitlines() if l not in ("", "last_checked:")), body.strip()


def as_front_matter(template: str) -> str:
    """A shipped template with its details moved from the block at the end to
    front matter at the top."""
    body, _, block = template.partition(f"\n{BLOCK_OPEN}\n")
    details = block.rsplit(BLOCK_CLOSE, 1)[0]
    return f"{FENCE}\n{details}{FENCE}\n\n{body.rstrip()}\n"


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return ""  # matches no shipped template, so the file is kept


def private_folder(repo: Path, folder: str) -> Path:
    """``folder`` made absolute, after checking that ``repo`` is a git repo and
    that the folder is outside it. Raises ValueError otherwise."""
    if subprocess.run(["git", "-C", str(repo), "rev-parse", "--git-dir"], capture_output=True).returncode != 0:
        raise ValueError(f"not a git repo: {repo}")
    path = Path(folder).expanduser()
    if not path.is_absolute():
        path = (Path.cwd() / path).resolve()
    try:
        path.resolve().relative_to(repo.resolve())
    except ValueError:
        return path
    raise ValueError(f"{path} is inside the repo; private notes go in a folder outside it")


def set_private(repo: Path, folder: str) -> Path:
    """Store ``folder``, made absolute, as this clone's docs folder in its own
    git settings, which are never committed."""
    path = private_folder(repo, folder)
    result = subprocess.run(["git", "-C", str(repo), "config", KEY, str(path)], capture_output=True, text=True)
    if result.returncode != 0:
        raise ValueError(result.stderr.strip() or "git config failed")
    return path
