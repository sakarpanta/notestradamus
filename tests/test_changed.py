import os
import tempfile
import time
import unittest
from pathlib import Path

from notestradamus.changed import COUNTED_TYPES, changed_since, line
from notestradamus.docs import load

from .helpers import commit, doc, git, git_env, make_repo, write

PAST = 946684800  # 2000-01-01, before every commit these tests make


class ChangedSinceTests(unittest.TestCase):
    def setUp(self):
        self.tmp, self.repo = make_repo()
        write(self.repo, "src/retry.py", "x = 1\n")
        commit(self.repo, "add code")

    def tearDown(self):
        self.tmp.cleanup()

    def count(self, folder=None, repo=None):
        folder = folder or (repo or self.repo) / "docs"
        (found,) = load(folder)
        return changed_since(repo or self.repo, found, folder)

    def change_code(self, text):
        write(self.repo, "src/retry.py", text)
        commit(self.repo, "change code")

    def test_counts_commits_to_touched_files_after_the_docs_last_commit(self):
        write(self.repo, "docs/explainers/retry.md", doc(touches=["src/retry.py"]))
        commit(self.repo, "add doc")
        self.assertEqual(self.count(), 0)
        self.change_code("x = 2\n")
        self.change_code("x = 3\n")
        write(self.repo, "src/other.py", "y = 1\n")
        commit(self.repo, "untouched code")
        self.assertEqual(self.count(), 2)

    def test_doc_committed_with_its_code_counts_zero(self):  # a squash merge
        write(self.repo, "docs/explainers/retry.md", doc(touches=["src/retry.py"]))
        write(self.repo, "src/retry.py", "x = 2\n")
        commit(self.repo, "squash")
        self.assertEqual(self.count(), 0)

    def test_committing_an_edit_to_the_doc_resets_the_count(self):
        write(self.repo, "docs/explainers/retry.md", doc(touches=["src/retry.py"]))
        commit(self.repo, "add doc")
        self.change_code("x = 2\n")
        write(self.repo, "docs/explainers/retry.md", doc(touches=["src/retry.py"], aliases=("dunning",)))
        commit(self.repo, "edit doc")
        self.assertEqual(self.count(), 0)

    def test_uncommitted_doc_counts_from_its_modified_time(self):
        path = write(self.repo, "docs/explainers/retry.md", doc(touches=["src/retry.py"]))
        os.utime(path, (PAST, PAST))
        self.assertEqual(self.count(), 1)
        later = time.time() + 3600
        os.utime(path, (later, later))
        self.assertEqual(self.count(), 0)

    def test_private_notes_outside_the_repo_count_from_modified_time(self):
        with tempfile.TemporaryDirectory() as notes:
            path = write(Path(notes), "explainers/retry.md", doc(touches=["src/retry.py"]))
            os.utime(path, (PAST, PAST))
            self.assertEqual(self.count(folder=Path(notes)), 1)
            later = time.time() + 3600
            os.utime(path, (later, later))
            self.assertEqual(self.count(folder=Path(notes)), 0)

    def test_merge_of_older_commits_after_the_modified_time_counts(self):
        dated = lambda day: {"GIT_AUTHOR_DATE": f"{day}T12:00:00", "GIT_COMMITTER_DATE": f"{day}T12:00:00"}
        write(self.repo, "src/other.py", "y = 1\n")
        git_env(self.repo, dated("2000-01-01"), "add", "-A")
        git_env(self.repo, dated("2000-01-01"), "commit", "-q", "-m", "old code")
        git(self.repo, "checkout", "-q", "-b", "feature")
        write(self.repo, "src/other.py", "y = 2\n")
        git_env(self.repo, dated("2001-01-01"), "commit", "-q", "-am", "feature work")
        git(self.repo, "checkout", "-q", "main")
        path = write(self.repo, "docs/explainers/other.md", doc(touches=["src/other.py"]))
        os.utime(path, (1009843200, 1009843200))  # 2002-01-01: after both commits, before the merge
        git(self.repo, "merge", "-q", "--no-ff", "-m", "merge feature", "feature")
        self.assertEqual(self.count(), 1)

    def test_older_commits_that_arrive_by_fast_forward_count_for_a_private_note(self):
        at = lambda day: {"GIT_COMMITTER_DATE": f"{day}T00:00:00Z", "GIT_AUTHOR_DATE": f"{day}T00:00:00Z"}
        with tempfile.TemporaryDirectory() as tmp:
            clone = Path(tmp) / "clone"
            git_env(self.repo, at("2027-06-01"), "clone", "-q", str(self.repo), str(clone))
            write(self.repo, "src/retry.py", "x = 2\n")
            git_env(self.repo, at("2027-02-01"), "commit", "-q", "-am", "teammate's older commit")
            notes = Path(tmp) / "notes"
            path = write(notes, "explainers/retry.md", doc(touches=["src/retry.py"]))
            os.utime(path, (1814400000, 1814400000))  # 2027-07-01: after the clone and every earlier commit, before the pull
            self.assertEqual(self.count(folder=notes, repo=clone), 0)
            git_env(clone, at("2027-08-01"), "pull", "-q", "--ff-only")
            self.assertEqual(self.count(folder=notes, repo=clone), 1)

    def test_unreadable_path_beside_a_readable_one_still_counts_the_readable_one(self):
        outside = tempfile.NamedTemporaryFile(dir=self.repo.parent, suffix=".py")
        self.addCleanup(outside.close)
        rel = os.path.relpath(outside.name, self.repo)
        path = write(self.repo, "docs/explainers/retry.md", doc(touches=[rel, "/etc/hosts", "src/retry.py"]))
        os.utime(path, (PAST, PAST))
        self.assertEqual(self.count(), 1)

    def test_only_explainers_and_status_docs_are_counted(self):
        self.assertEqual(COUNTED_TYPES, ("explainer", "status"))
        for type_, expected in (("explainer", 1), ("status", 1), ("plan", None), ("investigation", None),
                                ("decision", None)):
            path = write(self.repo, "docs/x.md", doc(type_=type_, touches=["src/retry.py"]))
            os.utime(path, (PAST, PAST))
            self.assertEqual(self.count(), expected, type_)

    def test_none_when_there_is_nothing_to_count(self):
        for text in (doc(), doc(touches=["src/gone.py"]), doc(touches=["src/retry.py"], status="outdated"),
                     doc(touches=["src/retry.py"], status="archived")):
            path = write(self.repo, "docs/explainers/retry.md", text)
            os.utime(path, (PAST, PAST))
            self.assertIsNone(self.count(), text)
        path.unlink()
        path = write(self.repo, "docs/archive/retry.md", doc(touches=["src/retry.py"]))
        os.utime(path, (PAST, PAST))
        self.assertIsNone(self.count())

    def test_missing_path_beside_a_present_one_still_counts_the_present_one(self):
        path = write(self.repo, "docs/explainers/retry.md", doc(touches=["src/gone.py", "src/retry.py"]))
        os.utime(path, (PAST, PAST))
        self.assertEqual(self.count(), 1)

    def test_path_outside_the_repo_is_none_not_a_crash(self):
        outside = tempfile.NamedTemporaryFile(dir=self.repo.parent, suffix=".py")
        self.addCleanup(outside.close)
        rel = os.path.relpath(outside.name, self.repo)
        path = write(self.repo, "docs/explainers/retry.md", doc(touches=[rel]))
        os.utime(path, (PAST, PAST))
        self.assertIsNone(self.count())

    def test_none_in_a_shallow_clone(self):
        write(self.repo, "docs/explainers/retry.md", doc(touches=["src/retry.py"]))
        commit(self.repo, "add doc")
        self.change_code("x = 2\n")
        with tempfile.TemporaryDirectory() as tmp:
            clone = Path(tmp) / "clone"
            git(self.repo, "clone", "-q", "--depth", "1", f"file://{self.repo}", str(clone))
            self.assertIsNone(self.count(repo=clone))

    def test_none_outside_a_git_repo(self):
        with tempfile.TemporaryDirectory() as tmp:
            plain = Path(tmp)
            write(plain, "src/retry.py", "x = 1\n")
            path = write(plain, "docs/explainers/retry.md", doc(touches=["src/retry.py"]))
            os.utime(path, (PAST, PAST))
            self.assertIsNone(self.count(repo=plain))


class LineTests(unittest.TestCase):
    def test_line_names_the_count_and_what_to_do(self):
        self.assertEqual(line(1), "1 commit to the touched files since this doc last changed; confirm against the code")
        self.assertEqual(line(3), "3 commits to the touched files since this doc last changed; confirm against the code")

    def test_no_line_for_zero_or_nothing_to_count(self):
        self.assertIsNone(line(0))
        self.assertIsNone(line(None))


if __name__ == "__main__":
    unittest.main()
