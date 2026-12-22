"""How many commits a doc's touched code has had since the doc itself last changed.

This is a fact for the reader, never a verdict: code changing doesn't mean the
doc is wrong, only that it's worth confirming against the code."""

from __future__ import annotations

import subprocess
from datetime import datetime, timezone
from pathlib import Path

from .docs import Doc

COUNTED_TYPES = ("explainer", "status")  # the types that say how things are now


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True)


def _log(repo: Path, *args: str) -> list[str]:
    result = _git(repo, "log", "--format=%h", *args)
    if result.returncode != 0:
        raise ValueError(result.stderr.strip() or "git log failed")
    return result.stdout.split()


def _inside(path: Path, repo: Path) -> bool:
    try:
        path.resolve().relative_to(repo.resolve())
        return True
    except ValueError:
        return False


def _shallow(repo: Path) -> bool:
    result = _git(repo, "rev-parse", "--is-shallow-repository")
    return result.returncode == 0 and result.stdout.strip() == "true"


def _last_commit(repo: Path, path: Path) -> str | None:
    commits = _log(repo, "-1", "--", str(path))
    return commits[0] if commits else None


def _since_commit(repo: Path, commit: str, paths: list[str]) -> list[str]:
    return _log(repo, f"{commit}..HEAD", "--", *paths)


def _since_time(repo: Path, when: datetime, paths: list[str]) -> list[str]:
    """Commits to ``paths`` that are dated after ``when``, or that reached HEAD
    after it. The first-parent pass catches a merge that brought in commits
    written before ``when``; HEAD's reflog catches older commits that arrived by
    fast-forward, rebase or checkout. When the reflog starts after ``when``,
    git gives its first entry, and everything after that arrived later anyway."""
    since = when.isoformat(timespec="seconds")
    commits: dict[str, None] = {}  # a dict drops repeats without a scan of the list each time
    ranges = [["--first-parent", f"--since={since}"], [f"--since={since}"]]
    then = _git(repo, "rev-parse", "--verify", "-q", f"HEAD@{{{since}}}").stdout.strip()
    if then:
        ranges.append([f"{then}..HEAD"])
    for extra in ranges:
        commits.update(dict.fromkeys(_log(repo, *extra, "--", *paths)))
    return list(commits)


def changed_since(repo: Path, doc: Doc, docs_dir: Path) -> int | None:
    """The number of commits to the doc's existing ``touches`` paths after the doc
    last changed: after its last commit, or, for a doc with no commit in the repo,
    after its file was last modified. None when there's nothing to count."""
    if doc.error or doc.meta.get("type") not in COUNTED_TYPES:
        return None
    if doc.meta.get("status") in ("outdated", "archived") or doc.path.parts[0] == "archive":
        return None
    paths = [p for p in doc.list_field("touches") if (repo / p).exists() and _inside(repo / p, repo)]
    if not paths or _shallow(repo):
        return None
    file = docs_dir / doc.path
    try:
        last = _last_commit(repo, file) if _inside(file, repo) else None
        if last:
            return len(_since_commit(repo, last, paths))
        modified = int(file.stat().st_mtime) + 1  # a commit in the same second counts as before the write
        return len(_since_time(repo, datetime.fromtimestamp(modified, timezone.utc), paths))
    except (ValueError, OSError):
        return None


def line(count: int | None) -> str | None:
    """The line ``find`` shows under a result, or None when there's nothing to say."""
    if not count:
        return None
    commits = "commit" if count == 1 else "commits"
    return f"{count} {commits} to the touched files since this doc last changed; confirm against the code"
