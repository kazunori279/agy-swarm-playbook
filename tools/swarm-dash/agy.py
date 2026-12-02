"""Readers for agy's local files. Everything format-specific about agy lives here.

Layout under the agy home (default ~/.gemini/antigravity-cli):

  brain/<conversation>/.system_generated/
    swarm/{board.jsonl, members.json, swarm.json, plan.json}   the coordinator's swarm
    logs/transcript.jsonl                                       one JSON step per line
    subagents/<child>.json                                      children it added (workers)
    tasks/*.log                                                 background tasks (run_workflow)
  conversations/<conversation>.db                               sqlite, per-call token usage

board.jsonl and members.json are plain JSON. The token DBs hold undocumented protobuf
blobs; decode_tokens() reads the few fields it needs and raises TokenDecodeError when the
layout does not look as expected, so callers can fall back to transcript counts.
"""

import datetime
import json
import pathlib
import re
import sqlite3

UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
WORKFLOW_AGENT = re.compile(r"\[agent:[^\]]*\][^\n(]*\((" + UUID.pattern + r")\)")
QUOTA = re.compile(r"RESOURCE_EXHAUSTED|TPM quota exhausted|No spare capacity|\b429\b")
MEMBER_FIELDS = (
    "conversation_id",
    "role",
    "phase",
    "killed",
    "model",
    "wait_since",
    "last_read_seq",
    "wake_mode",
)


def resolve_home(path=None):
    """The antigravity-cli directory, given it, a HOME that contains it, or nothing."""
    p = pathlib.Path(path or "~/.gemini/antigravity-cli").expanduser()
    for cand in (p, p / ".gemini/antigravity-cli", p / "antigravity-cli"):
        if (cand / "brain").is_dir() or (cand / "conversations").is_dir():
            return cand.resolve()
    return p.resolve()


def sg(home, cid):
    return pathlib.Path(home) / "brain" / cid / ".system_generated"


def parse_time(s):
    """Board times are 'YYYY-MM-DD HH:MM:SS' in UTC; transcripts use ISO 8601 with Z."""
    if not s:
        return None
    try:
        d = datetime.datetime.fromisoformat(
            str(s).replace("Z", "+00:00").replace(" ", "T")
        )
    except ValueError:
        return None
    if d.tzinfo is None:
        d = d.replace(tzinfo=datetime.timezone.utc)
    return d.timestamp()


def read_json(path, default=None):
    try:
        return json.loads(pathlib.Path(path).read_text())
    except (OSError, ValueError):
        return default


def read_new_lines(path, state):
    """Complete lines appended to `path` since state['offset']; restarts if the file shrank.
    A line still being written waits for the next call."""
    try:
        size = pathlib.Path(path).stat().st_size
    except OSError:
        return []
    off = state.get("offset", 0)
    if size < off:
        off = 0
        state["reset"] = True
    if size == off:
        return []
    with open(path, "rb") as f:
        f.seek(off)
        data = f.read(size - off)
    end = data.rfind(b"\n") + 1
    state["offset"] = off + end
    return [x for x in data[:end].splitlines() if x.strip()]


def find_swarms(home):
    """Every conversation in the home that coordinates a swarm, newest board first."""
    out = []
    for board in pathlib.Path(home).glob("brain/*/.system_generated/swarm/board.jsonl"):
        cid = board.parents[2].name
        meta = read_json(board.with_name("swarm.json"), {}) or {}
        try:
            mtime = board.stat().st_mtime
        except OSError:
            continue
        out.append(
            {
                "conversation_id": cid,
                "mtime": mtime,
                "created": parse_time(meta.get("created_at")),
            }
        )
    return sorted(out, key=lambda s: -s["mtime"])


def workspaces(home, cid):
    """Workspace paths named in a conversation DB's metadata blob ('' list if unreadable)."""
    db = pathlib.Path(home) / "conversations" / f"{cid}.db"
    if not db.exists():
        return []
    try:
        con = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=2)
        try:
            row = con.execute("select data from trajectory_metadata_blob").fetchone()
        finally:
            con.close()
    except sqlite3.Error:
        return []
    blob = (row or [b""])[0] or b""
    return sorted(
        {
            m.decode(errors="replace").rstrip("/")
            for m in re.findall(
                rb"file://(/[\x21-\x7e]+?)(?=[\x00-\x20\x7f-\xff\"]|$)", blob
            )
        }
    )


def discover(home, repo_dir=None):
    """The coordinator conversation for this repository: the newest swarm whose DB names the
    repository as a workspace, else the newest swarm in the home, else None."""
    swarms = find_swarms(home)
    if repo_dir:
        want = str(pathlib.Path(repo_dir).resolve())
        for s in swarms:
            if any(
                w == want or w.startswith(want + "/")
                for w in workspaces(home, s["conversation_id"])
            ):
                return s["conversation_id"]
    return swarms[0]["conversation_id"] if swarms else None


def board_post(line):
    """A board.jsonl row reduced to what the dashboard uses, with epoch time `t`."""
    try:
        p = json.loads(line)
    except ValueError:
        return None
    if not isinstance(p, dict) or "seq" not in p:
        return None
    return {
        "seq": p.get("seq"),
        "t": parse_time(p.get("time")),
        "agent": p.get("agent") or "?",
        "kind": p.get("kind"),
        "text": str(p.get("text") or ""),
    }


def members(home, cid):
    """members.json reduced to the fields the dashboard uses ({} when missing)."""
    d = read_json(sg(home, cid) / "swarm/members.json", {}) or {}
    out = {}
    for name, m in (d.get("members") or {}).items():
        if isinstance(m, dict):
            out[name] = {k: m.get(k) for k in MEMBER_FIELDS if k in m}
    return out


def plan(home, cid):
    """plan.json groups as [{name, workers}] (None when there is no plan)."""
    d = read_json(sg(home, cid) / "swarm/plan.json")
    if not isinstance(d, dict):
        return None
    groups = [
        {"name": str(g.get("name") or ""), "workers": list(g.get("workers") or [])}
        for g in d.get("groups") or []
        if isinstance(g, dict)
    ]
    return {"goal": str(d.get("goal") or "")[:300], "groups": groups}


def children(home, cid):
    """Conversations this one started: {child id: type}; swarm workers are 'worker',
    run_workflow agents (named in task logs) 'workflow'."""
    out = {}
    base = sg(home, cid)
    for f in base.glob("subagents/*.json"):
        d = read_json(f, {}) or {}
        out[f.stem] = (
            (d.get("subagentDescriptor") or {}).get("typeName")
        ) or "subagent"
    for f in base.glob("tasks/*.log"):
        try:
            text = f.read_text(errors="replace")
        except OSError:
            continue
        for child in WORKFLOW_AGENT.findall(text):
            out.setdefault(child, "workflow")
    return out


_TYPE = re.compile(rb'"type":\s*"(\w+)"')
_CREATED = re.compile(rb'"created_at":\s*"([^"]+)"')
_MODEL = re.compile(rb'"model":\s*"([^"]+)"')
_TOK = {k: re.compile(rb'"' + k.encode() + rb'":\s*"?(\d+)') for k in
        ("input_tokens", "cache_read_tokens", "output_tokens")}
_QUOTA_B = re.compile(QUOTA.pattern.encode())


def step(line):
    """A transcript step reduced to (t, kind, model, input, cache_read, output), or None.
    kind: 'model' (a model response), 'quota' (a quota error), 'user' (a user turn), 'other'.
    Steps can be large (tool output), so the top-level fields are read with regexes: they
    come before any nested content, and quotes inside nested strings are escaped."""
    if isinstance(line, str):
        line = line.encode()
    ty, ca = _TYPE.search(line), _CREATED.search(line)
    if not ty or not ca:
        return None
    t = parse_time(ca.group(1).decode())
    if t is None:
        return None
    ty = ty.group(1)
    if ty == b"PLANNER_RESPONSE":
        m = _MODEL.search(line)
        tok = [int(x.group(1)) if (x := r.search(line)) else 0 for r in _TOK.values()]
        return (t, "model", m.group(1).decode() if m else None, *tok)
    if ty == b"ERROR_MESSAGE" and _QUOTA_B.search(line):
        return (t, "quota", None, 0, 0, 0)
    if ty == b"USER_INPUT":
        return (t, "user", None, 0, 0, 0)
    return (t, "other", None, 0, 0, 0)


# --- token DBs -------------------------------------------------------------------------
# gen_metadata.data is one protobuf per model call. Fields used (agy 1.x):
#   1.4.2 input tokens (uncached), 1.4.5 cache-read tokens, 1.4.3 output, 1.4.9 thinking,
#   1.19 model name, 1.20 key/value pairs (cascade_id = the conversation the call belongs to).


class TokenDecodeError(Exception):
    pass


def _varint(b, i):
    r = s = 0
    while True:
        x = b[i]
        i += 1
        r |= (x & 0x7F) << s
        s += 7
        if x < 0x80:
            return r, i


def pb_decode(b, depth=0):
    """Schema-less protobuf decode into [(field, value)]; None if `b` is not a message."""
    i, out = 0, []
    try:
        while i < len(b):
            key, i = _varint(b, i)
            field, wire = key >> 3, key & 7
            if field == 0:
                return None
            if wire == 0:
                v, i = _varint(b, i)
            elif wire == 1:
                v, i = int.from_bytes(b[i : i + 8], "little"), i + 8
            elif wire == 5:
                v, i = int.from_bytes(b[i : i + 4], "little"), i + 4
            elif wire == 2:
                n, i = _varint(b, i)
                raw = b[i : i + n]
                i += n
                v = (pb_decode(raw, depth + 1) if depth < 8 and n else None) or raw
            else:
                return None
            out.append((field, v))
        return out if i == len(b) else None
    except (IndexError, ValueError):
        return None


def _get(msg, *path):
    for f in path:
        if not isinstance(msg, list):
            return None
        msg = next((v for k, v in msg if k == f), None)
    return msg


def decode_tokens(db, cid=None):
    """Per-model totals of one conversation DB: {model: {calls, input, cache_read, output,
    thinking}}. Calls of another conversation (a forked copy) are skipped."""
    try:
        con = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=2)
        try:
            rows = con.execute("select data from gen_metadata order by idx").fetchall()
        finally:
            con.close()
    except sqlite3.Error as e:
        raise TokenDecodeError(f"sqlite: {e}") from e
    out, bad = {}, 0
    for (blob,) in rows:
        root = _get(pb_decode(blob or b"") or [], 1)
        if not isinstance(root, list):
            bad += 1
            continue
        usage = _get(root, 4)
        kv = {}
        for k, v in root:
            if k == 20 and isinstance(v, list):
                a, b = _get(v, 1), _get(v, 2)
                if isinstance(a, bytes) and isinstance(b, bytes):
                    kv[a.decode(errors="replace")] = b.decode(errors="replace")
        if cid and kv.get("cascade_id") and kv["cascade_id"] != cid:
            continue
        model = _get(root, 19)
        model = (
            model.decode(errors="replace") if isinstance(model, bytes) else "unknown"
        )
        m = out.setdefault(
            model, {"calls": 0, "input": 0, "cache_read": 0, "output": 0, "thinking": 0}
        )
        m["calls"] += 1
        for name, f in (
            ("input", 2),
            ("output", 3),
            ("cache_read", 5),
            ("thinking", 9),
        ):
            v = _get(usage, f) if isinstance(usage, list) else None
            m[name] += v if isinstance(v, int) else 0
    if rows and bad == len(rows):
        raise TokenDecodeError(
            "no gen_metadata row decoded: the DB layout may have changed"
        )
    return out


def db_mtime(home, cid):
    db = pathlib.Path(home) / "conversations" / f"{cid}.db"
    t = None
    for p in (db, db.with_name(db.name + "-wal")):
        try:
            t = max(t or 0, p.stat().st_mtime)
        except OSError:
            pass
    return t
