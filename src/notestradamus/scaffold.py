"""Setting up a docs folder, and pointing a clone at private notes outside it."""

from __future__ import annotations

import subprocess
from pathlib import Path

from .docs import load
from .index import render
from .location import KEY

TEMPLATES = Path(__file__).parent / "templates"
GLOSSARY_HEADING = "# Glossary\n\nShared terms and their synonyms. A search for any word on a line also searches the others.\n"


def scaffold(docs_dir: Path) -> list[tuple[Path, bool]]:
    """Create the folder, INDEX.md (listing any docs already there), GLOSSARY.md
    and _templates/, keeping any file that's already there. Returns each file and whether it was created."""
    files = {docs_dir / "INDEX.md": render(load(docs_dir)), docs_dir / "GLOSSARY.md": GLOSSARY_HEADING}
    for template in sorted(TEMPLATES.glob("*.md")):
        files[docs_dir / "_templates" / template.name] = template.read_text(encoding="utf-8")
    entries = []
    for path, text in files.items():
        created = not path.exists()
        if created:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        entries.append((path, created))
    return entries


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
