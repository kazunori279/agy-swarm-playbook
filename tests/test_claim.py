"""claim.sh and release.sh against a local bare origin and a fake gh: exactly one of many racing
claimants wins, a late claimant loses whatever its name (the case behind issue #10), the holder can
claim again, only the holder can release, and the issue can be claimed again after release.

Needs git, bash and python3; no network. Run:

    python3 -m unittest discover -s tests
"""

import concurrent.futures
import os
import pathlib
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / ".agents/skills/swarm-playbook/scripts"

# Records label edits per issue in $FAKE_GH_DIR/labels-N, one label per line.
FAKE_GH = r"""#!/usr/bin/env python3
import os, pathlib, sys
d = pathlib.Path(os.environ["FAKE_GH_DIR"])
a = sys.argv[1:]
if a[:2] == ["issue", "edit"]:
    f = d / f"labels-{a[2]}"
    labels = f.read_text().split() if f.exists() else []
    if a[3] == "--add-label" and a[4] not in labels:
        labels.append(a[4])
    if a[3] == "--remove-label" and a[4] in labels:
        labels.remove(a[4])
    f.write_text("\n".join(labels))
"""


def git(cwd, *args):
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout


class ClaimTest(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp())
        self.origin = self.tmp / "origin.git"
        git(self.tmp, "init", "-q", "--bare", str(self.origin))
        bin_dir = self.tmp / "bin"
        bin_dir.mkdir()
        (bin_dir / "gh").write_text(FAKE_GH)
        (bin_dir / "gh").chmod(0o755)
        self.env = dict(os.environ, PATH=f"{bin_dir}:{os.environ['PATH']}", FAKE_GH_DIR=str(self.tmp),
                        SWARM_EVENTS="/dev/null", GIT_CONFIG_GLOBAL="/dev/null")

    def clone(self, name):
        d = self.tmp / name
        if not d.exists():
            git(self.tmp, "clone", "-q", str(self.origin), str(d))
        return d

    def run_script(self, script, n, name):
        r = subprocess.run(["bash", str(SCRIPTS / script), str(n), name], cwd=self.clone(name),
                           env=self.env, capture_output=True, text=True)
        return r.returncode, r.stdout + r.stderr

    def claim(self, n, name):
        return self.run_script("claim.sh", n, name)

    def release(self, n, name):
        return self.run_script("release.sh", n, name)

    def labels(self, n):
        f = self.tmp / f"labels-{n}"
        return f.read_text().split() if f.exists() else []

    def test_one_winner_among_racers(self):
        names = [f"dev-{k}" for k in (1, 2, 3, 10, 11, 20)]
        for name in names:
            self.clone(name)
        with concurrent.futures.ThreadPoolExecutor(len(names)) as pool:
            codes = dict(zip(names, pool.map(lambda w: self.claim(7, w)[0], names)))
        winners = [w for w, c in codes.items() if c == 0]
        self.assertEqual(len(winners), 1, codes)
        self.assertEqual(self.labels(7), [f"claimed:{winners[0]}"])

    def test_late_claimant_loses_whatever_its_name(self):
        self.assertEqual(self.claim(10, "dev-2")[0], 0)
        code, out = self.claim(10, "dev-10")  # "dev-10" sorts before "dev-2"
        self.assertEqual(code, 1)
        self.assertIn("held by dev-2", out)
        self.assertEqual(self.labels(10), ["claimed:dev-2"])

    def test_holder_can_claim_again(self):
        self.assertEqual(self.claim(3, "dev-5")[0], 0)
        self.assertEqual(self.claim(3, "dev-5")[0], 0)

    def test_only_holder_releases_then_issue_is_free(self):
        self.assertEqual(self.claim(4, "dev-1")[0], 0)
        self.assertEqual(self.release(4, "dev-9")[0], 1)
        self.assertEqual(self.claim(4, "dev-9")[0], 1)
        self.assertEqual(self.release(4, "dev-1")[0], 0)
        self.assertEqual(self.labels(4), [])
        self.assertEqual(git(self.tmp, "--git-dir", str(self.origin), "for-each-ref", "refs/claims/"), "")
        self.assertEqual(self.claim(4, "dev-9")[0], 0)

    def test_release_without_claim_is_harmless(self):
        self.assertEqual(self.release(5, "dev-1")[0], 0)


if __name__ == "__main__":
    unittest.main()
