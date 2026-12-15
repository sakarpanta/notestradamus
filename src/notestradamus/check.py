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


def _parse_date(value) -> date | None:
    try:
        return date.fromisoformat(str(value)) if value else None
    except ValueError:
        return None


def check(repo: Path, docs: list[Doc], max_age_days: int = 30, today: date | None = None) -> list[Finding]:
    today = today or date.today()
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
        commit = doc.meta.get("checked_at_commit")
        present = [p for p in touches if p not in missing]
        if present and commit:
            try:
                commits = _changed_since(repo, commit, present)
            except ValueError:
                findings.append(Finding(doc.path, f"unknown checked_at_commit '{commit}'"))
                continue
            if commits:
                findings.append(Finding(doc.path, f"touched code changed in {len(commits)} commit(s) since {commit}"))
        elif present:
            findings.append(Finding(doc.path, "has touches but no checked_at_commit"))
        else:
            if checked is None:
                findings.append(Finding(doc.path, "no touches and no last_checked date"))
            elif (today - checked).days > max_age_days:
                findings.append(Finding(doc.path, f"not checked in {(today - checked).days} days"))
    return findings
