import os
import subprocess
import sys
import unittest
from pathlib import Path

import notestradamus

from .helpers import commit, doc, make_repo, write

LAUNCHER = Path(__file__).resolve().parents[1] / "skills" / "notestradamus" / "scripts" / "nd"


class LauncherTests(unittest.TestCase):
    def setUp(self):
        self.tmp, self.repo = make_repo()
        write(self.repo, "docs/explainers/retry.md", doc())
        commit(self.repo)

    def tearDown(self):
        self.tmp.cleanup()

    def run_launcher(self, *args):
        env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
        return subprocess.run([sys.executable, str(LAUNCHER), *args], cwd=self.repo, env=env,
                              capture_output=True, text=True)

    def test_launcher_runs_bundled_package_from_any_folder(self):
        result = self.run_launcher("find", "retry")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("docs/explainers/retry.md", result.stdout)

    def test_launcher_prefers_bundled_copy(self):
        result = self.run_launcher("--version")
        self.assertEqual(result.stdout.strip(), notestradamus.__version__, result.stderr)

    def test_launcher_is_executable(self):
        self.assertTrue(os.access(LAUNCHER, os.X_OK))


if __name__ == "__main__":
    unittest.main()
