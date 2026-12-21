"""Finding docs that are certainly wrong: broken front matter, a touched path
that no longer exists, or the wrong status for ``archive/``. Reads no git history."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .docs import Doc


@dataclass
class Finding:
    doc: Path
    reason: str


def check(repo: Path, docs: list[Doc]) -> list[Finding]:
    """Flag each doc's front matter problems, a doc under ``archive/`` whose status
    isn't ``archived``, and touched paths that no longer exist in docs that aren't
    archived or outdated."""
    findings: list[Finding] = []
    for doc in docs:
        findings += [Finding(doc.path, problem) for problem in doc.problems()]
        if doc.error:
            continue
        status = doc.meta.get("status")
        if doc.path.parts[0] == "archive":
            if status != "archived":
                findings.append(Finding(doc.path, f"in archive/ but status is '{status}'"))
            continue
        if status in ("archived", "outdated"):
            continue
        findings += [Finding(doc.path, f"touched path no longer exists: {p}")
                     for p in doc.list_field("touches") if not (repo / p).exists()]
    return findings
