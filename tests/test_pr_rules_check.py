"""FL-316: scripts/pr_rules_check.py flags the three PR rules, and lets each through with its reason section.

Each case builds a small throwaway git repo (main, then a branch with the PR's change), so the diff parsing is tested
on real git output, not a hand-written diff.
Missing / ambiguous: no description, or a heading with nothing under it, counts as no reason (tested below); a base
git can't find raises rather than passing on an empty diff.
"""
import importlib.util
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("pr_rules_check", ROOT / "scripts" / "pr_rules_check.py")
prc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(prc)

BASE_TEST = """import unittest

class T(unittest.TestCase):
    def test_a(self):
        self.assertEqual(1, 1)

    def test_b(self):
        self.assertTrue(True)
"""


class Repo:
    """A temp git repo with BASE_TEST and a history/ file on main; .pr() checks the branch against main."""

    def __init__(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.git("init", "-q", "-b", "main")
        self.write("tests/test_x.py", BASE_TEST)
        self.write("history/prices.json", "{}\n")
        self.write("validate.py", "errors = []\nerrors.append('a')\n")
        self.commit("base")
        self.git("checkout", "-q", "-b", "pr")

    def git(self, *args):
        env = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t",
               "GIT_COMMITTER_EMAIL": "t@t"}
        return subprocess.run(["git", *args], cwd=self.dir, check=True, capture_output=True, text=True, env=env).stdout

    def write(self, path, text):
        p = self.dir / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)

    def commit(self, msg="change"):
        self.git("add", "-A")
        self.git("commit", "-q", "-m", msg)

    def pr(self, body=""):
        old = prc.ROOT
        prc.ROOT = self.dir
        try:
            return prc.findings(prc.changes("main", "HEAD"), body)
        finally:
            prc.ROOT = old


def rules(found):
    return sorted({r for r, _, _ in found if r})


class PrRules(unittest.TestCase):
    def setUp(self):
        self.repo = Repo()
        self.addCleanup(self.repo.tmp.cleanup)

    def test_a_plain_code_change_passes(self):
        self.repo.write("optimise.py", "X = 1\n")
        self.repo.commit()
        self.assertEqual(self.repo.pr(), [])

    def test_adding_a_test_passes(self):
        self.repo.write("tests/test_x.py", BASE_TEST + "\n    def test_c(self):\n        self.assertIn(1, [1])\n")
        self.repo.commit()
        self.assertEqual(self.repo.pr(), [])

    def test_updating_an_assert_in_place_passes(self):
        self.repo.write("tests/test_x.py", BASE_TEST.replace("assertEqual(1, 1)", "assertEqual(2, 2)"))
        self.repo.commit()
        self.assertEqual(self.repo.pr(), [])

    def test_history_edit_is_flagged(self):
        self.repo.write("history/prices.json", '{"a": 1}\n')
        self.repo.write("history/new_gw9.json", "{}\n")
        self.repo.commit()
        found = self.repo.pr()
        self.assertEqual(rules(found), ["history"])
        self.assertEqual(sorted(w for r, w, _ in found if r), ["history/new_gw9.json", "history/prices.json"])

    def test_history_deletion_is_flagged(self):
        (self.repo.dir / "history/prices.json").unlink()
        self.repo.commit()
        self.assertIn("deletes", self.repo.pr()[0][2])

    def test_history_reason_lets_it_through(self):
        self.repo.write("history/prices.json", '{"a": 1}\n')
        self.repo.commit()
        self.assertEqual(self.repo.pr("## Why history/ changes\nRestores the snapshot the backup server took.\n"), [])

    def test_empty_reason_does_not_count(self):
        self.repo.write("history/prices.json", '{"a": 1}\n')
        self.repo.commit()
        self.assertEqual(rules(self.repo.pr("## Why history/ changes\n\n## Checks\nall fine\n")), ["history"])

    def test_each_weakening_is_flagged(self):
        for line in ("    @unittest.skip('flaky')", "        self.skipTest('later')", "    @unittest.expectedFailure",
                     "        time.sleep(2)", "    @retry(3)", "test.skip('x', () => {})", "it.only('y', fn)",
                     "test('z', { skip: true }, fn)", "await new Promise(r => setTimeout(r, 500))"):
            with self.subTest(line=line):
                repo = Repo()
                self.addCleanup(repo.tmp.cleanup)
                repo.write("tests/test_x.py", BASE_TEST + line + "\n")
                repo.commit()
                self.assertEqual(rules(repo.pr()), ["weakened test"])

    def test_weakening_in_a_new_test_file_is_flagged(self):
        self.repo.write("tests/test_new.py",
                        BASE_TEST + "    @unittest.skip('later')\n    def test_c(self):\n        pass\n")
        self.repo.commit()
        found = self.repo.pr()
        self.assertEqual(rules(found), ["weakened test"])
        self.assertTrue(found[0][1].startswith("tests/test_new.py:"))

    def test_weakening_in_a_comment_a_string_or_outside_tests_passes(self):
        self.repo.write("tests/test_x.py", BASE_TEST + "    # never time.sleep() here\n")
        self.repo.write("scripts/fetch.py", "import time\ntime.sleep(1)\n")
        self.repo.write("tests/test_z.py", 'BANNED = ["time.sleep(1)", "@unittest.skip(\'x\')"]\n')
        self.repo.commit()
        self.assertEqual(self.repo.pr(), [])

    def test_removing_asserts_is_flagged(self):
        self.repo.write("tests/test_x.py", BASE_TEST.replace("        self.assertTrue(True)\n", "        pass\n"))
        self.repo.commit()
        found = self.repo.pr()
        self.assertEqual(rules(found), ["check weakened"])
        self.assertIn("removes 1 checks and adds 0", found[0][2])

    def test_deleting_a_test_file_is_flagged(self):
        (self.repo.dir / "tests/test_x.py").unlink()
        self.repo.commit()
        self.assertIn("deletes this check file", self.repo.pr()[0][2])

    def test_removing_a_validate_error_is_flagged(self):
        self.repo.write("validate.py", "errors = []\n")
        self.repo.commit()
        self.assertEqual(rules(self.repo.pr()), ["check weakened"])

    def test_check_reason_lets_it_through(self):
        (self.repo.dir / "tests/test_x.py").unlink()
        self.repo.write("tests/test_y.py", BASE_TEST + "        time.sleep(1)\n")
        self.repo.commit()
        body = "## What changed\nx\n\n### Why the check changed\nStrategy retired (FL-307); its tests go with it.\n"
        self.assertEqual(self.repo.pr(body), [])

    def test_a_check_reason_does_not_cover_history(self):
        self.repo.write("history/prices.json", '{"a": 1}\n')
        self.repo.commit()
        self.assertEqual(rules(self.repo.pr("## Why the check changed\nbecause\n")), ["history"])

    def test_unknown_base_fails_loudly(self):
        old = prc.ROOT
        prc.ROOT = self.repo.dir
        try:
            with self.assertRaises(RuntimeError):
                prc.changes("no-such-branch", "HEAD")
        finally:
            prc.ROOT = old

    def test_script_exit_codes(self):
        self.repo.write("history/prices.json", '{"a": 1}\n')
        self.repo.commit()
        # The script diffs the repo it sits in, so run a copy placed (uncommitted) in the temp repo.
        env = {**os.environ, "PR_BODY": ""}
        (self.repo.dir / "scripts").mkdir(exist_ok=True)
        source = (ROOT / "scripts" / "pr_rules_check.py").read_text()
        (self.repo.dir / "scripts" / "pr_rules_check.py").write_text(source)
        copy = str(self.repo.dir / "scripts" / "pr_rules_check.py")
        fail = subprocess.run(["python3", copy, "--base", "main"], capture_output=True, text=True, env=env)
        self.assertEqual(fail.returncode, 1, fail.stdout + fail.stderr)
        self.assertIn("PR rules: FAIL", fail.stdout)
        ok = subprocess.run(["python3", copy, "--base", "main"], capture_output=True, text=True,
                            env={**env, "PR_BODY": "## Why history/ changes\nrestoring a lost snapshot\n"})
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)


if __name__ == "__main__":
    unittest.main()
