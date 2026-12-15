import unittest

from notestradamus.frontmatter import FrontMatterError, split


class SplitTests(unittest.TestCase):
    def test_parses_scalars_lists_and_comments(self):
        meta, body = split(
            "---\n"
            "title: Checkout retry flow   # the name\n"
            "type: explainer\n"
            "aliases:\n"
            "  - payment retries\n"
            "  - 'charge # retry'\n"
            "related: [a.md, b.md]\n"
            "touches: []\n"
            "checked_at_commit:\n"
            "---\n"
            "# Body\n"
        )
        self.assertEqual(meta["title"], "Checkout retry flow")
        self.assertEqual(meta["aliases"], ["payment retries", "charge # retry"])
        self.assertEqual(meta["related"], ["a.md", "b.md"])
        self.assertEqual(meta["touches"], [])
        self.assertIsNone(meta["checked_at_commit"])
        self.assertEqual(body, "# Body")

    def test_no_front_matter(self):
        meta, body = split("# Just a heading\n")
        self.assertIsNone(meta)
        self.assertEqual(body, "# Just a heading\n")

    def test_unclosed_front_matter_raises(self):
        with self.assertRaises(FrontMatterError):
            split("---\ntitle: x\n")

    def test_list_item_without_key_raises(self):
        with self.assertRaises(FrontMatterError):
            split("---\n- orphan\n---\n")


if __name__ == "__main__":
    unittest.main()
