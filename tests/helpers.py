import os
import subprocess
import tempfile
from pathlib import Path


def git(repo: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", "-C", str(repo), "-c", "user.name=Test", "-c", "user.email=test@example.com", *args],
        capture_output=True, text=True, check=True,
    )
    return result.stdout.strip()


def git_env(repo: Path, env: dict, *args: str) -> str:
    """``git`` with extra environment, such as GIT_COMMITTER_DATE."""
    result = subprocess.run(
        ["git", "-C", str(repo), "-c", "user.name=Test", "-c", "user.email=test@example.com", *args],
        capture_output=True, text=True, check=True, env={**os.environ, **env},
    )
    return result.stdout.strip()


def make_repo() -> tuple[tempfile.TemporaryDirectory, Path]:
    tmp = tempfile.TemporaryDirectory()
    repo = Path(tmp.name)
    git(repo, "init", "-q", "-b", "main")
    return tmp, repo


def write(repo: Path, rel: str, text: str) -> Path:
    path = repo / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def commit(repo: Path, message: str = "change") -> str:
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", message)
    return git(repo, "rev-parse", "--short", "HEAD")


def doc(title="Retry flow", type_="explainer", touches=(), status="current",
        aliases=("payment retries", "dunning"), last_checked="2026-12-01") -> str:
    lines = ["---", f"title: {title}", f"type: {type_}", f"summary: How {title.lower()} works.", "aliases:"]
    lines += [f"  - {a}" for a in aliases]
    lines.append("touches:" if touches else "touches: []")
    lines += [f"  - {t}" for t in touches]
    lines += [f"status: {status}", f"last_checked: {last_checked}", "---", "", f"# {title}", ""]
    return "\n".join(lines)
