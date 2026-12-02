"""The run store: what the collector archived for one swarm run, on local disk.

  ~/.cache/agy-swarm/<repo-id>/            repo-id = first 12 hex of sha1(origin URL),
    events.jsonl                           the key land.sh uses; scripts append events here
    runs/<run-id>/
      run.json        run id, coordinator conversation, repository, start, last update
      board.jsonl     copy of the swarm board (survives agy deleting the conversation)
      members.json    latest members, reduced; members/<t>.json one snapshot per change
      members_log.jsonl  {t, name, role, phase, killed, conversation_id} when a member changes
      convs.json      conversation -> {name, type} (coordinator, worker, workflow)
      agents.jsonl    {m, c, model, n, q, u, i, r, o}: per minute and conversation, model
                      steps, quota errors, user turns and transcript tokens
      tokens.json     conversation -> {source, models: {model: {calls, input, cache_read,
                      output, thinking}}}, cumulative
      events.jsonl    the run's events copied from the shared event log
      github/issues.json, github/events.jsonl, github/cache.json (ETags)
      landings.jsonl  first-parent commits on main: {sha, t, fixes}
      samples.jsonl   one row per minute: what the health strip showed
      ux.jsonl, deploy.jsonl   optional feeds, copied
      state.json      collector offsets

load(path) reads it all into one dict, the input of metrics.state().
"""

import hashlib
import json
import os
import pathlib
import subprocess

CACHE = pathlib.Path(
    os.environ.get("SWARM_DASH_CACHE") or "~/.cache/agy-swarm"
).expanduser()


def repo_key(origin_url):
    return hashlib.sha1(origin_url.encode()).hexdigest()[:12]


def origin_url(repo_dir):
    r = subprocess.run(
        ["git", "-C", str(repo_dir), "remote", "get-url", "origin"],
        capture_output=True,
        text=True,
        timeout=10,
    )
    return r.stdout.strip() if r.returncode == 0 else ""


def runs_dir(key):
    return CACHE / key / "runs"


def read_jsonl(path):
    out = []
    try:
        with open(path, errors="replace") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    out.append(json.loads(line))
                except ValueError:
                    pass
    except OSError:
        pass
    return out


def read_json(path, default=None):
    try:
        return json.loads(pathlib.Path(path).read_text())
    except (OSError, ValueError):
        return default


def write_json(path, data):
    path = pathlib.Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data))
    tmp.replace(path)


def append_jsonl(path, rows):
    if not rows:
        return
    path = pathlib.Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a") as f:
        f.write("".join(json.dumps(r) + "\n" for r in rows))


def find_run(ref):
    """A run directory from a path, a run id or a unique prefix of one (any repository)."""
    p = pathlib.Path(ref).expanduser()
    if (p / "run.json").exists():
        return p
    hits = sorted(
        d
        for d in CACHE.glob("*/runs/*")
        if d.name.startswith(ref) and (d / "run.json").exists()
    )
    if len(hits) == 1:
        return hits[0]
    if not hits:
        raise SystemExit(f"no run matches {ref!r} under {CACHE}")
    raise SystemExit(
        f"{ref!r} matches several runs: " + ", ".join(h.name for h in hits)
    )


def list_runs():
    out = []
    for d in sorted(CACHE.glob("*/runs/*")):
        run = read_json(d / "run.json")
        if run:
            out.append((d, run))
    return out


def load(run_dir):
    d = pathlib.Path(run_dir)
    return {
        "dir": str(d),
        "run": read_json(d / "run.json", {}) or {},
        "posts": read_jsonl(d / "board.jsonl"),
        "members": read_json(d / "members.json", {}) or {},
        "members_log": read_jsonl(d / "members_log.jsonl"),
        "plan": read_json(d / "plan.json"),
        "convs": read_json(d / "convs.json", {}) or {},
        "agents": read_jsonl(d / "agents.jsonl"),
        "tokens": read_json(d / "tokens.json", {}) or {},
        "events": read_jsonl(d / "events.jsonl"),
        "issues": read_json(d / "github/issues.json", []) or [],
        "gh_events": read_jsonl(d / "github/events.jsonl"),
        "landings": read_jsonl(d / "landings.jsonl"),
        "samples": read_jsonl(d / "samples.jsonl"),
        "ux": read_jsonl(d / "ux.jsonl"),
        "deploys": read_jsonl(d / "deploy.jsonl"),
    }
