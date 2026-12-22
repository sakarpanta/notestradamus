import unittest

from notestradamus.docs import load
from notestradamus.index import is_generated, render

from .helpers import doc, make_repo, write


class IndexTests(unittest.TestCase):
    def setUp(self):
        self.tmp, self.repo = make_repo()
        self.docs = self.repo / "docs"

    def tearDown(self):
        self.tmp.cleanup()

    def test_groups_by_type_and_lists_aliases(self):
        write(self.repo, "docs/explainers/retry-flow.md", doc())
        write(self.repo, "docs/decisions/0001-keys.md", doc("Use idempotency keys", "decision", aliases=("idem key",)))
        write(self.repo, "docs/archive/old-plan.md", doc("Old plan", "plan", status="archived"))
        write(self.repo, "docs/_templates/plan.md", doc("Template", "plan"))
        write(self.repo, "docs/INDEX.md", "stale")
        out = render(load(self.docs))
        self.assertIn("## Explainers", out)
        self.assertIn("[Retry flow](explainers/retry-flow.md): How retry flow works. Aliases: payment retries, dunning. `current`", out)
        self.assertIn("## Decisions", out)
        self.assertLess(out.index("## Decisions"), out.index("## Archived"))
        self.assertIn("[Old plan](archive/old-plan.md)", out.split("## Archived")[1])
        self.assertNotIn("Template", out)
        self.assertNotIn("stale", out)

    def test_aliases_in_the_footer_are_listed(self):
        text = doc(aliases=()).replace("aliases:\n", "") + "\n<!-- notestradamus\naliases: [dunning, charge retry]\n-->\n"
        write(self.repo, "docs/explainers/retry-flow.md", text)
        self.assertIn("Aliases: dunning, charge retry.", render(load(self.docs)))

    def test_docs_without_front_matter_are_left_out(self):
        write(self.repo, "docs/plans/loose-notes.md", "# Some notes\n")
        self.assertNotIn("loose-notes", render(load(self.docs)))

    def test_is_generated_knows_its_own_header(self):
        self.assertTrue(is_generated(render([])))
        self.assertFalse(is_generated("# Welcome\n\nOur docs site.\n"))
        self.assertFalse(is_generated("# Docs index\n\nWritten by hand.\n"))
        self.assertFalse(is_generated(""))

if __name__ == "__main__":
    unittest.main()
