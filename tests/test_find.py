import tempfile
import unittest
from pathlib import Path

from notestradamus.docs import Doc
from notestradamus.find import Term, describe, find, load_glossary, terms


def make(path, title, aliases=(), summary="", body="", status="current"):
    meta = {"title": title, "type": "explainer", "summary": summary, "aliases": list(aliases), "status": status}
    return Doc(Path(path), meta, body=body)


RETRY = make("explainers/retry.md", "Retry flow", ["retry job"], "How retry works.", "It keeps retrying twice.")
MEMBER = make("explainers/member.md", "Billing", ["membership"], "Charges.", "Nothing here.")


class TermTests(unittest.TestCase):
    def test_list_title_is_searched_as_text(self):
        listed = make("explainers/retry.md", ["Retry flow"])
        self.assertEqual(listed.title, "['Retry flow']")
        self.assertEqual({r.doc.path for r in find([listed, RETRY], "retry", [])}, {listed.path, RETRY.path})

    def test_drops_question_words(self):
        self.assertEqual(terms("How does the retry flow work?", []), [Term("retry"), Term("flow"), Term("work")])

    def test_only_question_words_finds_nothing(self):
        self.assertEqual(terms("how does it", []), [])
        self.assertEqual(find([RETRY], "how does it", []), [])
        self.assertEqual(terms("how do I archive this?", []), [Term("archive")])

    def test_glossary_expands_whole_word_entries(self):
        g = [["subscription", "plan", "membership"]]
        self.assertEqual(
            terms("subscription renewals", g),
            [Term("subscription"), Term("renewals"), Term("plan", "subscription"), Term("membership", "subscription")],
        )
        self.assertEqual(terms("subscriptions", g), [Term("subscriptions")])

    def test_glossary_phrases_match_as_phrases(self):
        g = [["stale", "outdated", "out of date"]]
        self.assertIn(Term("stale", "out of date"), terms("is it out of  date", g))
        self.assertEqual([t for t in terms("date of out", g) if t.via], [])

    def test_typed_term_is_not_repeated_from_glossary(self):
        self.assertEqual(terms("retry backoff", [["retry", "backoff"]]), [Term("retry"), Term("backoff")])

    def test_regex_characters_are_literal(self):
        g = [["c++", "cpp"]]
        self.assertEqual(terms("c++ build", g), [Term("c++"), Term("build"), Term("cpp", "c++")])
        caching = make("explainers/cache.md", "Caching", body="The cache layer.")
        cpp = make("explainers/cpp.md", "Build", body="Uses c++ templates.")
        self.assertEqual([r.doc.path.name for r in find([caching, cpp], "c++", [])], ["cpp.md"])
        dotted = make("explainers/ab.md", "A b config", body="axb")
        self.assertEqual(terms("a.b", []), [Term("a.b")])
        self.assertEqual(find([dotted], "a.b", []), [])

    def test_short_terms_match_whole_words(self):
        dbx = make("explainers/dbx.md", "Tools", body="The dbx tool.")
        db = make("explainers/db.md", "Storage", body="The db layer.")
        self.assertEqual([r.doc.path.name for r in find([dbx, db], "db", [])], ["db.md"])

    def test_strips_surrounding_punctuation_and_splits_hyphens(self):
        self.assertEqual(terms('"retry-flow" (work).', []), [Term("retry"), Term("flow"), Term("work")])


class FindTests(unittest.TestCase):
    def test_scores_each_field_once(self):
        [r] = find([RETRY], "retry", [])
        self.assertEqual(r.score, 7)
        self.assertEqual([h.field for h in r.hits], ["title", "summary", "body"])

    def test_matches_at_word_start_only(self):
        self.assertEqual(find([RETRY], "try", []), [])

    def test_glossary_terms_score_half_and_explain_themselves(self):
        [r] = find([MEMBER], "subscription", [["subscription", "membership"]])
        self.assertEqual(r.score, 2)
        self.assertEqual(describe(r.hits[0]), 'alias "membership", via glossary from "subscription"')
        self.assertEqual(describe(find([RETRY], "retry", [])[0].hits[0]), 'title "retry"')

    def test_sorts_by_score_then_path_and_drops_zero(self):
        b = make("explainers/b.md", "Retry b")
        a = make("explainers/a.md", "Retry a")
        results = find([RETRY, b, a, MEMBER], "retry", [])
        self.assertEqual([r.doc.path.as_posix() for r in results],
                         ["explainers/retry.md", "explainers/a.md", "explainers/b.md"])

    def test_archived_only_with_include_archived(self):
        archived = make("plans/old.md", "Retry old", status="archived")
        filed = make("archive/older.md", "Retry older", status="current")
        self.assertEqual(find([archived, filed], "retry", []), [])
        self.assertEqual(len(find([archived, filed], "retry", [], include_archived=True)), 2)

    def test_searches_docs_without_details_but_not_unreadable_ones(self):
        self.assertEqual(len(find([Doc(Path("x.md"), {}, "no details", body="retry")], "retry", [])), 1)
        self.assertEqual(find([Doc(Path("retry.md"), {}, "not UTF-8; save it as UTF-8", readable=False)], "retry", []), [])


class GlossaryTests(unittest.TestCase):
    def test_load_glossary(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "GLOSSARY.md"
            path.write_text("# Glossary\n\nShared terms.\n\n- Stale = outdated = Out of date\n\n", encoding="utf-8")
            self.assertEqual(load_glossary(path), [["stale", "outdated", "out of date"]])
            self.assertEqual(load_glossary(Path(tmp) / "missing.md"), [])


if __name__ == "__main__":
    unittest.main()
