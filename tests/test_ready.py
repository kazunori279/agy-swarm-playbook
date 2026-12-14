"""ready.sh and ux_sweep.py's queue() agree on which issues are ready (issue #11): every
"Blocked by:" line counts, an issue is blocked only while a listed issue is still open (a closed
issue, a pull request number or a typo does not block), and ready.sh orders owner-request, then
regression, then the backlog, by priority inside each, with no label counting as P2.

Needs bash and python3; no network. Run:

    python3 -m unittest discover -s tests
"""

import json
import os
import pathlib
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / ".agents/skills/swarm-playbook/scripts"

# Open issues as gh would list them. #2 and #3 are open; #1, #50 and #99 are not open issues.
ISSUES = [
    {"number": 2, "title": "open blocker", "labels": [{"name": "P1"}], "body": ""},
    {
        "number": 3,
        "title": "another open blocker",
        "labels": [{"name": "P1"}],
        "body": "",
    },
    {
        "number": 10,
        "title": "second line names an open issue",
        "labels": [{"name": "P0"}],
        "body": "Blocked by: #1\nBlocked by: #2",
    },
    {
        "number": 11,
        "title": "blockers all closed or unknown",
        "labels": [{"name": "P0"}],
        "body": "Blocked by: #1, #99\nBlocked by: #50",
    },
    {
        "number": 12,
        "title": "P2 regression",
        "labels": [{"name": "regression"}, {"name": "P2"}],
        "body": "",
    },
    {
        "number": 13,
        "title": "P0 regression",
        "labels": [{"name": "regression"}, {"name": "P0"}],
        "body": "",
    },
    {"number": 14, "title": "no priority label", "labels": [], "body": ""},
    {
        "number": 15,
        "title": "P2 ux-found",
        "labels": [{"name": "ux-found"}, {"name": "P2"}],
        "body": "",
    },
    {
        "number": 16,
        "title": "owner request",
        "labels": [{"name": "owner-request"}, {"name": "P1"}],
        "body": "",
    },
]

FAKE_GH = r"""#!/usr/bin/env python3
import os, sys
if sys.argv[1:3] == ["issue", "list"] and "open" in sys.argv:
    print(open(os.environ["FAKE_ISSUES"]).read())
else:
    print("[]")
"""


class ReadyTest(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp())
        (self.tmp / "issues.json").write_text(json.dumps(ISSUES))
        bin_dir = self.tmp / "bin"
        bin_dir.mkdir()
        (bin_dir / "gh").write_text(FAKE_GH)
        (bin_dir / "gh").chmod(0o755)
        repo = self.tmp / "repo"
        subprocess.run(["git", "init", "-q", str(repo)], check=True)
        subprocess.run(
            ["git", "init", "-q", "--bare", str(self.tmp / "origin.git")], check=True
        )
        subprocess.run(
            ["git", "remote", "add", "origin", str(self.tmp / "origin.git")],
            cwd=repo,
            check=True,
        )
        self.repo = repo
        self.env = dict(
            os.environ,
            PATH=f"{bin_dir}:{os.environ['PATH']}",
            FAKE_ISSUES=str(self.tmp / "issues.json"),
            GIT_CONFIG_GLOBAL="/dev/null",
        )

    def ready_sh(self):
        r = subprocess.run(
            ["bash", str(SCRIPTS / "ready.sh")],
            cwd=self.repo,
            env=self.env,
            capture_output=True,
            text=True,
            check=True,
        )
        return [
            int(line.split("\t")[0][1:])
            for line in r.stdout.splitlines()
            if line.startswith("#")
        ]

    def sweep_queue(self):
        # ux_sweep.py runs inside run_workflow, which supplies WORKSPACES and args.
        src = (SCRIPTS / "ux_sweep.py").read_text()
        top = src[: src.index("\ndef filed_last_hour")]
        ns = {"WORKSPACES": [str(self.repo)], "args": {}}
        old = os.environ.copy()
        os.environ.update(self.env)
        try:
            exec(compile(top, "ux_sweep.py", "exec"), ns)
            return ns["queue"]()
        finally:
            os.environ.clear()
            os.environ.update(old)

    def test_every_blocked_by_line_counts_and_only_open_issues_block(self):
        ready = self.ready_sh()
        self.assertNotIn(10, ready)  # its second line names open #2
        self.assertIn(11, ready)  # #1, #50 and #99 are not open issues

    def test_ready_sh_and_ux_sweep_count_the_same(self):
        self.assertEqual(self.sweep_queue()[0], len(self.ready_sh()))

    def test_order(self):
        self.assertEqual(self.ready_sh(), [16, 13, 12, 11, 2, 3, 14, 15])


if __name__ == "__main__":
    unittest.main()
