"""Docs that other plugins write into the docs folder: found, and otherwise left alone."""

import io
import json
import os
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from notestradamus.check import check
from notestradamus.cli import main
from notestradamus.docs import IGNORE_FILE, ignored, in_other_folder, load, read_ignore
from notestradamus.find import find
from notestradamus.hooks import index_context, post_write
from notestradamus.index import is_current, is_generated, render
from notestradamus.scaffold import scaffold

from .helpers import doc, make_repo, write

PLAN = "# Billing Retry Implementation Plan\n\n**Goal:** retry failed invoices.\n"
ADR = "---\nstatus: accepted\n---\n# Use Postgres\n\nWe chose it for the ledger.\n"


class Case(unittest.TestCase):
    def setUp(self):
        self.tmp, repo = make_repo()
        self.repo = repo.resolve()
        self.docs = self.repo / "docs"
        write(self.repo, "docs/explainers/retry-flow.md", doc())
        scaffold(self.docs)

    def tearDown(self):
        self.tmp.cleanup()

    def paths(self, query):
        return [r.doc.path.as_posix() for r in find(load(self.docs), query, [])]

    def run_cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(["--repo", str(self.repo), *args])
        return code, out.getvalue() + err.getvalue()

    def wrote(self, path):
        return {"cwd": str(self.repo), "tool_input": {"file_path": str(path)}}


class FindTests(Case):
    def test_finds_a_doc_with_no_details_by_heading_and_body(self):
        write(self.repo, "docs/superpowers/plans/2026-12-22-x.md", PLAN)
        self.assertEqual(self.paths("billing"), ["superpowers/plans/2026-12-22-x.md"])
        self.assertEqual(self.paths("invoices"), ["superpowers/plans/2026-12-22-x.md"])
        result = find(load(self.docs), "billing", [])[0]
        self.assertEqual(result.doc.title, "Billing Retry Implementation Plan")
        self.assertEqual([h.field for h in result.hits], ["title", "body"])  # the heading is part of the text too

    def test_file_name_words_count_as_title_when_details_have_none(self):
        write(self.repo, "docs/superpowers/plans/ledger_export-plan.md", "No heading here.\n")
        result = find(load(self.docs), "ledger export", [])[0]
        self.assertEqual(result.doc.title, "ledger export plan")
        self.assertEqual([h.field for h in result.hits], ["title", "title"])

    def test_file_name_is_not_searched_when_details_give_a_title(self):
        self.assertEqual(self.paths("retry-flow.md"), ["explainers/retry-flow.md"])  # the title says "Retry flow"
        write(self.repo, "docs/explainers/zebra.md", doc("Stripes"))
        self.assertEqual(self.paths("zebra"), [])

    def test_heading_inside_a_code_fence_is_not_the_title(self):
        write(self.repo, "docs/notes/x.md", "```sh\n# install\n```\n\n# Real heading\n")
        self.assertEqual(load(self.docs)[-1].title, "Real heading")

    def test_heading_may_be_indented_up_to_three_spaces_or_use_a_tab(self):
        for text, title in (("   # Use Postgres\n", "Use Postgres"), ("#\tUse Postgres\n", "Use Postgres"),
                            ("    # not a heading\n", "x")):  # four spaces make it a code block
            write(self.repo, "docs/notes/x.md", text)
            self.assertEqual(load(self.docs)[-1].title, title, repr(text))

    @unittest.skipIf(not hasattr(os, "geteuid") or os.geteuid() == 0, "needs a file the user can't read")
    def test_a_file_that_cannot_be_read_does_not_stop_the_others(self):
        write(self.repo, "docs/adr/locked.md", ADR)
        write(self.repo, "docs/adr/0001-use-postgres.md", ADR)
        locked = self.docs / "adr" / "locked.md"
        locked.chmod(0)
        self.assertEqual(self.paths("postgres"), ["adr/0001-use-postgres.md"])
        code, out = self.run_cli("check")
        self.assertEqual(code, 1)
        self.assertIn("adr/locked.md: can't be read", out)
        write(self.repo, f"docs/{IGNORE_FILE}", "adr/\n")
        self.assertEqual(self.run_cli("check")[0], 0)
        self.assertEqual(self.run_cli("index")[0], 0)

    def test_finds_a_doc_whose_details_are_broken(self):
        write(self.repo, "docs/explainers/ledger.md", "# Ledger export\n\n<!-- notestradamus\ntitle Ledger\n-->\n")
        self.assertEqual(self.paths("ledger"), ["explainers/ledger.md"])

    def test_uses_the_details_it_could_read(self):
        write(self.repo, "docs/adr/0001-use-postgres.md", ADR)
        result = find(load(self.docs), "postgres ledger", [])[0]
        self.assertEqual(result.doc.title, "Use Postgres")
        self.assertEqual([(h.term.text, h.field) for h in result.hits],
                         [("postgres", "title"), ("postgres", "body"), ("ledger", "body")])
        self.assertFalse(result.doc.valid)

    def test_file_name_words_count_beside_a_heading(self):
        write(self.repo, "docs/superpowers/plans/2026-ledger.md", PLAN)
        self.assertEqual([h.field for h in find(load(self.docs), "ledger", [])[0].hits], ["title"])

    def test_broken_details_leave_the_body_searchable(self):
        write(self.repo, "docs/explainers/x.md", "# Export\n\nMentions walrus.\n\n<!-- notestradamus\ntitle Export\n-->\n")
        self.assertEqual(self.paths("walrus"), ["explainers/x.md"])

    def test_title_never_comes_from_front_matter_or_the_details_block(self):
        write(self.repo, "docs/adr/a.md", "---\n# tool comment\ntitle: Foo: bar\n---\n# Real heading\n")
        write(self.repo, "docs/adr/b-name.md", "Text.\n\n<!-- notestradamus\n# a comment\ntitle Export\n-->\n")
        titles = {d.path.name: d.title for d in load(self.docs)}
        self.assertEqual((titles["a.md"], titles["b-name.md"]), ("Real heading", "b name"))

    def test_closing_hashes_are_not_part_of_the_title(self):
        write(self.repo, "docs/notes/x.md", "# Title ##\n")
        self.assertEqual(load(self.docs)[-1].title, "Title")

    def test_archived_doc_without_details_needs_all(self):
        write(self.repo, "docs/archive/old.md", PLAN)
        self.assertEqual(self.paths("billing"), [])
        self.assertEqual(self.run_cli("find", "billing", "--all")[1].count("(no valid details"), 1)

    def test_text_output_never_shows_an_unknown_status(self):
        write(self.repo, "docs/adr/0001-use-postgres.md", ADR)
        out = self.run_cli("find", "postgres")[1]
        self.assertIn("Use Postgres (no valid details, score", out)
        self.assertNotIn("accepted", out)

    def test_something_that_is_not_a_file_is_skipped(self):
        (self.docs / "explainers" / "folder.md").mkdir()
        (self.docs / "explainers" / "dangling.md").symlink_to(self.docs / "nowhere.md")
        self.assertEqual([d.path.name for d in load(self.docs)], ["retry-flow.md"])
        self.assertEqual(self.run_cli("check")[0], 0)

    def test_a_file_that_is_not_utf8_stays_out(self):
        (self.docs / "explainers" / "latin-billing.md").write_bytes("# Billing caf\xe9\n".encode("latin-1"))
        self.assertEqual(self.paths("billing"), [])

    def test_output_says_no_valid_details(self):
        write(self.repo, "docs/superpowers/plans/x.md", PLAN)
        code, out = self.run_cli("find", "billing")
        self.assertEqual(code, 0)
        self.assertIn("Billing Retry Implementation Plan (no valid details, score 5)", out)
        code, out = self.run_cli("find", "billing", "--json")
        self.assertEqual((json.loads(out)[0]["valid"], json.loads(out)[0]["status"]), (False, None))
        code, out = self.run_cli("find", "retry", "flow", "--json")
        self.assertEqual((json.loads(out)[0]["valid"], json.loads(out)[0]["status"]), (True, "current"))

    def test_an_unknown_status_is_not_shown_as_a_status(self):
        write(self.repo, "docs/adr/0001-use-postgres.md", ADR)
        code, out = self.run_cli("find", "postgres", "--json")
        self.assertEqual((json.loads(out)[0]["valid"], json.loads(out)[0]["status"]), (False, None))


class IndexTests(Case):
    def test_lists_only_docs_with_valid_details(self):
        write(self.repo, "docs/adr/0001-use-postgres.md", ADR)
        write(self.repo, "docs/explainers/typo.md", doc("Typo", status="curent"))
        out = render(load(self.docs))
        self.assertIn("retry-flow.md", out)
        for absent in ("Other", "postgres", "typo.md"):
            self.assertNotIn(absent, out)

    def test_header_points_to_find_and_never_depends_on_unlisted_files(self):
        before = render(load(self.docs))
        self.assertIn("`nd find` also searches markdown files that aren't listed here.", before.splitlines()[2])
        self.assertTrue(is_generated(before))
        write(self.repo, "docs/superpowers/plans/x.md", PLAN)
        self.assertEqual(render(load(self.docs)), before)

    def test_an_index_written_by_0_3_0_is_still_current(self):
        new = render(load(self.docs))
        old = new.replace(" `nd find` also searches markdown files that aren't listed here.", "")
        self.assertNotEqual(old, new)
        self.assertTrue(is_current(old, new))

    def test_index_counts_only_listed_docs(self):
        write(self.repo, "docs/superpowers/plans/x.md", PLAN)
        self.assertIn("with 1 docs", self.run_cli("index")[1])


class IgnoreTests(Case):
    def ignore(self, text):
        write(self.repo, f"docs/{IGNORE_FILE}", text)
        return read_ignore(self.docs)

    def test_reads_folders_and_files_and_skips_comments(self):
        self.assertEqual(self.ignore("# other tools\n\n  superpowers/  \r\n./adr/\nnotes/todo.md\n"),
                         ["superpowers/", "adr/", "notes/todo.md"])
        self.assertEqual(read_ignore(self.repo / "nowhere"), [])

    def test_forgives_the_ways_people_write_a_folder(self):
        (self.docs / "superpowers").mkdir()
        self.assertEqual(self.ignore("/adr/\nsuperpowers\nwin\\dir\\\nnotes/todo.md\n"),
                         ["adr/", "superpowers/", "win/dir/", "notes/todo.md"])

    def test_reads_a_file_with_a_byte_order_mark_or_stray_bytes(self):
        (self.docs / IGNORE_FILE).write_bytes(b"\xef\xbb\xbfsuperpowers/\n# caf\xe9\nadr/\n")
        self.assertEqual(read_ignore(self.docs), ["superpowers/", "adr/"])

    def test_matches_whole_parts_from_the_top_with_exact_case(self):
        lines = ["adr/", "notes/todo.md", "deep/er/"]
        for path, expected in [("adr/0001.md", True), ("adr/sub/x.md", True), ("notes/adr/x.md", False),
                               ("adrs/x.md", False), ("ADR/x.md", False), ("notes/todo.md", True),
                               ("notes/todo.md.md", False), ("notes/other.md", False), ("deep/er/x.md", True),
                               ("deep/x.md", False), ("adr", False)]:
            self.assertEqual(ignored(Path(path), lines), expected, path)

    def test_a_folder_line_without_a_slash_names_only_a_file(self):
        self.assertFalse(ignored(Path("adr/0001.md"), ["adr"]))

    def test_check_and_index_skip_ignored_files_but_find_searches_them(self):
        write(self.repo, "docs/superpowers/plans/x.md", PLAN)
        write(self.repo, "docs/superpowers/valid.md", doc("Listed nowhere"))
        self.assertEqual(self.run_cli("check")[0], 1)
        self.ignore("superpowers/\n")
        code, out = self.run_cli("check")
        self.assertEqual((code, out), (0, "all 1 docs are valid\n"))
        self.assertNotIn("Listed nowhere", render(load(self.docs)))
        self.assertEqual(self.paths("billing"), ["superpowers/plans/x.md"])

    def test_check_skips_every_check_on_an_ignored_doc(self):
        write(self.repo, "docs/superpowers/x.md", doc("Gone code", touches=["src/gone.py"]))
        self.assertEqual(self.run_cli("check")[0], 1)
        self.ignore("superpowers/\n")
        self.assertEqual(self.run_cli("check")[0], 0)

    def test_an_ignore_file_deeper_in_the_folder_is_not_one(self):
        path = write(self.repo, f"docs/superpowers/{IGNORE_FILE}", "x/\n")
        write(self.repo, "docs/explainers/new.md", doc("New"))  # the index is now out of date
        self.assertIsNone(post_write(self.wrote(path)))

    def test_a_line_that_matches_nothing_is_fine(self):
        self.ignore("gone/\n")
        self.assertEqual(self.run_cli("check")[0], 0)

    def test_hook_is_silent_for_an_ignored_file(self):
        path = write(self.repo, "docs/superpowers/plans/x.md", PLAN)
        self.assertIsNotNone(post_write(self.wrote(path)))
        self.ignore("superpowers/\n")
        self.assertIsNone(post_write(self.wrote(path)))

    def test_writing_the_ignore_file_rebuilds_the_index(self):
        write(self.repo, "docs/superpowers/valid.md", doc("Listed for now"))
        self.run_cli("index")
        self.assertIn("Listed for now", (self.docs / "INDEX.md").read_text(encoding="utf-8"))
        path = write(self.repo, f"docs/{IGNORE_FILE}", "superpowers/\n")
        self.assertEqual(post_write(self.wrote(path)), f"Notestradamus: rebuilt {self.docs}/INDEX.md to match the docs.")
        self.assertNotIn("Listed for now", (self.docs / "INDEX.md").read_text(encoding="utf-8"))
        self.assertIsNone(post_write(self.wrote(write(self.repo, IGNORE_FILE, "x/\n"))))  # not in the docs folder


class MessageTests(Case):
    def test_which_files_are_in_another_folder(self):
        for path, expected in [("superpowers/plans/x.md", True), ("adr/0001.md", True), ("plans/x.md", False),
                               ("archive/x.md", False), ("status/deep/x.md", False), ("notes.md", False)]:
            self.assertEqual(in_other_folder(Path(path)), expected, path)

    def test_hook_offers_the_ignore_file_first_in_another_folder(self):
        path = write(self.repo, "docs/superpowers/plans/x.md", PLAN)
        self.assertEqual(post_write(self.wrote(path)), (
            f"Notestradamus: {path} has no valid details: no details. "
            "If you wrote it there because another skill's instructions said to, leave the file as it is, "
            f"add the line superpowers/ to {self.docs}/{IGNORE_FILE} and say so in your reply. "
            "Never list a folder of this repo's own docs there. "
            f"Otherwise fix its details now, laid out as the templates in {self.docs}/_templates/ show."))

    def test_hook_offers_it_for_details_that_are_not_ours_too(self):
        message = post_write(self.wrote(write(self.repo, "docs/adr/0001-use-postgres.md", ADR)))
        self.assertIn("has no valid details: missing 'title'; missing 'type'; missing 'summary'; unknown status 'accepted'.", message)
        self.assertIn(f"add the line adr/ to {self.docs}/{IGNORE_FILE}", message)

    def test_hook_message_is_unchanged_in_our_folders_and_for_loose_files(self):
        for rel in ("docs/plans/x.md", "docs/notes.md"):
            message = post_write(self.wrote(write(self.repo, rel, PLAN)))
            self.assertIn("isn't a valid doc yet: no details. Fix its details now.", message)
            self.assertNotIn(IGNORE_FILE, message)

    def test_check_points_to_the_ignore_file_once_per_file_in_another_folder(self):
        write(self.repo, "docs/adr/0001-use-postgres.md", ADR)
        write(self.repo, "docs/plans/x.md", PLAN)
        reasons = [f.reason for f in check(self.repo, load(self.docs))]
        self.assertEqual(reasons, [
            f"missing 'title' (if another tool owns adr/, add the line adr/ to {IGNORE_FILE} in the docs folder)",
            "missing 'type'", "missing 'summary'", "unknown status 'accepted'", "no details"])


class SessionStartTests(Case):
    def session(self):
        return {"cwd": str(self.repo), "hook_event_name": "SessionStart", "source": "startup"}

    def test_names_find_when_the_index_lists_nothing_but_there_are_files(self):
        (self.docs / "explainers" / "retry-flow.md").unlink()
        self.run_cli("index")
        self.assertIsNone(index_context(self.session()))
        write(self.repo, "docs/superpowers/plans/x.md", PLAN)
        self.assertEqual(index_context(self.session()), (
            f"Notestradamus: {self.docs} has markdown docs that its index doesn't list. Before searching code to "
            "learn how something works, run `nd find <words>` from the Notestradamus skill and open the docs that match."))

    def test_names_find_when_the_only_files_are_ignored_ones(self):
        (self.docs / "explainers" / "retry-flow.md").unlink()
        write(self.repo, "docs/superpowers/plans/x.md", PLAN)
        write(self.repo, f"docs/{IGNORE_FILE}", "superpowers/\n")
        self.run_cli("index")
        self.assertIn("run `nd find <words>`", index_context(self.session()))

    def test_unreadable_files_alone_say_nothing(self):
        (self.docs / "explainers" / "retry-flow.md").write_bytes(b"\xff\xfe")
        self.run_cli("index")
        self.assertIsNone(index_context(self.session()))


if __name__ == "__main__":
    unittest.main()
