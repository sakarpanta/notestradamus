import os
import tempfile
import unittest
from pathlib import Path

from notestradamus.docs import load
from notestradamus.index import render
from notestradamus.location import KEY
from notestradamus.scaffold import GLOSSARY_HEADING, TEMPLATES, as_front_matter, scaffold, set_private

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

    def old_template(self, name):
        """A template as versions up to 0.2.0 shipped it."""
        lines = as_front_matter((TEMPLATES / name).read_text(encoding="utf-8")).split("\n")
        lines.remove("status: draft")
        lines[lines.index("---", 1):lines.index("---", 1)] = ["status: draft", "last_checked:"]
        return "\n".join(lines)

    def test_front_matter_can_be_switched_off_again(self):
        scaffold(self.docs, front_matter=True)
        write(self.docs, "_templates/explainer.md", self.old_template("explainer.md"))
        mine = (self.docs / "_templates/plan.md").read_text(encoding="utf-8") + "\n## Rollout\n"
        write(self.docs, "_templates/plan.md", mine)
        entries = dict(scaffold(self.docs, front_matter=False))
        for name in ("explainer.md", "status.md"):
            self.assertEqual(entries[self.docs / "_templates" / name], "updated")
            self.assertEqual((self.docs / "_templates" / name).read_text(encoding="utf-8"),
                             (TEMPLATES / name).read_text(encoding="utf-8"))
        self.assertEqual(entries[self.docs / "_templates/plan.md"], "kept")
        self.assertEqual((self.docs / "_templates/plan.md").read_text(encoding="utf-8"), mine)
        self.assertNotIn("updated", dict(scaffold(self.docs, front_matter=False)).values())

    def test_reordered_sections_count_as_an_edit(self):
        scaffold(self.docs)
        path = self.docs / "_templates/explainer.md"
        text = path.read_text(encoding="utf-8")
        mine = text.replace("## Gotchas", "## TMP").replace("## What it does", "## Gotchas").replace("## TMP", "## What it does")
        self.assertNotEqual(mine, text)
        path.write_text(mine, encoding="utf-8")
        self.assertEqual(dict(scaffold(self.docs, front_matter=True))[path], "kept")
        self.assertEqual(path.read_text(encoding="utf-8"), mine)

    def test_text_added_after_the_block_counts_as_an_edit(self):
        scaffold(self.docs)
        path = self.docs / "_templates/plan.md"
        mine = path.read_text(encoding="utf-8") + "\n## Team rollout checklist\n"
        path.write_text(mine, encoding="utf-8")
        self.assertEqual(dict(scaffold(self.docs, front_matter=True))[path], "kept")
        self.assertEqual(path.read_text(encoding="utf-8"), mine)

    def test_one_odd_template_does_not_change_the_form(self):
        scaffold(self.docs)
        write(self.docs, "_templates/README.md", "---\nabout: templates\n---\n")
        write(self.docs, "_templates/rfc.md", "---\ntitle:\n---\n")
        (self.docs / "_templates/plan.md").unlink()
        scaffold(self.docs)
        self.assertTrue((self.docs / "_templates/plan.md").read_text(encoding="utf-8").startswith("# Title"))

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
