import io
import json
import os
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from notestradamus import hooks
from notestradamus.cli import main
from notestradamus.docs import load
from notestradamus.hooks import CAP, EVENTS, docs_folder, index_context, post_write, run
from notestradamus.scaffold import scaffold

from .helpers import doc, git, make_repo, write


class HookCase(unittest.TestCase):
    def setUp(self):
        self.tmp, repo = make_repo()
        self.repo = repo.resolve()
        self.folder = self.repo / "docs"

    def tearDown(self):
        self.tmp.cleanup()

    def set_up_docs(self, *names):
        """A set-up docs folder holding one valid doc per name."""
        for name in names:
            write(self.repo, f"docs/explainers/{name}.md", doc(name.replace("-", " ").capitalize()))
        scaffold(self.folder)

    def session(self, cwd=None):
        return {"cwd": str(cwd or self.repo), "hook_event_name": "SessionStart", "source": "startup"}


class IndexContextTests(HookCase):
    def test_small_index_is_loaded_whole_and_names_the_folder(self):
        self.set_up_docs("retry-flow")
        text = index_context(self.session())
        index = (self.folder / "INDEX.md").read_text(encoding="utf-8")
        self.assertEqual(text, (
            f"Notestradamus: this repo's docs index, loaded from {self.folder}/INDEX.md. "
            "This is the whole file, so don't read it again. "
            f"Its links are relative to {self.folder}. "
            "Before searching code to learn how something works, open the docs below that match.\n\n" + index))

    def test_cap_is_inclusive_and_a_longer_index_becomes_one_line(self):
        self.set_up_docs("retry-flow", "billing")
        size = len((self.folder / "INDEX.md").read_text(encoding="utf-8"))
        with mock.patch.object(hooks, "CAP", size):
            self.assertIn("This is the whole file", index_context(self.session()))
        with mock.patch.object(hooks, "CAP", size - 1):
            self.assertEqual(index_context(self.session()), (
                f"Notestradamus: this repo's working docs are indexed at {self.folder}/INDEX.md (2 docs). "
                "Before searching code to learn how something works, read it and open the docs that match."))

    def test_cap_is_4000(self):
        self.assertEqual(CAP, 4000)

    def test_silent_when_the_index_lists_no_docs(self):
        self.set_up_docs()
        self.assertIsNone(index_context(self.session()))

    def test_silent_where_notestradamus_was_not_set_up(self):
        self.assertIsNone(index_context(self.session()))  # no docs folder at all
        write(self.repo, "docs/guide.md", "# Guide\n")
        self.assertIsNone(index_context(self.session()))  # docs folder, no index
        write(self.repo, "docs/index.md", "# Welcome\n\n- [Guide](guide.md)\n")
        self.assertIsNone(index_context(self.session()))  # a docs site's home page
        write(self.repo, "docs/INDEX.md", "# Docs index\n\n- [Guide](guide.md)\n")
        self.assertIsNone(index_context(self.session()))  # an index written by hand
        self.assertIsNone(docs_folder(self.repo))

    def test_session_in_a_subfolder_uses_the_repo_docs(self):
        self.set_up_docs("retry-flow")
        (self.repo / "src").mkdir()
        self.assertIn(f"loaded from {self.folder}/INDEX.md", index_context(self.session(self.repo / "src")))

    def test_private_notes_folder_is_named(self):
        with tempfile.TemporaryDirectory() as notes:
            notes = Path(notes).resolve()
            write(notes, "explainers/retry-flow.md", doc())
            scaffold(notes)
            git(self.repo, "config", "notestradamus.docs", str(notes))
            self.assertIn(f"loaded from {notes}/INDEX.md", index_context(self.session()))
            self.assertIn(f"Its links are relative to {notes}.", index_context(self.session()))

    def test_payload_without_a_usable_cwd_is_silent(self):
        for payload in ({}, {"cwd": 5}, {"cwd": ""}):
            self.assertIsNone(index_context(payload))


class PostWriteTests(HookCase):
    def wrote(self, path, cwd=None, tool="Write"):
        return {"cwd": str(cwd or self.repo), "hook_event_name": "PostToolUse", "tool_name": tool,
                "tool_input": {"file_path": str(path)}}

    def index(self):
        return (self.folder / "INDEX.md").read_text(encoding="utf-8")

    def test_new_valid_doc_rebuilds_the_index_and_says_so_once(self):
        self.set_up_docs()
        path = write(self.repo, "docs/explainers/retry-flow.md", doc())
        self.assertEqual(post_write(self.wrote(path)),
                         f"Notestradamus: rebuilt {self.folder}/INDEX.md to match the docs.")
        self.assertIn("(explainers/retry-flow.md)", self.index())
        self.assertIsNone(post_write(self.wrote(path, tool="Edit")))

    def test_doc_without_details_is_reported_with_how_to_fix_it(self):
        self.set_up_docs("retry-flow")
        path = write(self.repo, "docs/explainers/notes.md", "# Notes\n")
        self.assertEqual(post_write(self.wrote(path)), (
            f"Notestradamus: {path} isn't a valid doc yet: no details. Fix its details now. "
            f"Every doc in {self.folder} needs title, type (explainer, investigation, plan, decision or status), "
            "summary and status (draft, current, outdated or archived), "
            f"laid out as the templates in {self.folder}/_templates/ show."))

    def test_a_list_as_the_type_is_reported(self):
        self.set_up_docs()
        path = write(self.repo, "docs/explainers/retry-flow.md", doc().replace("type: explainer", "type: [explainer]"))
        self.assertIn("unknown type", post_write(self.wrote(path)))

    def test_each_problem_is_listed(self):
        self.set_up_docs()
        text = doc().replace("status: current", "status: done").replace("summary: How retry flow works.\n", "")
        path = write(self.repo, "docs/explainers/retry-flow.md", text)
        message = post_write(self.wrote(path))
        self.assertIn("isn't a valid doc yet: missing 'summary'; unknown status 'done'.", message)
        self.assertNotIn("retry-flow.md", self.index())  # listed once its details are valid

    def test_silent_and_no_rebuild_for_files_that_are_not_docs(self):
        self.set_up_docs()
        write(self.repo, "docs/explainers/retry-flow.md", doc())  # index is now out of date
        before = self.index()
        for rel in ("docs/INDEX.md", "docs/GLOSSARY.md", "docs/_templates/explainer.md",
                    "docs/explainers/data.json", "README.md", "src/retry.py"):
            path = self.repo / rel
            if not path.exists():
                write(self.repo, rel, "x\n")
            self.assertIsNone(post_write(self.wrote(path)), rel)
        self.assertEqual(self.index(), before)

    def test_silent_and_writes_nothing_where_notestradamus_was_not_set_up(self):
        path = write(self.repo, "docs/guide.md", "# Guide\n")
        self.assertIsNone(post_write(self.wrote(path)))
        self.assertEqual(sorted(p.name for p in self.folder.iterdir()), ["guide.md"])
        hand = write(self.repo, "docs/INDEX.md", "# Docs index\n\n- [Guide](guide.md)\n")
        self.assertIsNone(post_write(self.wrote(path)))
        self.assertEqual(hand.read_text(encoding="utf-8"), "# Docs index\n\n- [Guide](guide.md)\n")

    def test_private_notes_doc_is_checked(self):
        with tempfile.TemporaryDirectory() as notes:
            notes = Path(notes).resolve()
            scaffold(notes)
            git(self.repo, "config", "notestradamus.docs", str(notes))
            path = write(notes, "explainers/notes.md", "# Notes\n")
            self.assertIn("isn't a valid doc yet: no details.", post_write(self.wrote(path)))

    def test_doc_in_another_set_up_repo_is_checked(self):
        self.set_up_docs()
        path = write(self.repo, "docs/explainers/notes.md", "# Notes\n")
        with tempfile.TemporaryDirectory() as elsewhere:
            self.assertIn("isn't a valid doc yet", post_write(self.wrote(path, cwd=elsewhere)))

    def test_path_through_a_symlink_is_recognised(self):
        self.set_up_docs()
        path = write(self.repo, "docs/explainers/notes.md", "# Notes\n")
        with tempfile.TemporaryDirectory() as other:
            link = Path(other) / "link"
            os.symlink(self.repo, link)
            via_link = link / "docs" / "explainers" / "notes.md"
            self.assertIn("isn't a valid doc yet", post_write(self.wrote(via_link, cwd=link)))

    def test_payload_without_a_usable_file_path_is_silent(self):
        self.set_up_docs()
        for payload in ({}, {"cwd": str(self.repo)}, {"cwd": str(self.repo), "tool_input": None},
                        {"cwd": str(self.repo), "tool_input": {"file_path": 5}},
                        {"cwd": str(self.repo), "tool_input": {"file_path": "notes.md"}}):
            self.assertIsNone(post_write(payload))

class RunTests(HookCase):
    def test_reply_is_wrapped_for_each_event(self):
        self.set_up_docs("retry-flow")
        payload = json.dumps(self.session())
        for event, name in (("session-start", "SessionStart"), ("subagent-start", "SubagentStart")):
            self.assertEqual(json.loads(run(event, io.StringIO(payload))), {"hookSpecificOutput": {
                "hookEventName": name, "additionalContext": index_context(self.session())}})
        path = write(self.repo, "docs/explainers/notes.md", "# Notes\n")
        wrote = json.dumps({"cwd": str(self.repo), "tool_input": {"file_path": str(path)}})
        reply = json.loads(run("post-write", io.StringIO(wrote)))["hookSpecificOutput"]
        self.assertEqual(reply["hookEventName"], "PostToolUse")
        self.assertIn("isn't a valid doc yet", reply["additionalContext"])

    def test_nothing_to_say_is_an_empty_string(self):
        self.assertEqual(run("session-start", io.StringIO(json.dumps(self.session()))), "")

    def test_bad_input_is_an_empty_string(self):
        self.set_up_docs("retry-flow")
        for text in ("", "not json", "[]", "null", '{"cwd": 5}', '{"tool_input": "x"}',
                     '{"cwd": "/no/such/folder", "tool_input": {"file_path": "/no/such/folder/a.md"}}'):
            for event in (*EVENTS, "bogus", ""):
                self.assertEqual(run(event, io.StringIO(text)), "", (event, text))

    def test_a_crash_inside_a_hook_is_an_empty_string(self):
        def boom(payload):
            raise RuntimeError("boom")
        with mock.patch.dict(hooks.EVENTS, {"session-start": ("SessionStart", boom)}):
            self.assertEqual(run("session-start", io.StringIO(json.dumps(self.session()))), "")

    def cli(self, *args, stdin=""):
        out, err = io.StringIO(), io.StringIO()
        with mock.patch("sys.stdin", io.StringIO(stdin)), redirect_stdout(out), redirect_stderr(err):
            code = main(list(args))
        return code, out.getvalue(), err.getvalue()

    def test_cli_prints_the_reply_and_exits_0(self):
        self.set_up_docs("retry-flow")
        code, out, err = self.cli("hook", "session-start", stdin=json.dumps(self.session()))
        self.assertEqual((code, err), (0, ""))
        self.assertIn("this repo's docs index", json.loads(out)["hookSpecificOutput"]["additionalContext"])

    def test_cli_is_quiet_and_exits_0_whatever_it_is_given(self):
        for args in (("hook",), ("hook", "bogus"), ("hook", "post-write", "extra"), ("hook", "session-start")):
            self.assertEqual(self.cli(*args, stdin="not json"), (0, "", ""), args)

ROOT = Path(__file__).resolve().parents[1]


def declared(event):
    """The one hook entry declared for a Claude Code event."""
    entries = json.loads((ROOT / "hooks" / "hooks.json").read_text(encoding="utf-8"))["hooks"][event]
    assert len(entries) == 1 and len(entries[0]["hooks"]) == 1
    return entries[0]


class EncodingTests(HookCase):
    def test_hook_input_is_read_as_utf8_whatever_the_locale(self):
        self.set_up_docs("retry-flow")
        path = write(self.repo, "docs/explainers/notes.md", "# Notes \u201cquoted\u201d\n")
        payload = json.dumps({"cwd": str(self.repo), "tool_input": {"file_path": str(path),
                              "content": "# Notes \u201cquoted\u201d\n"}}, ensure_ascii=False).encode("utf-8")
        stdin = io.TextIOWrapper(io.BytesIO(payload), encoding="cp1252")
        out = io.StringIO()
        with mock.patch("sys.stdin", stdin), redirect_stdout(out):
            self.assertEqual(main(["hook", "post-write"]), 0)
        self.assertIn("isn't a valid doc yet", out.getvalue())

    def test_a_doc_that_is_not_utf8_is_reported_not_fatal(self):
        self.set_up_docs("retry-flow")
        (self.folder / "explainers" / "latin.md").write_bytes(b"# Caf\xe9\n")
        path = write(self.repo, "docs/explainers/notes.md", "# Notes\n")
        message = post_write({"cwd": str(self.repo), "tool_input": {"file_path": str(path)}})
        self.assertIn(f"{path} isn't a valid doc yet: no details.", message)
        latin = [d for d in load(self.folder) if d.path.name == "latin.md"]
        self.assertEqual(len(latin), 1)
        self.assertIn("not UTF-8", latin[0].error)

    def test_a_failed_rebuild_still_reports_the_front_matter(self):
        self.set_up_docs()
        path = write(self.repo, "docs/explainers/notes.md", doc().replace("status: current\n", ""))
        with mock.patch("pathlib.Path.write_text", side_effect=PermissionError("read-only")):
            message = post_write({"cwd": str(self.repo), "tool_input": {"file_path": str(path)}})
        self.assertEqual(message.count("\n"), 0)
        self.assertIn("isn't a valid doc yet: missing 'status'", message)


class HooksFileTests(HookCase):
    def test_declares_three_hooks_with_a_10_second_limit(self):
        for event, name, matcher in (("PostToolUse", "post-write", "Write|Edit|MultiEdit"),
                                     ("SessionStart", "session-start", None),
                                     ("SubagentStart", "subagent-start", "Explore|Plan|general-purpose")):
            entry = declared(event)
            self.assertEqual(entry.get("matcher"), matcher)
            hook = entry["hooks"][0]
            self.assertEqual((hook["type"], hook["timeout"]), ("command", 10))
            self.assertIn(f'"${{CLAUDE_PLUGIN_ROOT}}/skills/notestradamus/scripts/nd" hook {name}', hook["command"])

    def shell(self, event, stdin, path=None):
        env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
        env["CLAUDE_PLUGIN_ROOT"] = str(ROOT)
        if path is not None:
            env["PATH"] = path
        return subprocess.run(["/bin/sh", "-c", declared(event)["hooks"][0]["command"]], input=stdin, cwd=self.repo,
                              env=env, capture_output=True, text=True)

    def test_declared_commands_work_end_to_end(self):
        self.set_up_docs("retry-flow")
        path = write(self.repo, "docs/explainers/notes.md", "# Notes\n")
        wrote = json.dumps({"cwd": str(self.repo), "tool_input": {"file_path": str(path)}})
        result = self.shell("PostToolUse", wrote)
        self.assertEqual((result.returncode, result.stderr), (0, ""))
        self.assertIn("isn't a valid doc yet", json.loads(result.stdout)["hookSpecificOutput"]["additionalContext"])
        for event in ("SessionStart", "SubagentStart"):
            result = self.shell(event, json.dumps(self.session()))
            self.assertEqual((result.returncode, result.stderr), (0, ""))
            self.assertEqual(json.loads(result.stdout)["hookSpecificOutput"]["hookEventName"], event)

    def test_declared_commands_are_silent_on_bad_input(self):
        for event in ("PostToolUse", "SessionStart", "SubagentStart"):
            result = self.shell(event, "not json")
            self.assertEqual((result.returncode, result.stdout, result.stderr), (0, "", ""), event)

    def test_declared_commands_are_silent_without_python3(self):
        with tempfile.TemporaryDirectory() as empty:
            for event in ("PostToolUse", "SessionStart", "SubagentStart"):
                result = self.shell(event, json.dumps(self.session()), path=empty)
                self.assertEqual((result.returncode, result.stdout, result.stderr), (0, "", ""), event)

if __name__ == "__main__":
    unittest.main()
