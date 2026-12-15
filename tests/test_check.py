import unittest
from datetime import date

from notestradamus.check import check
from notestradamus.docs import load

from .helpers import commit, doc, make_repo, write


class CheckTests(unittest.TestCase):
    def setUp(self):
        self.tmp, self.repo = make_repo()
        write(self.repo, "src/retry.py", "x = 1\n")
        self.base = commit(self.repo, "add code")

    def tearDown(self):
        self.tmp.cleanup()

    def reasons(self, **kw):
        findings = check(self.repo, load(self.repo / "docs"), **kw)
        return [f.reason for f in findings]

    def test_current_doc_has_no_findings(self):
        write(self.repo, "docs/explainers/retry.md", doc(touches=["src/retry.py"], commit_=self.base))
        commit(self.repo, "add doc")
        self.assertEqual(self.reasons(), [])

    def test_flags_doc_when_touched_code_changes(self):
        write(self.repo, "docs/explainers/retry.md", doc(touches=["src/retry.py"], commit_=self.base))
        write(self.repo, "src/retry.py", "x = 2\n")
        commit(self.repo, "change code")
        self.assertEqual(self.reasons(), [f"touched code changed in 1 commit(s) since {self.base}"])

    def test_ignores_changes_to_untouched_code(self):
        write(self.repo, "docs/explainers/retry.md", doc(touches=["src/retry.py"], commit_=self.base))
        write(self.repo, "src/other.py", "y = 1\n")
        commit(self.repo, "other change")
        self.assertEqual(self.reasons(), [])

    def test_flags_missing_paths_and_unknown_commits(self):
        write(self.repo, "docs/explainers/gone.md", doc(touches=["src/gone.py"], commit_=self.base))
        write(self.repo, "docs/explainers/bad.md", doc("Bad", touches=["src/retry.py"], commit_="deadbee"))
        reasons = self.reasons()
        self.assertIn("touched path no longer exists: src/gone.py", reasons)
        self.assertIn("unknown checked_at_commit 'deadbee'", reasons)

    def test_docs_without_touches_fall_back_to_age(self):
        write(self.repo, "docs/status/rollout.md", doc("Rollout", "status", last_checked="2026-10-01"))
        self.assertEqual(self.reasons(today=date(2026, 12, 15)), ["not checked in 75 days"])
        self.assertEqual(self.reasons(today=date(2026, 10, 20)), [])

    def test_reports_missing_fields_and_skips_archived(self):
        write(self.repo, "docs/plans/no-meta.md", "# No front matter\n")
        write(self.repo, "docs/archive/old.md", doc("Old", "plan", touches=["src/gone.py"], status="archived"))
        self.assertEqual(self.reasons(), ["no front matter"])


if __name__ == "__main__":
    unittest.main()
