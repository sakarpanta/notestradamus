import json
import re
import unittest
from pathlib import Path

import notestradamus
from notestradamus.frontmatter import split

ROOT = Path(__file__).resolve().parents[1]
TYPED = {"find": "Finding docs", "new": "Writing a doc", "update": "Updating a doc", "archive": "Archiving a doc",
         "init": "Setting up a repo"}


def skill(name):
    return split((ROOT / "skills" / name / "SKILL.md").read_text(encoding="utf-8"))


class SkillTests(unittest.TestCase):
    def test_main_description_has_trigger_words_and_fits(self):
        description = skill("notestradamus")[0]["description"]
        self.assertLess(len(description), 1536)
        for word in ("write up", "document how", "postmortem", "RFC", "ADR"):
            self.assertIn(word, description)

    def test_typed_skills_are_typed_only_and_name_a_real_section(self):
        headings = re.findall(r"^## (.+)$", skill("notestradamus")[1], re.M)
        for name, section in TYPED.items():
            meta, body = skill(name)
            self.assertEqual(meta["name"], name)
            self.assertEqual(meta["disable-model-invocation"], "true")
            self.assertIn(f'"{section}"', body)
            self.assertIn(section, headings)
            self.assertIn("$ARGUMENTS", body)

    def test_descriptions_are_valid_yaml_scalars(self):
        # An unquoted value containing ": " is a YAML error that Claude Code's parser rejects.
        for path in (ROOT / "skills").glob("*/SKILL.md"):
            line = next(l for l in path.read_text(encoding="utf-8").splitlines() if l.startswith("description:"))
            value = line[len("description:"):].strip()
            if not value.startswith('"'):
                self.assertNotIn(": ", value, path)

    def test_main_skill_uses_launcher_and_no_stamp(self):
        body = skill("notestradamus")[1]
        self.assertIn("scripts/nd", body)
        for text in ("_templates/", "nd where", "nd init"):
            self.assertIn(text, body)
        self.assertNotIn("base folder>/templates/", body)
        self.assertIn("When only the template is missing, run `nd init`", body)
        fill = next(l for l in body.splitlines() if l.startswith("4. Fill the details block"))
        self.assertIn("double quotes", fill)
        for text in ("`<!-- notestradamus` comment", "last thing in the file", "`title`", "`summary`", "`status`",
                     "`aliases`", "`touches`", "`related`"):
            self.assertIn(text, fill)
        setup = body.split("## Setting up a repo", 1)[1].split("\n## ", 1)[0]
        self.assertIn("--front-matter", setup)
        option = next(l for l in body.splitlines() if "--front-matter" in l)
        self.assertIn("Obsidian", option)

    def test_outdated_and_archived_docs_say_so_where_readers_see_it(self):
        body = skill("notestradamus")[1]
        for heading in ("## Updating a doc", "## Archiving a doc"):
            section = body.split(heading, 1)[1].split("\n## ", 1)[0]
            self.assertIn("under the heading", section, heading)
        self.assertNotIn("checked_at_commit", body)

    def test_setup_section_covers_private_notes(self):
        body = skill("notestradamus")[1]
        section = body.split("## Setting up a repo", 1)[1].split("\n## ", 1)[0]
        for text in ("--private", "CLAUDE.local.md", "git rev-parse --git-path info/exclude", "additionalDirectories",
                     "git ls-files --others --exclude-standard", "git config --unset notestradamus.docs"):
            self.assertIn(text, section)
        self.assertNotIn("`.git/info/exclude`", section)
        self.assertIn("git ls-files --error-unmatch", section)

    def test_setup_asks_where_private_notes_go(self):
        section = skill("notestradamus")[1].split("## Setting up a repo", 1)[1]
        step = next(l for l in section.splitlines() if l.startswith("1. "))
        for text in ("ask where", "`~/notes/<repo-name>/`", "wait for the answer"):
            self.assertIn(text, step)
        init = skill("init")[1]
        self.assertIn("step 1", init)

    def test_templates_keep_every_detail_in_the_block_at_the_end(self):
        from notestradamus.frontmatter import split
        templates = sorted((ROOT / "src" / "notestradamus" / "templates").glob("*.md"))
        self.assertEqual(len(templates), 5)
        for path in templates:
            text = path.read_text(encoding="utf-8")
            self.assertTrue(text.startswith("# Title\n"), path)
            self.assertTrue(text.endswith("-->\n"), path)
            meta, body = split(text)
            self.assertEqual(list(meta)[:4], ["title", "type", "summary", "status"], path)
            self.assertEqual(meta["type"], path.stem, path)
            self.assertEqual(meta["status"], "draft", path)
            for key in ("aliases", "touches", "related"):
                self.assertEqual(meta[key], [], path)
            self.assertNotIn("notestradamus", body, path)
            self.assertEqual(text, (ROOT / "docs" / "_templates" / path.name).read_text(encoding="utf-8"), path)

    def test_no_template_or_doc_carries_last_checked(self):
        files = [*(ROOT / "src" / "notestradamus" / "templates").glob("*.md"), *(ROOT / "docs").rglob("*.md")]
        self.assertGreater(len(files), 10)
        for path in files:
            meta, _ = split(path.read_text(encoding="utf-8"))
            self.assertNotIn("last_checked", meta or {}, path)

    def test_skill_has_no_staleness_workflow(self):
        meta, body = skill("notestradamus")
        for text in (meta["description"], body):
            self.assertNotIn("stale", text.lower())
            self.assertNotIn("last_checked", text)
        self.assertLess(len(meta["description"]), 1536)
        self.assertIn("\n## Checking docs\n", body)
        self.assertNotIn("## Checking for stale docs", body)

    def test_skill_says_what_to_do_with_the_changed_code_line(self):
        body = skill("notestradamus")[1]
        section = body.split("## Before searching code", 1)[1].split("\n## ", 1)[0]
        for text in ("touched files", "read that code before relying on the doc", '"Updating a doc"'):
            self.assertIn(text, section)

    def test_added_aliases_are_indexed(self):
        body = skill("notestradamus")[1]
        line = next(l for l in body.splitlines() if l.startswith("When a search missed"))
        self.assertIn("run `nd index`", line)
        self.assertIn("When `nd find` showed commits to that doc's touched files", line)
        self.assertIn('"Updating a doc"', line)

    def test_version_is_the_same_everywhere(self):
        plugin = json.loads((ROOT / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
        pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
        self.assertEqual(notestradamus.__version__, "0.4.0")
        self.assertEqual(plugin["version"], "0.4.0")
        self.assertIn('version = "0.4.0"', pyproject)

    def test_readme_makes_no_staleness_claims(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        for text in ("stale", "last_checked", "--max-age", "fetch-depth"):
            self.assertNotIn(text, readme)
        self.assertIn("since this doc last changed", readme)

    def test_update_without_a_doc_offers_docs_whose_code_changed(self):
        body = skill("update")[1]
        self.assertNotIn("nd check", body)
        self.assertIn("nd find", body)
        self.assertIn("commits", body)

    def test_readme_describes_the_hooks(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        section = readme.split("\n## Hooks\n", 1)[1].split("\n## ", 1)[0]
        for text in ("python3", "session", "details", "INDEX.md"):
            self.assertIn(text, section)
        self.assertIn("Windows is untested", section)

    def test_pointer_files_have_reading_and_writing_lines(self):
        for name in ("CLAUDE.md", "AGENTS.md"):
            text = (ROOT / name).read_text(encoding="utf-8")
            self.assertIn("read docs/INDEX.md", text)
            self.assertIn("and no other skill says where to save it, use the Notestradamus skill to write and file it.", text)

    def test_skill_and_readme_cover_other_plugins(self):
        skill = (ROOT / "skills/notestradamus/SKILL.md").read_text(encoding="utf-8")
        self.assertEqual(skill.count("and no other skill says where to save it, use the Notestradamus skill"), 2)
        for text in (".notestradamus-ignore", "no valid details"):
            self.assertIn(text, skill)
        section = skill.split("\n## Other skills' docs\n", 1)[1].split("\n## ", 1)[0]
        self.assertIn("list only that file", section)  # never a folder that holds this repo's own docs
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        section = readme.split("\n## Using it with other plugins\n", 1)[1].split("\n## ", 1)[0]
        for text in (".notestradamus-ignore", "nd find", "no other skill says where to save it"):
            self.assertIn(text, section)


    def test_marketplace_lists_the_plugin_from_the_repo_root(self):
        market = json.loads((ROOT / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))
        plugin = json.loads((ROOT / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
        self.assertEqual(market["name"], "notestradamus")
        self.assertTrue(market["owner"]["name"])
        self.assertEqual(len(market["plugins"]), 1)
        entry = market["plugins"][0]
        self.assertEqual(entry["name"], plugin["name"])
        self.assertEqual(entry["source"], "./")
        self.assertNotIn("version", entry)

if __name__ == "__main__":
    unittest.main()
