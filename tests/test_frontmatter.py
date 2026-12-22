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
            "ticket:\n"
            "---\n"
            "# Body\n"
        )
        self.assertEqual(meta["title"], "Checkout retry flow")
        self.assertEqual(meta["aliases"], ["payment retries", "charge # retry"])
        self.assertEqual(meta["related"], ["a.md", "b.md"])
        self.assertEqual(meta["touches"], [])
        self.assertIsNone(meta["ticket"])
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

    def test_inline_list_keeps_quoted_commas(self):
        meta, _ = split('---\naliases: ["a, b", c, \'d, e\']\n---\n')
        self.assertEqual(meta["aliases"], ["a, b", "c", "d, e"])

    def test_double_quoted_escapes(self):
        meta, _ = split('---\ntitle: "a \\" b" # note\npath: "c:\\\\x"\n---\n')
        self.assertEqual(meta["title"], 'a " b')
        self.assertEqual(meta["path"], "c:\\x")

    def test_multiline_values_raise_clear_error(self):
        for marker in (">", "|", ">-", "|+", "> # folded"):
            with self.subTest(marker=marker), self.assertRaisesRegex(
                FrontMatterError, "line 2: 'summary' uses a multi-line value; keep it on one line"
            ):
                split(f"---\nsummary: {marker}\n  text\n---\n")

    def test_colon_space_in_plain_value_raises_like_yaml(self):
        cases = {
            "summary: The money path (terms -> payment): retainer vs hourly": "line 2: 'summary'",
            "summary: ends with a colon:": "line 2: 'summary'",
            "aliases: [billing, a: b]": "line 2: 'aliases'",
            "aliases:\n  - a: b": "line 3: 'aliases'",
        }
        for front, where in cases.items():
            with self.subTest(front=front), self.assertRaisesRegex(
                FrontMatterError, where + r".*\": \".*double quotes"
            ):
                split(f"---\n{front}\n---\n")

    def test_quoted_value_may_hold_colon_space(self):
        meta, _ = split('---\nsummary: "The path (terms -> payment): retainer"\nurl: https://x.test/a\ntime: 12:30\n---\n')
        self.assertEqual(meta["summary"], "The path (terms -> payment): retainer")
        self.assertEqual(meta["url"], "https://x.test/a")
        self.assertEqual(meta["time"], "12:30")

    def test_unterminated_quote_raises(self):
        for line in ('aliases: ["retry, backoff, dunning]', 'title: "Fix the thing # wip', 'title: "C:\\temp\\" # note'):
            with self.subTest(line=line), self.assertRaisesRegex(FrontMatterError, "line 2: unterminated quote"):
                split(f"---\n{line}\n---\n")
        meta, _ = split("---\naliases:\n  - it's fine\n---\n")
        self.assertEqual(meta["aliases"], ["it's fine"])

    def test_multiline_marker_in_list_item_raises(self):
        for marker in (">", "|", ">-", "| # c"):
            with self.subTest(marker=marker), self.assertRaisesRegex(
                FrontMatterError, "line 3: 'aliases' uses a multi-line value; keep it on one line"
            ):
                split(f"---\naliases:\n  - {marker}\n    retry: backoff\n---\n")

    def test_apostrophe_after_comma_in_plain_value_is_literal(self):
        meta, _ = split("---\nsummary: Retry, 'til it succeeds # note\naliases: [a, 'b, c']\n---\n")
        self.assertEqual(meta["summary"], "Retry, 'til it succeeds")
        self.assertEqual(meta["aliases"], ["a", "b, c"])

    def test_doubled_apostrophe_inside_single_quotes(self):
        meta, _ = split("---\ntitle: 'it''s # not a comment' # note\naliases: ['it''s, fine', b, '']\n---\n")
        self.assertEqual(meta["title"], "it's # not a comment")
        self.assertEqual(meta["aliases"], ["it's, fine", "b", ""])


if __name__ == "__main__":
    unittest.main()


class DetailsBlockTests(unittest.TestCase):
    TOP = "---\ntitle: Retry flow\nstatus: current\n---\n"

    def test_block_fields_join_the_front_matter(self):
        meta, body = split(
            self.TOP + "# Body\n\ntext\n\n<!-- notestradamus\naliases: [dunning, \"retry, backoff\"]\ntouches:\n  - src/retry/\n-->\n"
        )
        self.assertEqual(meta["title"], "Retry flow")
        self.assertEqual(meta["aliases"], ["dunning", "retry, backoff"])
        self.assertEqual(meta["touches"], ["src/retry/"])
        self.assertEqual(body, "# Body\n\ntext")

    def test_field_in_both_places_is_an_error(self):
        with self.assertRaisesRegex(FrontMatterError, "'aliases' is in both the front matter and the details block"):
            split("---\ntitle: T\naliases: [a]\n---\n# Body\n\n<!-- notestradamus\naliases: [b]\n-->\n")

    def test_block_that_never_closes_is_an_error(self):
        with self.assertRaisesRegex(FrontMatterError, "line 7: the '<!-- notestradamus' details block never closes"):
            split(self.TOP + "# Body\n\n<!-- notestradamus\naliases: [b]\n")

    def test_block_error_names_its_line_in_the_file(self):
        with self.assertRaisesRegex(FrontMatterError, "line 8: 'aliases'"):
            split(self.TOP + "# Body\n\n<!-- notestradamus\naliases: [a: b]\n-->\n")

    def test_text_after_the_block_is_an_error(self):
        with self.assertRaisesRegex(FrontMatterError, "line 7: the '<!-- notestradamus' details block must end the file"):
            split(self.TOP + "# Body\n\n<!-- notestradamus\naliases: [a]\n-->\n\n## Added later\n")

    BLOCK = "\n<!-- notestradamus\ntitle: T\naliases: [a]\n-->\n"

    def test_code_fences_never_hide_the_block_that_ends_the_file(self):
        bodies = {
            "tildes in a backtick fence": "```sh\n~~~\n```\n",
            "backticks in a tilde fence": "~~~\n```\n~~~\n",
            "short fence in a longer one": "````md\n```py\n````\n",
            "fence that never closes": "```\ncode\n",
            "inline code at the start of a line": "```foo``` is inline code\n",
            "example block in a nested fence": "````md\n```\n" + self.BLOCK + "```\n````\n",
            "example block in a tilde fence": "~~~\n" + self.BLOCK + "~~~\n",
            "example block in indented code": "    <!-- notestradamus\n    title: X\n    -->\n",
        }
        for name, body in bodies.items():
            for newline in ("\n", "\r\n"):
                with self.subTest(name, newline=newline):
                    meta, rest = split(("# T\n\n" + body + self.BLOCK).replace("\n", newline))
                    self.assertEqual(meta, {"title": "T", "aliases": ["a"]})
                    self.assertEqual(rest, ("# T\n\n" + body).rstrip())

    def test_example_in_a_list_item_fence_is_body(self):
        example = "<!-- notestradamus\ntitle: X\n-->"
        for marker in ("- ", "1. ", "- - "):
            pad = " " * len(marker)
            fenced = "\n".join(pad + l for l in example.split("\n"))
            for after in (f"\n{pad}~~~\n", "\n\nThe list item ended, and its fence with it.\n"):
                with self.subTest(marker, after=after):
                    meta, _ = split(f"# T\n\n{marker}~~~md\n{fenced}{after}{self.BLOCK}")
                    self.assertEqual(meta["title"], "T")

    def test_block_after_a_list_item_whose_fence_never_closed_is_still_checked(self):
        with self.assertRaisesRegex(FrontMatterError, "must end the file"):
            split("# T\n\n- ~~~\n  code\n" + self.BLOCK + "\nmore\n")

    def test_second_block_outside_a_fence_is_an_error(self):
        with self.assertRaisesRegex(FrontMatterError, "line 3: .* must end the file"):
            split("# T\n" + self.BLOCK + self.BLOCK)

    def test_comment_end_inside_the_block_is_an_error(self):
        # A viewer ends the comment there and shows the rest of the block on the page.
        with self.assertRaisesRegex(FrontMatterError, "line 4: '-->' ends the comment early"):
            split('# T\n\n<!-- notestradamus\nsummary: "a --> b"\ntitle: T\n-->\n')

    def test_opener_that_is_nearly_right_is_named(self):
        for opener in ("<!--notestradamus", "<!-- Notestradamus", "<!-- notestradamus:", "<!-- notestradamus title: T -->"):
            with self.subTest(opener), self.assertRaisesRegex(FrontMatterError, "line 3: .*exactly '<!-- notestradamus'"):
                split(f"# T\n\n{opener}\ntitle: T\n-->\n")

    def test_block_inside_a_code_fence_is_body(self):
        text = self.TOP + "Example:\n\n```\n<!-- notestradamus\naliases: [a]\n-->\n```\n\nMore text.\n"
        meta, body = split(text)
        self.assertNotIn("aliases", meta)
        self.assertIn("<!-- notestradamus", body)
        self.assertTrue(body.endswith("More text."))

    def test_block_alone_holds_all_the_details(self):
        meta, body = split("# Body\n\ntext\n\n<!-- notestradamus\ntitle: Retry flow\naliases: [a]\n-->\n")
        self.assertEqual(meta, {"title": "Retry flow", "aliases": ["a"]})
        self.assertEqual(body, "# Body\n\ntext")

    def test_block_alone_reports_errors_by_file_line(self):
        with self.assertRaisesRegex(FrontMatterError, "line 4: 'summary'"):
            split("# Body\n\n<!-- notestradamus\nsummary: a: b\n-->\n")
        with self.assertRaisesRegex(FrontMatterError, "line 3: the '<!-- notestradamus' details block must end the file"):
            split("# Body\n\n<!-- notestradamus\ntitle: T\n-->\n\nmore\n")
