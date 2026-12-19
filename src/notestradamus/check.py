"""Finding docs that may be out of date because the code they touch changed."""

from __future__ import annotations

import subprocess
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

from .docs import Doc


@dataclass
class Finding:
    doc: Path
    reason: str


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True)


def _changed_since(repo: Path, commit: str, paths: list[str]) -> list[str]:
    result = _git(repo, "log", "--format=%h", f"{commit}..HEAD", "--", *paths)
    if result.returncode != 0:
        raise ValueError(result.stderr.strip() or f"git log failed for {commit}")
    return result.stdout.split()


def _changed_after(repo: Path, day: date, paths: list[str]) -> list[str]:
    """Commits to ``paths`` after ``day``; commits from the day itself don't count.
    The first-parent pass also catches a merge that brought in older commits."""
    if day >= date.max:
        return []
    since = f"{day + timedelta(days=1)}T00:00:00"
    commits: list[str] = []
    for extra in ([], ["--first-parent"]):
        result = _git(repo, "log", "--format=%h", *extra, f"--since={since}", "--", *paths)
        if result.returncode != 0:
            raise ValueError(result.stderr.strip() or "git log failed")
        commits += [c for c in result.stdout.split() if c not in commits]
    return commits


def _inside(path: Path, repo: Path) -> bool:
    try:
        path.resolve().relative_to(repo.resolve())
        return True
    except ValueError:
        return False


def _last_commit(repo: Path, path: Path) -> str | None:
    """The short hash of the last commit that changed ``path``, or None if it
    has none yet. Raises ValueError when git can't read the history."""
    result = _git(repo, "log", "-1", "--format=%h", "--", str(path))
    if result.returncode != 0:
        raise ValueError(result.stderr.strip() or "git log failed")
    return result.stdout.strip() or None


def _shallow(repo: Path) -> bool:
    result = _git(repo, "rev-parse", "--is-shallow-repository")
    return result.returncode == 0 and result.stdout.strip() == "true"


def _parse_date(value) -> date | None:
    try:
        return date.fromisoformat(str(value)) if value else None
    except ValueError:
        return None


def check(repo: Path, docs: list[Doc], max_age_days: int = 30, today: date | None = None,
          docs_dir: Path | None = None) -> list[Finding]:
    """Flag docs whose touched code changed after the doc's own last commit, or
    after its ``last_checked`` day when it has no commit in the repo (private
    notes outside it, or not committed yet), or that are malformed, misfiled
    or past ``max_age_days`` with no touches."""
    today = today or date.today()
    docs_dir = docs_dir or repo / "docs"
    shallow = _shallow(repo)
    findings: list[Finding] = []
    for doc in docs:
        for problem in doc.problems():
            findings.append(Finding(doc.path, problem))
        if doc.error:
            continue
        status = doc.meta.get("status")
        if doc.path.parts[0] == "archive":
            if status != "archived":
                findings.append(Finding(doc.path, f"in archive/ but status is '{status}'"))
            continue
        if status in ("archived", "outdated"):
            continue
        checked = _parse_date(doc.meta.get("last_checked"))
        if checked and checked > today + timedelta(days=1):
            findings.append(Finding(doc.path, f"last_checked {checked} is in the future"))
        touches = doc.list_field("touches")
        missing = [p for p in touches if not (repo / p).exists()]
        for path in missing:
            findings.append(Finding(doc.path, f"touched path no longer exists: {path}"))
        present = [p for p in touches if p not in missing]
        if present and shallow:
            findings.append(Finding(doc.path, "git history unavailable: shallow clone; "
                                              "fetch the full history (fetch-depth: 0 on GitHub Actions)"))
        elif present:
            path = docs_dir / doc.path
            try:
                last = _last_commit(repo, path) if _inside(path, repo) else None
                if last:
                    commits, since = _changed_since(repo, last, present), last
                elif checked:
                    commits, since = _changed_after(repo, checked, present), f"last_checked {checked}"
                else:
                    findings.append(Finding(doc.path, "no commit and no last_checked date to check against"))
                    continue
            except ValueError as exc:
                findings.append(Finding(doc.path, f"git history unavailable: {exc}"))
                continue
            if commits:
                findings.append(Finding(doc.path, f"touched code changed in {len(commits)} commit(s) since {since}"))
        else:
            if checked is None:
                findings.append(Finding(doc.path, "no touches and no last_checked date"))
            elif (today - checked).days > max_age_days:
                findings.append(Finding(doc.path, f"not checked in {(today - checked).days} days"))
    return findings
