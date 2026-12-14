"""GitHub polling against a stub `gh` on PATH (offline)."""

import json
import os
import pathlib
import stat
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

import github  # noqa: E402

STUB = r"""#!/usr/bin/env bash
# Answers `gh api [-H 'If-None-Match: X'] -i PATH` from files in $GH_STUB_DIR.
etag="" path=""
while [ $# -gt 0 ]; do
  case "$1" in
    -H) etag=${2#If-None-Match: }; shift 2 ;;
    api|-i) shift ;;
    *) path=$1; shift ;;
  esac
done
echo "$path|$etag" >> "$GH_STUB_DIR/calls"
if [ -n "$etag" ] && [ "$etag" = "$(cat "$GH_STUB_DIR/etag" 2>/dev/null)" ]; then
  printf 'HTTP/2.0 304 Not Modified\r\nEtag: %s\r\n\r\n' "$etag"; echo "gh: HTTP 304" >&2; exit 1
fi
case "$path" in
  *issues/events*) body=$GH_STUB_DIR/events.json ;;
  *) body=$GH_STUB_DIR/issues.json ;;
esac
printf 'HTTP/2.0 200 OK\r\nEtag: %s\r\nX-Ratelimit-Remaining: 4999\r\n\r\n' "$(cat "$GH_STUB_DIR/etag")"
cat "$body"
"""


class Stubbed(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        d = pathlib.Path(self.tmp.name)
        (d / "bin").mkdir()
        gh = d / "bin" / "gh"
        gh.write_text(STUB)
        gh.chmod(gh.stat().st_mode | stat.S_IEXEC)
        (d / "etag").write_text('W/"abc"')
        (d / "issues.json").write_text(
            json.dumps(
                [
                    {
                        "number": 1,
                        "title": "One",
                        "state": "closed",
                        "labels": [{"name": "P0"}],
                        "created_at": "2027-01-15T07:00:00Z",
                        "closed_at": "2027-01-15T08:30:00Z",
                        "updated_at": "2027-01-15T08:30:00Z",
                        "user": {"login": "a"},
                        "body": "x",
                    },
                    {
                        "number": 2,
                        "title": "PR",
                        "pull_request": {},
                        "updated_at": "2027-01-15T08:31:00Z",
                    },
                ]
            )
        )
        (d / "events.json").write_text(
            json.dumps(
                [
                    {
                        "id": 3,
                        "event": "closed",
                        "created_at": "2027-01-15T08:30:00Z",
                        "issue": {"number": 1},
                        "actor": {"login": "a"},
                    },
                    {
                        "id": 2,
                        "event": "labeled",
                        "created_at": "2027-01-15T08:00:00Z",
                        "issue": {"number": 1},
                        "label": {"name": "claimed:dev-1"},
                    },
                ]
            )
        )
        self.d = d
        self.env = {k: os.environ.get(k) for k in ("PATH", "GH_STUB_DIR")}
        os.environ["PATH"] = f"{d / 'bin'}:{os.environ['PATH']}"
        os.environ["GH_STUB_DIR"] = str(d)

    def tearDown(self):
        for k, v in self.env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        self.tmp.cleanup()

    def calls(self):
        return (self.d / "calls").read_text().splitlines()

    def test_issues_then_304(self):
        cache, issues = {}, {}
        self.assertEqual(
            github.poll_issues("o/r", cache, issues), 1
        )  # the PR is skipped
        self.assertEqual(issues[1]["labels"], ["P0"])
        self.assertEqual(cache["issues_since"], "2027-01-15T08:30:00Z")
        self.assertEqual(
            github.poll_issues("o/r", cache, issues), 1
        )  # new `since`: a new URL, fetched once
        self.assertEqual(
            github.poll_issues("o/r", cache, issues), 0
        )  # same URL: 304 to the stored ETag
        self.assertTrue(self.calls()[-1].endswith('|W/"abc"'))

    def test_events_stop_at_known_ids(self):
        cache = {}
        new = github.poll_events("o/r", cache, set())
        self.assertEqual([e["id"] for e in new], [2, 3])  # oldest first
        self.assertEqual(new[0]["label"], "claimed:dev-1")
        self.assertEqual(github.poll_events("o/r", cache, {2, 3}), [])

    def test_errors_raise(self):
        (self.d / "bin" / "gh").write_text(
            "#!/bin/sh\necho 'gh: not logged in' >&2\nexit 4\n"
        )
        with self.assertRaises(github.GhError):
            github.gh_get("repos/o/r/issues")


class Pure(unittest.TestCase):
    def test_slug(self):
        self.assertEqual(
            github.slug_of("git@github.com:me/hello-swarm.git"), "me/hello-swarm"
        )
        self.assertEqual(
            github.slug_of("https://github.com/me/hello-swarm"), "me/hello-swarm"
        )
        self.assertIsNone(github.slug_of("/srv/git/local.git"))

    def test_reduce_issue_keeps_no_body(self):
        i = github.reduce_issue(
            {
                "number": 4,
                "title": "T",
                "state": "open",
                "labels": [{"name": "b"}, {"name": "a"}],
                "body": "secret\nBlocked by: #1, #2\nFound by: sweep-0910-2",
            }
        )
        self.assertEqual(
            (i["labels"], i["blocked_by"], i["found_by"]),
            (["a", "b"], [1, 2], "sweep-0910-2"),
        )
        self.assertNotIn("secret", json.dumps(i))

    def test_reduce_issue_reads_every_blocked_by_line(self):
        i = github.reduce_issue({"number": 5, "body": "Blocked by: #1\nBlocked by: #2, #3"})
        self.assertEqual(i["blocked_by"], [1, 2, 3])


if __name__ == "__main__":
    unittest.main()
