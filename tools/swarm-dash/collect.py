"""The collector: reads agy files, the event log, GitHub, git and the optional feeds into the
run store (store.py). One Collector per repository; collect_once() is safe to call every
30 s and never raises because one source fails: each source's last error is kept in
run.json under "sources" and shown on the page.
"""

import json
import os
import pathlib
import re
import shutil
import subprocess
import time
import traceback

import agy
import github
import store

INTERVAL_S = 30
GITHUB_EVERY_S = 60
GIT_EVERY_S = 60
FIXES = re.compile(r"(?i)\b(?:fix(?:es|ed)?|close[sd]?|resolve[sd]?)\s+#(\d+)")


class Collector:
    def __init__(
        self,
        repo_dir=".",
        agy_home=None,
        conversation=None,
        slug=None,
        events=None,
        ux=None,
        deploy=None,
        use_github=True,
        log=None,
    ):
        self.repo_dir = pathlib.Path(repo_dir).expanduser().resolve()
        self.home = agy.resolve_home(agy_home)
        self.fixed_conversation = conversation
        self.origin = store.origin_url(self.repo_dir)
        self.slug = slug or github.slug_of(self.origin)
        self.key = (
            store.repo_key(self.origin)
            if self.origin
            else store.repo_key(str(self.repo_dir))
        )
        self.events_path = pathlib.Path(
            events
            or os.environ.get("SWARM_EVENTS")
            or store.CACHE / self.key / "events.jsonl"
        ).expanduser()
        self.ux_path = (
            pathlib.Path(ux).expanduser()
            if ux
            else self.repo_dir / ".agents/swarm/ux.jsonl"
        )
        self.deploy_path = (
            pathlib.Path(deploy).expanduser()
            if deploy
            else self.repo_dir / ".agents/swarm/deploy.jsonl"
        )
        self.use_github = use_github and bool(self.slug)
        self.log = log or (lambda msg: None)
        self.run_dir = None
        self._gh_at = self._git_at = 0.0

    # --- bookkeeping ---------------------------------------------------------------
    def _source(self, run, name, fn):
        src = run.setdefault("sources", {}).setdefault(name, {})
        try:
            new = fn()
            src.update(ok=True, error=None, last_read=time.time())
            if new:
                src["last_new"] = time.time()
            return new
        except Exception as e:  # one source must not stop the others
            src.update(ok=False, error=f"{type(e).__name__}: {str(e)[:200]}")
            self.log(f"{name}: {src['error']}\n{traceback.format_exc(limit=3)}")
            return 0

    def _open_run(self, cid):
        meta = agy.read_json(agy.sg(self.home, cid) / "swarm/swarm.json", {}) or {}
        start = agy.parse_time(meta.get("created_at"))
        if start is None:
            board = agy.sg(self.home, cid) / "swarm/board.jsonl"
            try:
                first = board.read_text(errors="replace").split("\n", 1)[0]
                start = (agy.board_post(first) or {}).get("t")
            except OSError:
                start = None
        start = start or time.time()
        rid = time.strftime("%Y%m%d-%H%M", time.gmtime(start)) + "-" + cid[:8]
        d = store.runs_dir(self.key) / rid
        d.mkdir(parents=True, exist_ok=True)
        run = store.read_json(d / "run.json", {}) or {}
        run.update(
            id=rid,
            conversation=cid,
            start=run.get("start") or start,
            repo=str(self.repo_dir),
            origin=self.origin,
            slug=self.slug,
            agy_home=str(self.home),
            events_path=str(self.events_path),
        )
        store.write_json(d / "run.json", run)
        self.run_dir = d
        return d, run

    # --- one pass ------------------------------------------------------------------
    def collect_once(self):
        cid = self.fixed_conversation or agy.discover(self.home, self.repo_dir)
        if not cid:
            return None
        if self.run_dir is None or self.run_dir.name[-8:] != cid[:8]:
            self._open_run(cid)
        d = self.run_dir
        run = store.read_json(d / "run.json", {}) or {}
        state = store.read_json(d / "state.json", {}) or {}
        title = None
        if (agy.sg(self.home, cid) / "swarm/members.json").exists():
            title = (
                agy.read_json(agy.sg(self.home, cid) / "swarm/members.json", {}) or {}
            ).get("title")
        if title:
            run["title"] = title
        self._source(run, "board", lambda: self.board(d, cid, state))
        self._source(run, "members", lambda: self.members(d, cid))
        self._source(run, "transcripts", lambda: self.transcripts(d, cid, state))
        self._source(run, "tokens", lambda: self.tokens(d, state))
        self._source(run, "events", lambda: self.events(d, run, state))
        self._source(run, "feeds", lambda: self.feeds(d))
        now = time.time()
        if self.use_github and now - self._gh_at >= GITHUB_EVERY_S:
            self._gh_at = now
            self._source(run, "github", lambda: self.github(d, state))
        elif not self.use_github:
            run.setdefault("sources", {})["github"] = {
                "ok": False,
                "error": "off (--no-github or no GitHub remote)",
            }
        if not self.origin and not (self.repo_dir / ".git").exists():
            run.setdefault("sources", {})["git"] = {"ok": False, "error": "off (not a git repository)"}
        elif now - self._git_at >= GIT_EVERY_S:
            self._git_at = now
            self._source(run, "git", lambda: self.git(d, run))
        run["last_collect"] = now
        news = [s.get("last_new") or 0 for s in run.get("sources", {}).values()]
        run["last_new_data"] = max(news) if news else None
        store.write_json(d / "state.json", state)
        store.write_json(d / "run.json", run)
        return d

    def board(self, d, cid, state):
        src = agy.sg(self.home, cid) / "swarm/board.jsonl"
        st = state.setdefault("board", {})
        rows = [p for p in map(agy.board_post, agy.read_new_lines(src, st)) if p]
        last = st.get("last_seq", 0)
        rows = [
            p for p in rows if p["seq"] > last
        ]  # agy rewrote the board: skip what we have
        if rows:
            st["last_seq"] = rows[-1]["seq"]
            store.append_jsonl(d / "board.jsonl", rows)
        for name in ("plan.json", "swarm.json"):
            f = src.with_name(name)
            if f.exists():
                shutil.copy2(f, d / name)
        return len(rows)

    def members(self, d, cid):
        cur = agy.members(self.home, cid)
        if not cur:
            return 0
        old = store.read_json(d / "members.json", {}) or {}
        now = time.time()
        changed = [
            n
            for n, m in cur.items()
            if {k: old.get(n, {}).get(k) for k in ("phase", "killed")}
            != {k: m.get(k) for k in ("phase", "killed")}
        ]
        if changed or set(old) - set(cur):
            store.append_jsonl(
                d / "members_log.jsonl",
                [
                    {
                        "t": now,
                        "name": n,
                        **{
                            k: cur[n].get(k)
                            for k in ("role", "phase", "killed", "conversation_id")
                        },
                    }
                    for n in changed
                ],
            )
            store.write_json(d / "members.json", cur)
            store.write_json(d / f"members/{int(now)}.json", cur)
        p = agy.plan(self.home, cid)
        if p:
            store.write_json(d / "plan.json", p)
        return len(changed)

    def transcripts(self, d, cid, state):
        convs = store.read_json(d / "convs.json", {}) or {}
        convs.setdefault(cid, {"name": "coordinator", "type": "coordinator"})
        for child, ty in agy.children(self.home, cid).items():
            convs.setdefault(child, {"name": None, "type": ty})
        for name, m in (store.read_json(d / "members.json", {}) or {}).items():
            c = m.get("conversation_id")
            if c:
                rec = convs.setdefault(c, {"type": "worker"})
                rec["name"] = name
                if m.get("role") == "coordinator":
                    rec["type"] = "coordinator"
        store.write_json(d / "convs.json", convs)
        offsets = state.setdefault("transcripts", {})
        rows, new = {}, 0
        for c in convs:
            st = offsets.setdefault(c, {})
            lines = agy.read_new_lines(
                agy.sg(self.home, c) / "logs/transcript.jsonl", st
            )
            if st.pop("reset", False):
                lines = []  # the transcript was rewritten; what we archived stays
            for line in lines:
                s = agy.step(line)
                if not s:
                    continue
                t, kind, model, i, r, o = s
                key = (int(t // 60), c, model if kind == "model" else None)
                row = rows.setdefault(
                    key,
                    {
                        "m": key[0],
                        "c": c,
                        "model": key[2],
                        "s": 0,
                        "n": 0,
                        "q": 0,
                        "u": 0,
                        "i": 0,
                        "r": 0,
                        "o": 0,
                    },
                )
                row["s"] += 1
                row["n"] += kind == "model"
                row["q"] += kind == "quota"
                row["u"] += kind == "user"
                row["i"] += i
                row["r"] += r
                row["o"] += o
                new += 1
        store.append_jsonl(
            d / "agents.jsonl", sorted(rows.values(), key=lambda r: r["m"])
        )
        return new

    def tokens(self, d, state):
        convs = store.read_json(d / "convs.json", {}) or {}
        book = store.read_json(d / "tokens.json", {}) or {}
        seen = state.setdefault("token_mtime", {})
        new = 0
        for c in convs:
            mt = agy.db_mtime(self.home, c)
            if mt is None or seen.get(c) == mt:
                continue
            try:
                book[c] = {
                    "source": "db",
                    "models": agy.decode_tokens(
                        self.home / "conversations" / f"{c}.db", c
                    ),
                }
                new += 1
            except agy.TokenDecodeError as e:
                book[c] = {"source": "error", "error": str(e)[:200], "models": {}}
            seen[c] = mt
        if new:
            store.write_json(d / "tokens.json", book)
        if any(v.get("source") == "error" for v in book.values()):
            raise agy.TokenDecodeError(
                "some conversation DBs could not be decoded; using transcript counts"
            )
        return new

    def events(self, d, run, state):
        st = state.setdefault("events", {})
        rows = []
        for line in agy.read_new_lines(self.events_path, st):
            try:
                e = json.loads(line)
            except ValueError:
                continue
            if (
                isinstance(e, dict)
                and isinstance(e.get("t"), (int, float))
                and e["t"] >= run["start"] - 300
            ):
                rows.append(e)
        st.pop("reset", None)
        store.append_jsonl(d / "events.jsonl", rows)
        return len(rows)

    def feeds(self, d):
        new = 0
        for src, name in (
            (self.ux_path, "ux.jsonl"),
            (self.deploy_path, "deploy.jsonl"),
        ):
            try:
                if src.exists() and (
                    not (d / name).exists()
                    or src.stat().st_size != (d / name).stat().st_size
                ):
                    shutil.copyfile(src, d / name)
                    new += 1
            except OSError:
                pass
        return new

    def github(self, d, state):
        cache = state.setdefault("github", {})
        issues = {
            i["number"]: i for i in store.read_json(d / "github/issues.json", []) or []
        }
        changed = github.poll_issues(self.slug, cache, issues)
        if changed:
            store.write_json(
                d / "github/issues.json",
                sorted(issues.values(), key=lambda i: i["number"]),
            )
        known = set(cache.get("event_ids", []))
        new = github.poll_events(self.slug, cache, known)
        if new:
            store.append_jsonl(d / "github/events.jsonl", new)
            cache["event_ids"] = sorted(known | {e["id"] for e in new})[-5000:]
        return changed + len(new)

    def git(self, d, run):
        """First-parent commits on main since the run start, from a private bare mirror of the
        remote (never fetches in the user's working copy, where agents fetch too)."""

        def git(*args, timeout=120):
            r = subprocess.run(["git", *args], capture_output=True, text=True, timeout=timeout)
            if r.returncode:
                raise RuntimeError(f"git {args[1] if args[0].startswith('--') else args[0]}: {r.stderr.strip()[:200]}")
            return r.stdout

        mirror = store.CACHE / self.key / "mirror.git"
        if self.origin:
            if not (mirror / "HEAD").exists():
                git("clone", "-q", "--bare", "--filter=blob:none", self.origin, str(mirror), timeout=300)
            # --git-dir, not -C: safe.bareRepository=explicit refuses a bare repository found by -C
            git(f"--git-dir={mirror}", "fetch", "-q", "--filter=blob:none", "origin", "+refs/heads/main:refs/heads/main")
            where = [f"--git-dir={mirror}"]
        else:
            where = ["-C", str(self.repo_dir)]
        out = git(*where, "log", "--first-parent", "--reverse", f"--since=@{int(run['start']) - 60}",
                  "--format=%h%x1f%ct%x1f%B%x1e", "main", timeout=60)
        rows = []
        for rec in out.split("\x1e"):
            parts = rec.strip("\n").split("\x1f")
            if len(parts) < 3:
                continue
            sha, ct, body = parts
            fixes = sorted({int(x) for x in FIXES.findall(body)})
            rows.append(
                {
                    "sha": sha,
                    "t": int(ct),
                    "fixes": fixes,
                    "subject": body.split("\n", 1)[0][:120],
                }
            )
        rows.sort(key=lambda x: x["t"])
        old = store.read_jsonl(d / "landings.jsonl")
        if rows != old:
            p = d / "landings.jsonl"
            p.write_text("".join(json.dumps(x) + "\n" for x in rows))
            return len(rows) - len(old)
        return 0
