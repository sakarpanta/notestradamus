import os
import tempfile
import unittest
from pathlib import Path

from notestradamus.docs import load
from notestradamus.index import render
from notestradamus.location import KEY
from notestradamus.scaffold import GLOSSARY_HEADING, TEMPLATES, scaffold, set_private

from .helpers import doc, git, make_repo, write

TYPES = ["decision.md", "explainer.md", "investigation.md", "plan.md", "status.md"]


class ScaffoldTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.docs = Path(self.tmp.name) / "docs"

    def tearDown(self):
        self.tmp.cleanup()

    def test_scaffold_creates_folder_index_glossary_and_templates(self):
        entries = scaffold(self.docs)
        self.assertEqual((self.docs / "INDEX.md").read_text(encoding="utf-8"), render([]))
        self.assertEqual((self.docs / "GLOSSARY.md").read_text(encoding="utf-8"), GLOSSARY_HEADING)
        self.assertEqual(sorted(p.name for p in (self.docs / "_templates").iterdir()), TYPES)
        self.assertTrue(entries)
        self.assertEqual({state for _, state in entries}, {"created"})

    def test_front_matter_templates_hold_the_same_details_at_the_top(self):
        from notestradamus.frontmatter import split
        scaffold(self.docs, front_matter=True)
        for name in TYPES:
            text = (self.docs / "_templates" / name).read_text(encoding="utf-8")
            self.assertTrue(text.startswith("---\ntitle:\n"), name)
            self.assertNotIn("<!-- notestradamus", text, name)
            self.assertIn("\n---\n\n# Title\n", text, name)
            shipped = (TEMPLATES / name).read_text(encoding="utf-8")
            self.assertEqual(split(text)[0], split(shipped)[0], name)

    def test_asking_for_front_matter_switches_untouched_templates_only(self):
        scaffold(self.docs)
        write(self.docs, "_templates/plan.md", "my plan template\n")
        entries = dict(scaffold(self.docs, front_matter=True))
        self.assertEqual(entries[self.docs / "_templates/explainer.md"], "updated")
        self.assertEqual(entries[self.docs / "_templates/plan.md"], "kept")
        self.assertEqual(entries[self.docs / "INDEX.md"], "kept")
        self.assertTrue((self.docs / "_templates/explainer.md").read_text(encoding="utf-8").startswith("---\n"))
        self.assertEqual((self.docs / "_templates/plan.md").read_text(encoding="utf-8"), "my plan template\n")

    def test_plain_init_keeps_a_front_matter_folder_in_front_matter(self):
        scaffold(self.docs, front_matter=True)
        (self.docs / "_templates" / "status.md").unlink()
        entries = dict(scaffold(self.docs))
        self.assertEqual(entries[self.docs / "_templates/status.md"], "created")
        self.assertEqual(entries[self.docs / "_templates/explainer.md"], "kept")
        self.assertTrue((self.docs / "_templates/status.md").read_text(encoding="utf-8").startswith("---\n"))

    def test_scaffold_keeps_existing_files(self):
        write(self.docs, "GLOSSARY.md", "# Glossary\n\n- a = b\n")
        write(self.docs, "_templates/plan.md", "my plan template\n")
        entries = dict(scaffold(self.docs))
        self.assertEqual((self.docs / "GLOSSARY.md").read_text(encoding="utf-8"), "# Glossary\n\n- a = b\n")
        self.assertEqual((self.docs / "_templates/plan.md").read_text(encoding="utf-8"), "my plan template\n")
        self.assertEqual(entries[self.docs / "GLOSSARY.md"], "kept")
        self.assertEqual(entries[self.docs / "_templates/plan.md"], "kept")
        self.assertEqual({state for _, state in scaffold(self.docs)}, {"kept"})

    def test_scaffold_indexes_docs_already_in_the_folder(self):
        write(self.docs, "explainers/retry.md", doc())
        scaffold(self.docs)
        index = (self.docs / "INDEX.md").read_text(encoding="utf-8")
        self.assertEqual(index, render(load(self.docs)))
        self.assertIn("explainers/retry.md", index)

    def test_scaffold_makes_no_type_folders(self):
        scaffold(self.docs)
        self.assertEqual(sorted(p.name for p in self.docs.iterdir()), ["GLOSSARY.md", "INDEX.md", "_templates"])

    def test_set_private_stores_absolute_expanded_path(self):
        tmp, repo = make_repo()
        self.addCleanup(tmp.cleanup)
        self.assertEqual(set_private(repo, "~/notes/x"), Path.home() / "notes" / "x")
        self.assertEqual(git(repo, "config", "--get", KEY), str(Path.home() / "notes" / "x"))
        cwd = os.getcwd()
        self.addCleanup(os.chdir, cwd)
        os.chdir(repo)
        expected = (repo / ".." / "notes").resolve()
        self.assertEqual(set_private(repo, "../notes"), expected)
        self.assertEqual(git(repo, "config", "--get", KEY), str(expected))

    def test_set_private_outside_git_repo_raises(self):
        with self.assertRaises(ValueError) as ctx:
            set_private(Path(self.tmp.name), "~/notes/x")
        self.assertIn("not a git repo", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
