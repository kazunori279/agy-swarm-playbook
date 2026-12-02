"""The collector on a synthetic agy home: archives, incremental reads, failing sources."""

import json
import os
import pathlib
import sys
import tempfile
import unittest
from unittest import mock

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))

import synth  # noqa: E402


class Collect(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = pathlib.Path(self.tmp.name)
        self.cache = root / "cache"
        os.environ["SWARM_DASH_CACHE"] = str(self.cache)
        import importlib

        import store

        importlib.reload(store)
        import collect

        importlib.reload(collect)
        self.store, self.collect = store, collect
        self.home, self.coord, self.worker = synth.agy_home(root / "agy")
        self.repo = root / "repo"  # not a git repository: no origin, no GitHub
        self.repo.mkdir()
        self.events = root / "events.jsonl"
        self.events.write_text(
            json.dumps(
                {"t": 1800000100, "kind": "claim_won", "issue": 1, "worker": "dev-1"}
            )
            + "\n"
            + json.dumps(
                {"t": 1700000000, "kind": "landed", "issue": 9, "worker": "old"}
            )
            + "\n"
        )

    def tearDown(self):
        os.environ.pop("SWARM_DASH_CACHE", None)
        self.tmp.cleanup()

    def collector(self, **kw):
        c = self.collect.Collector(
            repo_dir=self.repo,
            agy_home=self.home,
            events=self.events,
            use_github=False,
            **kw,
        )
        c._git_at = 1e18  # skip git: the repo has no history
        return c

    def test_archive_and_state(self):
        d = self.collector().collect_once()
        self.assertTrue((d / "run.json").exists())
        run = json.loads((d / "run.json").read_text())
        self.assertEqual(run["conversation"], self.coord)
        self.assertEqual(run["start"], 1800000000)
        self.assertEqual(run["title"], "Example swarm")
        self.assertTrue(run["sources"]["board"]["ok"])
        self.assertFalse(run["sources"]["github"]["ok"])
        S = self.store.load(d)
        self.assertEqual([p["seq"] for p in S["posts"]], [1, 2])
        self.assertEqual(S["members"]["dev-1"]["conversation_id"], self.worker)
        self.assertEqual(
            len(S["events"]), 1
        )  # the event from before the run is not copied
        self.assertEqual(
            S["tokens"][self.coord]["models"]["gemini-4-argon-high"]["thinking"], 30
        )
        # the worker DB holds one forked call of the coordinator: not counted
        self.assertEqual(
            S["tokens"][self.worker]["models"]["gemini-4-argon-high"]["calls"], 1
        )
        rows = {(r["c"], r["model"]): r for r in S["agents"]}
        self.assertEqual(rows[(self.coord, "gemini-4-argon-high")]["i"], 1000)
        self.assertEqual(sum(r["q"] for r in S["agents"] if r["c"] == self.worker), 1)
        self.assertEqual(
            S["convs"]["c0000000-0000-4000-8000-00000000000c"]["type"], "workflow"
        )
        self.assertTrue(list((d / "members").glob("*.json")))

    def test_incremental_and_survives_deletion(self):
        c = self.collector()
        d = c.collect_once()
        c.collect_once()
        self.assertEqual(len(self.store.load(d)["posts"]), 2)  # no duplicates
        board = self.home / "brain" / self.coord / ".system_generated/swarm/board.jsonl"
        with open(board, "a") as f:
            f.write(
                json.dumps(
                    {
                        "seq": 3,
                        "agent": "reviewer",
                        "text": "@dev-1 [reviewed] #1 approve",
                        "time": "2027-01-15 08:06:00",
                    }
                )
                + "\n"
            )
        with open(self.events, "a") as f:
            f.write(
                json.dumps(
                    {
                        "t": 1800000400,
                        "kind": "land_start",
                        "issue": 1,
                        "worker": "dev-1",
                        "fast": False,
                    }
                )
                + "\n"
            )
        c.collect_once()
        S = self.store.load(d)
        self.assertEqual([p["seq"] for p in S["posts"]], [1, 2, 3])
        self.assertEqual([e["kind"] for e in S["events"]], ["claim_won", "land_start"])
        # agy deletes the conversation: the archive keeps what was read
        import shutil

        shutil.rmtree(self.home / "brain" / self.worker)
        c.collect_once()
        self.assertEqual(
            sum(1 for r in self.store.load(d)["agents"] if r["c"] == self.worker), 3
        )

    def test_failing_sources_do_not_stop_the_rest(self):
        bad = self.home / "conversations" / f"{self.worker}.db"
        bad.write_bytes(b"not sqlite" * 50)
        self.events.unlink()
        self.events.mkdir()  # unreadable as a file
        d = self.collector().collect_once()
        run = json.loads((d / "run.json").read_text())
        self.assertFalse(run["sources"]["tokens"]["ok"])
        self.assertIn("transcript counts", run["sources"]["tokens"]["error"])
        self.assertTrue(run["sources"]["board"]["ok"])
        S = self.store.load(d)
        self.assertEqual(S["tokens"][self.worker]["source"], "error")
        import metrics

        st = metrics.state(S, wall=1800000000 + 600, prices={})
        self.assertTrue(st["cost"]["available"])  # transcript tokens fill in
        self.assertEqual(st["cost"]["source"], "mixed")

    def test_no_swarm(self):
        c = self.collect.Collector(
            repo_dir=self.repo,
            agy_home=pathlib.Path(self.tmp.name) / "none",
            use_github=False,
        )
        self.assertIsNone(c.collect_once())

    def test_fixed_conversation_and_feeds(self):
        ux = pathlib.Path(self.tmp.name) / "ux.jsonl"
        ux.write_text(json.dumps({"t": 1800000500, "score": 77}) + "\n")
        d = self.collector(conversation=self.coord, ux=ux).collect_once()
        self.assertEqual(self.store.load(d)["ux"], [{"t": 1800000500, "score": 77}])

    def test_git_landings_from_a_private_mirror(self):
        import subprocess

        root = pathlib.Path(self.tmp.name)
        env = {
            **os.environ,
            "GIT_AUTHOR_DATE": "@1800000600 +0000",
            "GIT_COMMITTER_DATE": "@1800000600 +0000",
            "GIT_CONFIG_GLOBAL": "/dev/null",
            "GIT_CONFIG_SYSTEM": "/dev/null",
        }

        def git(*a, cwd=None):
            subprocess.run(
                [
                    "git",
                    "-c",
                    "user.name=t",
                    "-c",
                    "user.email=t@example.com",
                    "-c",
                    "commit.gpgsign=false",
                    *a,
                ],
                cwd=cwd,
                env=env,
                check=True,
                capture_output=True,
            )

        git("init", "-q", "--bare", "-b", "main", str(root / "remote.git"))
        work = root / "work"
        git("clone", "-q", str(root / "remote.git"), str(work))
        git(
            "commit",
            "-q",
            "--allow-empty",
            "-m",
            "Add greeting\n\nFixes #3, closes #4",
            cwd=work,
        )
        git("commit", "-q", "--allow-empty", "-m", "Tidy", cwd=work)
        git("push", "-q", "origin", "HEAD:main", cwd=work)
        c = self.collect.Collector(
            repo_dir=work, agy_home=self.home, events=self.events, use_github=False
        )
        d = c.collect_once()
        rows = self.store.load(d)["landings"]
        self.assertEqual(
            [(r["t"], r["fixes"]) for r in rows],
            [(1800000600, [3, 4]), (1800000600, [])],
        )
        self.assertTrue((self.cache / c.key / "mirror.git" / "HEAD").exists())

    def test_github_poll_uses_the_store(self):
        c = self.collector()
        c.use_github, c.slug = True, "example/hello"
        issue = {
            "number": 1,
            "title": "t",
            "state": "open",
            "labels": [{"name": "P0"}],
            "created_at": "2027-01-15T07:00:00Z",
            "closed_at": None,
            "updated_at": "2027-01-15T08:00:00Z",
            "user": {"login": "x"},
            "body": "Blocked by: #5\nFound by: sweep-1",
        }
        ev = {
            "id": 7,
            "event": "labeled",
            "created_at": "2027-01-15T08:01:00Z",
            "issue": {"number": 1},
            "label": {"name": "claimed:dev-1"},
            "actor": {"login": "x"},
        }

        def fake(path, etag=None, timeout=60):
            if "/issues/events" in path:
                return 200, '"e1"', "", [ev]
            return 200, '"i1"', "", [issue, {"number": 2, "pull_request": {}}]

        with mock.patch("github.gh_get", side_effect=fake):
            d = c.collect_once()
        S = self.store.load(d)
        self.assertEqual(S["issues"][0]["blocked_by"], [5])
        self.assertEqual(S["issues"][0]["found_by"], "sweep-1")
        self.assertNotIn("body", S["issues"][0])
        self.assertEqual(len(S["issues"]), 1)
        self.assertEqual(S["gh_events"][0]["label"], "claimed:dev-1")


if __name__ == "__main__":
    unittest.main()
