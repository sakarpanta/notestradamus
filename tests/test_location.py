import tempfile
import unittest
from pathlib import Path

from notestradamus.location import Location, resolve, show

from .helpers import git, make_repo


class LocationTests(unittest.TestCase):
    def setUp(self):
        self.tmp, self.repo = make_repo()
        self.repo = self.repo.resolve()

    def tearDown(self):
        self.tmp.cleanup()

    def test_show_normalizes_a_path_that_leaves_the_repo(self):
        self.assertEqual(show(self.repo / "../notes/x.md", self.repo), str(self.repo.parent / "notes" / "x.md"))
        self.assertEqual(show(self.repo / "docs/../docs/x.md", self.repo), "docs/x.md")

    def test_default_is_docs(self):
        self.assertEqual(resolve(self.repo, None), Location(self.repo / "docs", "default"))

    def test_git_setting_wins_over_default(self):
        notes = self.repo.parent / "notes"
        git(self.repo, "config", "notestradamus.docs", str(notes))
        self.assertEqual(resolve(self.repo, None), Location(notes, "git config notestradamus.docs"))

    def test_flag_wins_over_git_setting(self):
        git(self.repo, "config", "notestradamus.docs", "/somewhere/else")
        self.assertEqual(resolve(self.repo, "other"), Location(self.repo / "other", "--docs"))
        self.assertEqual(resolve(self.repo, "/abs/notes"), Location(Path("/abs/notes"), "--docs"))

    def test_git_setting_expands_tilde(self):
        git(self.repo, "config", "notestradamus.docs", "~/notes/x")
        self.assertEqual(resolve(self.repo, None).path, Path.home() / "notes" / "x")

    def test_resolve_outside_a_git_repo_uses_default(self):
        with tempfile.TemporaryDirectory() as plain:
            self.assertEqual(resolve(Path(plain), None), Location(Path(plain) / "docs", "default"))

    def test_show_relative_inside_and_absolute_outside(self):
        self.assertEqual(show(self.repo / "docs" / "a.md", self.repo), "docs/a.md")
        outside = Path("/elsewhere/notes/a.md")
        self.assertEqual(show(outside, self.repo), str(outside))


if __name__ == "__main__":
    unittest.main()
