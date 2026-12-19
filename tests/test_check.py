import tempfile
import unittest
from datetime import date
from pathlib import Path

from notestradamus.check import check
from notestradamus.docs import load

from .helpers import commit, doc, git, git_env, make_repo, write


class CheckTests(unittest.TestCase):
    def setUp(self):
        self.tmp, self.repo = make_repo()
        write(self.repo, "src/retry.py", "x = 1\n")
        commit(self.repo, "add code")

    def tearDown(self):
        self.tmp.cleanup()

    def reasons(self, **kw):
        findings = check(self.repo, load(self.repo / "docs"), **kw)
        return [f.reason for f in findings]

    def test_current_doc_has_no_findings(self):
        write(self.repo, "docs/explainers/retry.md", doc(touches=["src/retry.py"]))
        commit(self.repo, "add doc")
        self.assertEqual(self.reasons(), [])

    def test_flags_doc_when_touched_code_changes_after_doc_commit(self):
        write(self.repo, "docs/explainers/retry.md", doc(touches=["src/retry.py"]))
        doc_commit = commit(self.repo, "add doc")
        write(self.repo, "src/retry.py", "x = 2\n")
        commit(self.repo, "change code")
        self.assertEqual(self.reasons(), [f"touched code changed in 1 commit(s) since {doc_commit}"])

    def test_doc_edited_with_its_code_counts_as_checked(self):  # a squash merge
        write(self.repo, "docs/explainers/retry.md", doc(touches=["src/retry.py"]))
        write(self.repo, "src/retry.py", "x = 2\n")
        commit(self.repo, "squash")
        self.assertEqual(self.reasons(), [])

    def test_editing_the_doc_marks_it_checked(self):
        write(self.repo, "docs/explainers/retry.md", doc(touches=["src/retry.py"]))
        commit(self.repo, "add doc")
        write(self.repo, "src/retry.py", "x = 2\n")
        commit(self.repo, "change code")
        write(self.repo, "docs/explainers/retry.md", doc(touches=["src/retry.py"], last_checked="2026-12-15"))
        commit(self.repo, "re-verify")
        self.assertEqual(self.reasons(), [])

    def test_uncommitted_doc_checked_today_is_not_flagged(self):
        write(self.repo, "docs/explainers/retry.md",
              doc(touches=["src/retry.py"], last_checked=date.today().isoformat()))
        self.assertEqual(self.reasons(), [])

    def test_uncommitted_doc_flagged_by_commits_after_last_checked(self):
        write(self.repo, "docs/explainers/retry.md", doc(touches=["src/retry.py"], last_checked="2000-01-01"))
        self.assertEqual(self.reasons(), ["touched code changed in 1 commit(s) since last_checked 2000-01-01"])

    def test_uncommitted_doc_on_the_last_possible_day_is_reported_not_crashed(self):
        write(self.repo, "docs/explainers/retry.md", doc(touches=["src/retry.py"], last_checked="9999-12-31"))
        self.assertEqual(self.reasons(), ["last_checked 9999-12-31 is in the future"])

    def test_doc_outside_repo_uses_last_checked(self):
        outside = tempfile.TemporaryDirectory()
        self.addCleanup(outside.cleanup)
        folder = Path(outside.name)
        write(folder, "explainers/retry.md", doc(touches=["src/retry.py"], last_checked="2000-01-01"))
        findings = check(self.repo, load(folder), docs_dir=folder)
        self.assertEqual([f.reason for f in findings],
                         ["touched code changed in 1 commit(s) since last_checked 2000-01-01"])
        write(folder, "explainers/retry.md", doc(touches=["src/retry.py"], last_checked=date.today().isoformat()))
        self.assertEqual(check(self.repo, load(folder), docs_dir=folder), [])

    def test_doc_with_no_commit_and_no_last_checked_is_flagged(self):
        text = "\n".join(l for l in doc(touches=["src/retry.py"]).splitlines() if not l.startswith("last_checked"))
        write(self.repo, "docs/explainers/retry.md", text)
        self.assertIn("no commit and no last_checked date to check against", self.reasons())

    def test_ignores_old_checked_at_commit_field(self):
        text = doc(touches=["src/retry.py"]).replace("last_checked:", "checked_at_commit: deadbee\nlast_checked:")
        write(self.repo, "docs/explainers/retry.md", text)
        commit(self.repo, "add doc")
        self.assertEqual(self.reasons(), [])

    def test_reports_when_git_history_is_unavailable(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        repo = Path(tmp.name)
        write(repo, "src/retry.py", "x = 1\n")
        write(repo, "docs/explainers/retry.md", doc(touches=["src/retry.py"]))
        reasons = [f.reason for f in check(repo, load(repo / "docs"))]
        self.assertEqual(len(reasons), 1)
        self.assertTrue(reasons[0].startswith("git history unavailable"), reasons[0])

    def test_reports_shallow_clone_instead_of_passing(self):
        write(self.repo, "docs/explainers/retry.md", doc(touches=["src/retry.py"]))
        commit(self.repo, "add doc")
        write(self.repo, "src/retry.py", "x = 2\n")
        commit(self.repo, "change code")
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        clone = Path(tmp.name) / "clone"
        git(self.repo, "clone", "-q", "--depth", "1", f"file://{self.repo}", str(clone))
        reasons = [f.reason for f in check(clone, load(clone / "docs"))]
        self.assertEqual(len(reasons), 1)
        self.assertIn("shallow clone", reasons[0])

    def test_ignores_changes_to_untouched_code(self):
        write(self.repo, "docs/explainers/retry.md", doc(touches=["src/retry.py"]))
        commit(self.repo, "add doc")
        write(self.repo, "src/other.py", "y = 1\n")
        commit(self.repo, "other change")
        self.assertEqual(self.reasons(), [])

    def test_flags_missing_paths(self):
        write(self.repo, "docs/explainers/gone.md", doc(touches=["src/gone.py"]))
        commit(self.repo, "add doc")
        self.assertEqual(self.reasons(), ["touched path no longer exists: src/gone.py"])

    def test_docs_without_touches_fall_back_to_age(self):
        write(self.repo, "docs/status/rollout.md", doc("Rollout", "status", last_checked="2026-10-01"))
        self.assertEqual(self.reasons(today=date(2026, 12, 15)), ["not checked in 75 days"])
        self.assertEqual(self.reasons(today=date(2026, 10, 20)), [])

    def test_reports_missing_fields_and_skips_archived(self):
        write(self.repo, "docs/plans/no-meta.md", "# No front matter\n")
        write(self.repo, "docs/archive/old.md", doc("Old", "plan", touches=["src/gone.py"], status="archived"))
        self.assertEqual(self.reasons(), ["no front matter"])

    def test_flags_last_checked_more_than_a_day_ahead(self):
        write(self.repo, "docs/status/rollout.md", doc("Rollout", "status", last_checked="2026-12-17"))
        write(self.repo, "docs/explainers/retry.md", doc(touches=["src/retry.py"], last_checked="2026-12-17"))
        commit(self.repo, "add docs")
        self.assertEqual(self.reasons(today=date(2026, 12, 15)), ["last_checked 2026-12-17 is in the future"] * 2)
        self.assertEqual(self.reasons(today=date(2026, 12, 16)), [])  # one day ahead is timezone slack

    def test_flags_archive_folder_status_mismatch_and_skips_staleness(self):
        write(self.repo, "docs/archive/old.md", doc("Old", "plan", touches=["src/gone.py"], status="current"))
        write(self.repo, "docs/archive/stale.md", doc("Stale", "plan", touches=["src/gone.py"], status="outdated"))
        self.assertEqual(sorted(self.reasons()), ["in archive/ but status is 'current'", "in archive/ but status is 'outdated'"])


    def test_uncommitted_doc_flagged_by_a_merge_after_last_checked(self):
        dated = lambda day: {"GIT_AUTHOR_DATE": f"{day}T12:00:00", "GIT_COMMITTER_DATE": f"{day}T12:00:00"}
        write(self.repo, "src/other.py", "y = 1\n")
        git_env(self.repo, dated("2000-01-01"), "add", "-A")
        git_env(self.repo, dated("2000-01-01"), "commit", "-q", "-m", "old code")
        git(self.repo, "checkout", "-q", "-b", "feature")
        write(self.repo, "src/other.py", "y = 2\n")
        git_env(self.repo, dated("2001-01-01"), "commit", "-q", "-am", "feature work")
        git(self.repo, "checkout", "-q", "main")
        git(self.repo, "merge", "-q", "--no-ff", "-m", "merge feature", "feature")
        write(self.repo, "docs/explainers/other.md", doc(touches=["src/other.py"], last_checked="2002-01-01"))
        self.assertEqual(self.reasons(), ["touched code changed in 1 commit(s) since last_checked 2002-01-01"])

if __name__ == "__main__":
    unittest.main()
