import re
import unittest
from pathlib import Path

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
        self.assertNotIn("checked_at_commit", body)

    def test_setup_section_covers_private_notes(self):
        body = skill("notestradamus")[1]
        section = body.split("## Setting up a repo", 1)[1].split("\n## ", 1)[0]
        for text in ("--private", "CLAUDE.local.md", ".git/info/exclude", "additionalDirectories"):
            self.assertIn(text, section)

    def test_pointer_files_have_reading_and_writing_lines(self):
        for name in ("CLAUDE.md", "AGENTS.md"):
            text = (ROOT / name).read_text(encoding="utf-8")
            self.assertIn("read docs/INDEX.md", text)
            self.assertIn("use the Notestradamus skill to write and file it.", text)


if __name__ == "__main__":
    unittest.main()
