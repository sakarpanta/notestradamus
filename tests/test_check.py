import tempfile
import unittest
from pathlib import Path
from unittest import mock

from notestradamus.check import check
from notestradamus.docs import load

from .helpers import commit, doc, make_repo, write


class CheckTests(unittest.TestCase):
    def setUp(self):
        self.tmp, self.repo = make_repo()
        write(self.repo, "src/retry.py", "x = 1\n")
        commit(self.repo, "add code")

    def tearDown(self):
        self.tmp.cleanup()

    def reasons(self):
        return [f.reason for f in check(self.repo, load(self.repo / "docs"))]

    def test_valid_doc_has_no_findings(self):
        write(self.repo, "docs/explainers/retry.md", doc(touches=["src/retry.py"]))
        commit(self.repo, "add doc")
        self.assertEqual(self.reasons(), [])

    def test_changed_code_is_not_a_finding(self):
        write(self.repo, "docs/explainers/retry.md", doc(touches=["src/retry.py"]))
        commit(self.repo, "add doc")
        write(self.repo, "src/retry.py", "x = 2\n")
        commit(self.repo, "change code")
        self.assertEqual(self.reasons(), [])

    def test_age_is_not_a_finding(self):
        text = doc("Rollout", "status").replace("status: current", "status: current\nlast_checked: 2000-01-01")
        write(self.repo, "docs/status/rollout.md", text)
        self.assertEqual(self.reasons(), [])

    def test_old_fields_are_ignored_whatever_they_hold(self):
        for extra in ("last_checked: soon", "last_checked: 9999-12-31", "last_checked:", "checked_at_commit: deadbee"):
            text = doc(touches=["src/retry.py"]).replace("status: current", f"status: current\n{extra}")
            write(self.repo, "docs/explainers/retry.md", text)
            self.assertEqual(self.reasons(), [], extra)

    def test_flags_missing_paths(self):
        write(self.repo, "docs/explainers/gone.md", doc(touches=["src/gone.py", "src/retry.py"]))
        self.assertEqual(self.reasons(), ["touched path no longer exists: src/gone.py"])

    def test_reports_missing_fields_and_skips_archived_and_outdated(self):
        write(self.repo, "docs/plans/no-meta.md", "# No front matter\n")
        write(self.repo, "docs/archive/old.md", doc("Old", "plan", touches=["src/gone.py"], status="archived"))
        write(self.repo, "docs/explainers/was.md", doc("Was", touches=["src/gone.py"], status="outdated"))
        self.assertEqual(self.reasons(), ["no front matter"])

    def test_flags_archive_folder_status_mismatch(self):
        write(self.repo, "docs/archive/old.md", doc("Old", "plan", touches=["src/gone.py"], status="current"))
        write(self.repo, "docs/archive/was.md", doc("Was", "plan", touches=["src/gone.py"], status="outdated"))
        self.assertEqual(sorted(self.reasons()),
                         ["in archive/ but status is 'current'", "in archive/ but status is 'outdated'"])

    def test_reads_no_git_history(self):
        with tempfile.TemporaryDirectory() as tmp:
            plain = Path(tmp)
            write(plain, "src/retry.py", "x = 1\n")
            write(plain, "docs/explainers/retry.md", doc(touches=["src/retry.py"]))
            self.assertEqual(check(plain, load(plain / "docs")), [])
            with mock.patch("subprocess.run", side_effect=AssertionError("check ran a command")):
                self.assertEqual(check(self.repo, load(plain / "docs")), [])


if __name__ == "__main__":
    unittest.main()
