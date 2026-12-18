"""FL-316: three CLAUDE.md rules checked on a PR's diff, the same for every tool (Claude Code, Codex, Antigravity).

    python3 scripts/pr_rules_check.py --base origin/main                      # this branch against main
    python3 scripts/pr_rules_check.py --base origin/main --body-file pr.md    # with the PR description
In CI (.github/workflows/pr-rules.yml) the base and head are the PR's, and the description comes from $PR_BODY.

What it checks, on what the PR changes (git diff from the merge base, renames counted as delete + add):
  1. history/ is write-once (REVIEW.md 1; verify skill: never commit history/ from a local build). Any added, changed
     or deleted file under history/ is flagged. The hourly Refresh pushes history/ straight to main, not through a PR.
  2. No weakened tests (CLAUDE.md, Verification: never skip, retry, sleep or loosen a test). An added line in tests/
     that skips (unittest skip decorators, skipTest, expectedFailure; node:test skip, todo, only), sleeps
     (time.sleep, setTimeout) or retries (@retry, @flaky, retries=) is flagged. Comment lines, and text inside a
     one-line quoted string (a test of this script holds the patterns as data), are ignored.
     "Loosened" (a wider tolerance, a weaker assert) can't be told from a real fix by pattern, so it stays a review
     question (REVIEW.md 6).
  3. A check weakened needs a reason (CLAUDE.md, Verification: a change must not edit the check that judges it unless
     the PR explains why the check was wrong). Check files are tests/, validate.py, .github/workflows/check.yml,
     scripts/*_check.py, and this script and its workflow. Flagged: deleting one, or a PR that removes more checks
     from a file than it adds (an assert, expect(, validate.py's errors.append(, a test function). Updating an assert
     in place (one out, one in) or adding tests passes: replaying the last 40 merged PRs, flagging every removed line
     failed a quarter of them on routine updates (a renamed import, a changed expected value), and a check that
     cries wolf gets a reason pasted in by habit.

Each rule has a way through, because each has real exceptions (restoring a corrupted snapshot, deleting a wrong test):
a section in the PR description with that heading and some text under it.
  rule 1: "## Why history/ changes"
  rules 2 and 3: "## Why the check changed"

Missing or ambiguous input: no description (empty $PR_BODY, no --body-file) counts as no sections, so a flagged change
fails and says which heading to add. A heading with nothing under it, or only an HTML comment (the PR template's
placeholder), doesn't count. A base git can't find, or any git error, raises: the check fails loudly rather than
passing on an empty diff.
Exit code 0 when nothing is flagged or every flag has its section, 1 otherwise.
"""
import argparse
import os
import re
import subprocess
import sys
from fnmatch import fnmatch
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HISTORY_SECTION = "Why history/ changes"
CHECK_SECTION = "Why the check changed"
CHECK_FILES = ("tests/*", "validate.py", ".github/workflows/check.yml", "scripts/*_check.py",
               "scripts/pr_rules_check.py", ".github/workflows/pr-rules.yml")
WEAKENING = [   # (pattern, what it does), matched on added non-comment lines in tests/
    (r"@(unittest\.)?skip(If|Unless)?\b|\.skipTest\(|\bskip(If|Unless)\(", "skips a test"),
    (r"@(unittest\.)?expectedFailure\b", "marks a test as expected to fail"),
    (r"\b(test|it|describe)\.(skip|todo|only)\s*\(|[{,]\s*(skip|todo|only)\s*:", "skips or narrows node tests"),
    (r"\btime\.sleep\s*\(|\bsetTimeout\s*\(", "sleeps"),
    (r"@retry\b|@flaky\b|\bretries\s*[=:]|\bretry\s*:", "retries"),
]

STRINGS = re.compile(r"'[^'\n]*'|\"[^\"\n]*\"")   # one-line quoted strings
CHECK_LINE = re.compile(   # one check: an assertion, a validate.py error or warning, a screen-check failure, a test
    r"\bassert\b|\.assert\w*\(|\bassert\.\w+\(|\bexpect\(|\b(errors|warnings|problems)\.append\(|"
    r"raise SystemExit|\bdef test_\w+|^\s*(test|it)\s*\(")


def git(*args):
    r = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {r.stderr.strip()}")
    return r.stdout


def changes(base, head):
    """{path: {"status": A/M/D, "added": [(line_no, text)], "removed": [text]}} for what head changes since the merge
    base with base."""
    out = {}
    for line in git("diff", "--name-status", "--no-renames", f"{base}...{head}").splitlines():
        status, path = line.split("\t", 1)
        out[path] = {"status": status[0], "added": [], "removed": []}
    path, new_no = None, 0
    for line in git("diff", "-U0", "--no-renames", "--no-color", f"{base}...{head}").splitlines():
        if line.startswith("--- "):
            path = line[6:] if line.startswith("--- a/") else None   # "--- /dev/null": a new file, named by +++
        elif line.startswith("+++ "):
            if line.startswith("+++ b/"):
                path = line[6:]   # "+++ /dev/null": a deleted file, keep the name from its --- line
        elif line.startswith("@@"):
            m = re.search(r"\+(\d+)", line)
            new_no = int(m.group(1)) if m else 0
        elif path in out and line.startswith("+"):
            out[path]["added"].append((new_no, line[1:]))
            new_no += 1
        elif path in out and line.startswith("-"):
            out[path]["removed"].append(line[1:])
    return out


def section(body, title):
    """The text under a Markdown heading called title (any level, case ignored) up to the next heading, stripped;
    None when there is no such heading or nothing under it. HTML comments are dropped first (FL-317): the PR
    template keeps both reason sections inside a comment, so an untouched template gives no reason."""
    lines = re.sub(r"<!--.*?(-->|$)", "", body or "", flags=re.S).splitlines()
    for i, line in enumerate(lines):
        m = re.match(r"^\s{0,3}#{1,6}\s+(.*?)\s*#*\s*$", line)
        if m and m.group(1).strip().lower() == title.lower():
            text = []
            for nxt in lines[i + 1:]:
                if re.match(r"^\s{0,3}#{1,6}\s", nxt):
                    break
                text.append(nxt)
            text = "\n".join(text).strip()
            return text or None
    return None


def is_check(path):
    return any(fnmatch(path, p) for p in CHECK_FILES)


def is_comment(text):
    return text.strip().startswith(("#", "//", "*", "/*"))


def findings(files, body):
    """(rule, path, message) for every flagged change that its PR-description section doesn't cover."""
    out = []
    history = sorted(p for p in files if p.startswith("history/"))
    if history and not section(body, HISTORY_SECTION):
        for p in history:
            did = {"A": "adds", "D": "deletes"}.get(files[p]["status"], "changes")
            out.append(("history", p, f"{did} a write-once snapshot; add a '## {HISTORY_SECTION}' section to the PR "
                                      f"if this is on purpose"))
    if not section(body, CHECK_SECTION):
        for p in sorted(files):
            f = files[p]
            if p.startswith("tests/"):
                for no, text in f["added"]:
                    if is_comment(text):
                        continue
                    code = STRINGS.sub("''", text)   # a pattern inside a string is data, not a call
                    for pattern, what in WEAKENING:
                        if re.search(pattern, code):
                            out.append(("weakened test", f"{p}:{no}", f"{what}: {text.strip()[:100]}"))
                            break
            if is_check(p):
                gone = sum(1 for t in f["removed"] if not is_comment(t) and CHECK_LINE.search(t))
                new = sum(1 for _, t in f["added"] if not is_comment(t) and CHECK_LINE.search(t))
                if f["status"] == "D":
                    out.append(("check weakened", p, f"deletes this check file ({gone} checks)"))
                elif gone > new:
                    out.append(("check weakened", p, f"removes {gone} checks and adds {new}"))
        if any(r != "history" for r, _, _ in out):
            out.append(("", "", f"if these are on purpose, add a '## {CHECK_SECTION}' section to the PR saying why"))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--base", required=True, help="the branch or commit the PR merges into, e.g. origin/main")
    ap.add_argument("--head", default="HEAD")
    ap.add_argument("--body-file", help="the PR description (default: $PR_BODY, else none)")
    a = ap.parse_args()
    body = Path(a.body_file).read_text() if a.body_file else os.environ.get("PR_BODY", "")
    files = changes(a.base, a.head)
    found = findings(files, body)
    for rule, where, msg in found:
        print(f"{rule}: {where}: {msg}" if rule else msg)
    if found:
        print(f"PR rules: FAIL ({sum(1 for r, _, _ in found if r)} flagged in {len(files)} changed files)")
        sys.exit(1)
    covered = [t for t in (HISTORY_SECTION, CHECK_SECTION) if section(body, t)]
    given = f"; reasons given: {', '.join(covered)}" if covered else ""
    print(f"PR rules: ok ({len(files)} changed files{given})")


if __name__ == "__main__":
    main()
