import io
import unittest
from contextlib import redirect_stderr, redirect_stdout

from notestradamus.cli import main

from .helpers import commit, doc, make_repo, write


class CliTests(unittest.TestCase):
    def setUp(self):
        self.tmp, self.repo = make_repo()
        write(self.repo, "src/retry.py", "x = 1\n")
        base = commit(self.repo)
        write(self.repo, "docs/explainers/retry.md", doc(touches=["src/retry.py"], commit_=base))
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
        code, out = self.run_cli("check")
        self.assertEqual(code, 1)
        self.assertIn("docs/explainers/retry.md: touched code changed", out)


if __name__ == "__main__":
    unittest.main()
