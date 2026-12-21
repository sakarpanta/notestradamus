import tempfile
import unittest
from pathlib import Path
from unittest import mock

from notestradamus import hooks
from notestradamus.hooks import CAP, docs_folder, index_context
from notestradamus.scaffold import scaffold

from .helpers import doc, git, make_repo, write


class HookCase(unittest.TestCase):
    def setUp(self):
        self.tmp, repo = make_repo()
        self.repo = repo.resolve()
        self.folder = self.repo / "docs"

    def tearDown(self):
        self.tmp.cleanup()

    def set_up_docs(self, *names):
        """A set-up docs folder holding one valid doc per name."""
        for name in names:
            write(self.repo, f"docs/explainers/{name}.md", doc(name.replace("-", " ").capitalize()))
        scaffold(self.folder)

    def session(self, cwd=None):
        return {"cwd": str(cwd or self.repo), "hook_event_name": "SessionStart", "source": "startup"}


class IndexContextTests(HookCase):
    def test_small_index_is_loaded_whole_and_names_the_folder(self):
        self.set_up_docs("retry-flow")
        text = index_context(self.session())
        index = (self.folder / "INDEX.md").read_text(encoding="utf-8")
        self.assertEqual(text, (
            f"Notestradamus: this repo's docs index, loaded from {self.folder}/INDEX.md. "
            "This is the whole file, so don't read it again. "
            f"Its links are relative to {self.folder}. "
            "Before searching code to learn how something works, open the docs below that match.\n\n" + index))

    def test_cap_is_inclusive_and_a_longer_index_becomes_one_line(self):
        self.set_up_docs("retry-flow", "billing")
        size = len((self.folder / "INDEX.md").read_text(encoding="utf-8"))
        with mock.patch.object(hooks, "CAP", size):
            self.assertIn("This is the whole file", index_context(self.session()))
        with mock.patch.object(hooks, "CAP", size - 1):
            self.assertEqual(index_context(self.session()), (
                f"Notestradamus: this repo's working docs are indexed at {self.folder}/INDEX.md (2 docs). "
                "Before searching code to learn how something works, read it and open the docs that match."))

    def test_cap_is_4000(self):
        self.assertEqual(CAP, 4000)

    def test_silent_when_the_index_lists_no_docs(self):
        self.set_up_docs()
        self.assertIsNone(index_context(self.session()))

    def test_silent_where_notestradamus_was_not_set_up(self):
        self.assertIsNone(index_context(self.session()))  # no docs folder at all
        write(self.repo, "docs/guide.md", "# Guide\n")
        self.assertIsNone(index_context(self.session()))  # docs folder, no index
        write(self.repo, "docs/index.md", "# Welcome\n\n- [Guide](guide.md)\n")
        self.assertIsNone(index_context(self.session()))  # a docs site's home page
        write(self.repo, "docs/INDEX.md", "# Docs index\n\n- [Guide](guide.md)\n")
        self.assertIsNone(index_context(self.session()))  # an index written by hand
        self.assertIsNone(docs_folder(self.repo))

    def test_session_in_a_subfolder_uses_the_repo_docs(self):
        self.set_up_docs("retry-flow")
        (self.repo / "src").mkdir()
        self.assertIn(f"loaded from {self.folder}/INDEX.md", index_context(self.session(self.repo / "src")))

    def test_private_notes_folder_is_named(self):
        with tempfile.TemporaryDirectory() as notes:
            notes = Path(notes).resolve()
            write(notes, "explainers/retry-flow.md", doc())
            scaffold(notes)
            git(self.repo, "config", "notestradamus.docs", str(notes))
            self.assertIn(f"loaded from {notes}/INDEX.md", index_context(self.session()))
            self.assertIn(f"Its links are relative to {notes}.", index_context(self.session()))

    def test_payload_without_a_usable_cwd_is_silent(self):
        for payload in ({}, {"cwd": 5}, {"cwd": ""}):
            self.assertIsNone(index_context(payload))


if __name__ == "__main__":
    unittest.main()
