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


def scaffold(docs_dir: Path, front_matter: bool = False) -> list[tuple[Path, str]]:
    """Create the folder, INDEX.md (listing any docs already there), GLOSSARY.md
    and _templates/, keeping any file that's already there. Returns each file
    and what happened to it: created, kept or updated.

    Templates keep a doc's details in a hidden block at the end. With
    ``front_matter``, or in a folder whose templates already use it, they hold
    YAML front matter at the top instead. Asking for front matter also switches
    templates that are still exact copies of the shipped ones."""
    templates_dir = docs_dir / "_templates"
    existing = sorted(templates_dir.glob("*.md")) if templates_dir.is_dir() else []
    top = front_matter or any(_starts_with_fence(path) for path in existing)
    files = {docs_dir / "INDEX.md": render(load(docs_dir)), docs_dir / "GLOSSARY.md": GLOSSARY_HEADING}
    shipped = {}
    for template in sorted(TEMPLATES.glob("*.md")):
        text = template.read_text(encoding="utf-8")
        shipped[templates_dir / template.name] = text
        files[templates_dir / template.name] = as_front_matter(text) if top else text
    entries = []
    for path, text in files.items():
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
            entries.append((path, "created"))
        elif front_matter and path in shipped and path.read_text(encoding="utf-8") == shipped[path]:
            path.write_text(text, encoding="utf-8")
            entries.append((path, "updated"))
        else:
            entries.append((path, "kept"))
    return entries


def as_front_matter(template: str) -> str:
    """A shipped template with its details moved from the block at the end to
    front matter at the top."""
    body, _, block = template.partition(f"\n{BLOCK_OPEN}\n")
    details = block.rsplit(BLOCK_CLOSE, 1)[0]
    return f"{FENCE}\n{details}{FENCE}\n\n{body.rstrip()}\n"


def _starts_with_fence(path: Path) -> bool:
    try:
        return path.read_text(encoding="utf-8").startswith(FENCE + "\n")
    except (OSError, UnicodeDecodeError):
        return False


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
