import io
import subprocess
import tempfile
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from notestradamus.cli import main

from .helpers import commit, doc, git, make_repo, write


class CliTests(unittest.TestCase):
    def setUp(self):
        self.tmp, self.repo = make_repo()
        write(self.repo, "src/retry.py", "x = 1\n")
        commit(self.repo)
        write(self.repo, "docs/explainers/retry.md", doc(touches=["src/retry.py"]))
        commit(self.repo)

    def tearDown(self):
        self.tmp.cleanup()

    def run_cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(["--repo", str(self.repo), *args])
        return code, out.getvalue() + err.getvalue()

    def test_index_then_index_check(self):
        self.assertEqual(self.run_cli("index", "--check")[0], 1)
        code, out = self.run_cli("index")
        self.assertEqual(code, 0)
        self.assertIn("1 docs", out)
        self.assertEqual(self.run_cli("index", "--check")[0], 0)

    def test_check_exit_codes(self):
        self.assertEqual(self.run_cli("check")[0], 0)
        write(self.repo, "src/retry.py", "x = 2\n")
        commit(self.repo)
        self.assertEqual(self.run_cli("check")[0], 0)  # changed code is no longer a finding
        (self.repo / "src" / "retry.py").unlink()
        code, out = self.run_cli("check")
        self.assertEqual(code, 1)
        self.assertIn("docs/explainers/retry.md: touched path no longer exists: src/retry.py", out)

    def test_check_has_no_max_age_option(self):
        with self.assertRaises(SystemExit), redirect_stderr(io.StringIO()):
            main(["--repo", str(self.repo), "check", "--max-age", "30"])

    def test_find_prints_matches_and_reasons(self):
        code, out = self.run_cli("find", "how", "does", "retry", "work")
        self.assertEqual(code, 0)
        self.assertIn("docs/explainers/retry.md: Retry flow (current, score", out)
        self.assertIn('title "retry"', out)

    def test_find_json_and_limit(self):
        write(self.repo, "docs/explainers/retry-two.md", doc("Retry two"))
        code, out = self.run_cli("find", "retry", "--json", "--limit", "1")
        self.assertEqual(code, 0)
        data = json.loads(out)
        self.assertEqual(len(data), 1)
        self.assertEqual(data[0]["matches"][0], {"term": "retry", "field": "title", "via": None})

    def test_find_rejects_a_limit_below_one(self):
        for limit in ("0", "-1"):
            with self.assertRaises(SystemExit) as raised, redirect_stderr(io.StringIO()) as err:
                main(["--repo", str(self.repo), "find", "retry", "--limit", limit])
            self.assertEqual(raised.exception.code, 2)
            self.assertIn("at least 1", err.getvalue())

    def test_find_uses_the_glossary(self):
        write(self.repo, "docs/GLOSSARY.md", "# Glossary\n\n- dunning = collections\n")
        code, out = self.run_cli("find", "collections")
        self.assertEqual(code, 0)
        self.assertIn('alias "dunning", via glossary from "collections"', out)

    def test_find_marks_outdated_and_hides_archived(self):
        write(self.repo, "docs/explainers/old.md", doc("Old retry", status="outdated"))
        write(self.repo, "docs/archive/older.md", doc("Older retry", "plan", status="archived"))
        out = self.run_cli("find", "retry")[1]
        self.assertIn("outdated, don't rely on it", out)
        self.assertNotIn("older.md", out)
        self.assertIn("older.md", self.run_cli("find", "retry", "--all")[1])

    def test_find_no_match_exits_1(self):
        code, out = self.run_cli("find", "zebra")
        self.assertEqual(code, 1)
        self.assertIn("no docs match 'zebra'", out)
        code, out = self.run_cli("find", "zebra", "--json")
        self.assertEqual((code, json.loads(out)), (1, []))


    def test_where_prints_folder_and_source(self):
        self.assertEqual(self.run_cli("where"), (0, "docs (default)\n"))
        outside = tempfile.TemporaryDirectory()
        self.addCleanup(outside.cleanup)
        folder = Path(outside.name).resolve()
        git(self.repo, "config", "notestradamus.docs", str(folder))
        self.assertEqual(self.run_cli("where"), (0, f"{folder} (from git config notestradamus.docs)\n"))

    def test_find_shows_commits_to_the_touched_files_since_the_doc_changed(self):
        self.assertNotIn("since this doc last changed", self.run_cli("find", "retry")[1])
        self.assertEqual(json.loads(self.run_cli("find", "retry", "--json")[1])[0]["changed_since"], 0)
        write(self.repo, "src/retry.py", "x = 2\n")
        commit(self.repo)
        code, out = self.run_cli("find", "retry")
        self.assertEqual(code, 0)
        self.assertIn("\n  1 commit to the touched files since this doc last changed; confirm against the code\n", out)
        self.assertEqual(json.loads(self.run_cli("find", "retry", "--json")[1])[0]["changed_since"], 1)

    def test_find_leaves_the_count_out_for_a_plan(self):
        write(self.repo, "docs/plans/retry-plan.md", doc("Retry plan", "plan", touches=["src/retry.py"]))
        commit(self.repo)
        write(self.repo, "src/retry.py", "x = 2\n")
        commit(self.repo)
        data = json.loads(self.run_cli("find", "plan", "--json")[1])
        self.assertEqual([r["doc"] for r in data], ["docs/plans/retry-plan.md"])
        self.assertNotIn("changed_since", data[0])
        self.assertNotIn("since this doc last changed", self.run_cli("find", "plan")[1])

    def test_find_works_without_git_history(self):
        with tempfile.TemporaryDirectory() as tmp:
            plain = Path(tmp)
            write(plain, "src/retry.py", "x = 1\n")
            write(plain, "docs/explainers/retry.md", doc(touches=["src/retry.py"]))
            out, err = io.StringIO(), io.StringIO()
            with redirect_stdout(out), redirect_stderr(err):
                code = main(["--repo", str(plain), "find", "retry"])
            self.assertEqual((code, err.getvalue()), (0, ""))
            self.assertIn("docs/explainers/retry.md", out.getvalue())
            self.assertNotIn("since this doc last changed", out.getvalue())

    def test_where_reports_a_missing_folder(self):
        git(self.repo, "config", "notestradamus.docs", "/no/such/notes")
        code, out = self.run_cli("where")
        self.assertEqual(code, 1)
        self.assertIn("/no/such/notes", out)
        self.assertIn("missing: run nd init", out)

    def test_missing_folder_names_its_source(self):
        git(self.repo, "config", "notestradamus.docs", "/no/such/notes")
        code, out = self.run_cli("check")
        self.assertEqual(code, 2)
        for part in ("/no/such/notes", "git config notestradamus.docs", "nd init"):
            self.assertIn(part, out)

    def test_outside_folder_prints_absolute_paths(self):
        outside = tempfile.TemporaryDirectory()
        self.addCleanup(outside.cleanup)
        folder = Path(outside.name).resolve()
        write(folder, "explainers/retry.md", doc())
        git(self.repo, "config", "notestradamus.docs", str(folder))
        code, out = self.run_cli("index")
        self.assertEqual(code, 0, out)
        self.assertIn(str(folder / "INDEX.md"), out)
        code, out = self.run_cli("find", "retry")
        self.assertEqual(code, 0, out)
        self.assertIn(f"{folder}/explainers/retry.md: Retry flow", out)

    def test_init_sets_up_default_folder_and_reports(self):
        code, out = self.run_cli("init")
        self.assertEqual(code, 0, out)
        self.assertIn("created docs/INDEX.md", out)
        self.assertIn("created docs/_templates/plan.md", out)
        code, out = self.run_cli("init")
        self.assertEqual(code, 0, out)
        self.assertIn("kept docs/INDEX.md", out)
        self.assertNotIn("created", out)

    def test_init_front_matter_writes_templates_with_front_matter(self):
        code, out = self.run_cli("init", "--front-matter")
        self.assertEqual(code, 0, out)
        self.assertIn("created docs/_templates/plan.md", out)
        self.assertTrue((self.repo / "docs/_templates/plan.md").read_text(encoding="utf-8").startswith("---\n"))
        (self.repo / "docs/_templates/plan.md").unlink()
        self.run_cli("init")
        self.assertTrue((self.repo / "docs/_templates/plan.md").read_text(encoding="utf-8").startswith("---\n"))

    def test_init_front_matter_works_with_private_and_can_be_undone(self):
        outside = tempfile.TemporaryDirectory()
        self.addCleanup(outside.cleanup)
        plan = Path(outside.name).resolve() / "notes" / "_templates" / "plan.md"
        code, out = self.run_cli("init", "--private", str(plan.parent.parent), "--front-matter")
        self.assertEqual(code, 0, out)
        self.assertTrue(plan.read_text(encoding="utf-8").startswith("---\n"))
        code, out = self.run_cli("init", "--no-front-matter")
        self.assertEqual(code, 0, out)
        self.assertIn(f"updated {plan}", out)
        self.assertTrue(plan.read_text(encoding="utf-8").startswith("# Title"))

    def test_index_check_accepts_the_header_of_an_earlier_version(self):
        self.run_cli("index")
        index = self.repo / "docs" / "INDEX.md"
        index.write_text(index.read_text(encoding="utf-8").replace("doc's details;", "doc's front matter;"), encoding="utf-8")
        self.assertIn("front matter", index.read_text(encoding="utf-8"))
        self.assertEqual(self.run_cli("index", "--check")[0], 0)

    def test_init_front_matter_reports_switched_templates(self):
        self.run_cli("init")
        code, out = self.run_cli("init", "--front-matter")
        self.assertEqual(code, 0, out)
        self.assertIn("updated docs/_templates/plan.md", out)
        self.assertIn("kept docs/INDEX.md", out)

    def test_init_private_then_where(self):
        outside = tempfile.TemporaryDirectory()
        self.addCleanup(outside.cleanup)
        folder = Path(outside.name).resolve() / "notes"
        before = git(self.repo, "status", "--porcelain")
        code, out = self.run_cli("init", "--private", str(folder))
        self.assertEqual(code, 0, out)
        self.assertTrue((folder / "_templates" / "explainer.md").is_file())
        self.assertEqual(self.run_cli("where"), (0, f"{folder} (from git config notestradamus.docs)\n"))
        self.assertEqual(git(self.repo, "status", "--porcelain"), before)

    def test_init_private_outside_git_exits_2(self):
        plain = tempfile.TemporaryDirectory()
        self.addCleanup(plain.cleanup)
        target = Path(plain.name) / "notes"
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(["--repo", plain.name, "init", "--private", str(target)])
        self.assertEqual(code, 2)
        self.assertIn("not a git repo", err.getvalue())
        self.assertFalse(target.exists())

    def test_private_notes_checked_from_a_subfolder_use_the_repo_root(self):
        outside = tempfile.TemporaryDirectory()
        self.addCleanup(outside.cleanup)
        folder = Path(outside.name).resolve()
        write(folder, "explainers/retry.md", doc(touches=["src/retry.py"]))
        git(self.repo, "config", "notestradamus.docs", str(folder))
        (self.repo / "src" / "sub").mkdir()
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(["--repo", str(self.repo / "src" / "sub"), "check"])
        self.assertEqual(code, 0, out.getvalue() + err.getvalue())

    def test_init_from_a_subfolder_sets_up_the_root_docs(self):
        (self.repo / "src" / "sub").mkdir()
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(main(["--repo", str(self.repo / "src" / "sub"), "init"]), 0)
        self.assertTrue((self.repo / "docs" / "_templates").is_dir())
        self.assertFalse((self.repo / "src" / "sub" / "docs").exists())

    def test_init_private_with_docs_flag_is_refused(self):
        outside = tempfile.TemporaryDirectory()
        self.addCleanup(outside.cleanup)
        code, out = self.run_cli("--docs", "other", "init", "--private", str(Path(outside.name) / "notes"))
        self.assertEqual(code, 2)
        self.assertIn("not both", out)
        self.assertFalse((self.repo / "other").exists())
        self.assertEqual(subprocess.run(["git", "-C", str(self.repo), "config", "--get", "notestradamus.docs"],
                                        capture_output=True).returncode, 1)

    def test_init_private_at_a_file_exits_2_and_saves_nothing(self):
        outside = tempfile.TemporaryDirectory()
        self.addCleanup(outside.cleanup)
        target = Path(outside.name) / "a-file"
        target.write_text("x", encoding="utf-8")
        code, out = self.run_cli("init", "--private", str(target))
        self.assertEqual(code, 2, out)
        self.assertNotIn("Traceback", out)
        self.assertEqual(subprocess.run(["git", "-C", str(self.repo), "config", "--get", "notestradamus.docs"],
                                        capture_output=True).returncode, 1)

    def test_init_private_inside_the_repo_is_refused(self):
        code, out = self.run_cli("init", "--private", str(self.repo / "notes"))
        self.assertEqual(code, 2)
        self.assertIn("inside the repo", out)
        self.assertFalse((self.repo / "notes").exists())

if __name__ == "__main__":
    unittest.main()
