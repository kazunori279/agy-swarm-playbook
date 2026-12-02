"""Builders for synthetic agy homes and token DBs (no real agy data)."""

import json
import pathlib
import sqlite3


def varint(n):
    out = bytearray()
    while True:
        b = n & 0x7F
        n >>= 7
        out.append(b | (0x80 if n else 0))
        if not n:
            return bytes(out)


def field(num, value):
    """One protobuf field: int -> varint, bytes/str -> length-delimited."""
    if isinstance(value, int):
        return varint(num << 3) + varint(value)
    if isinstance(value, str):
        value = value.encode()
    return varint(num << 3 | 2) + varint(len(value)) + value


def gen_metadata(model, cid, inp, out, cache, think):
    usage = field(2, inp) + field(3, out) + field(5, cache) + field(9, think)
    kv = field(1, "cascade_id") + field(2, cid)
    return field(1, field(4, usage) + field(19, model) + field(20, kv))


def token_db(path, cid, calls, workspace="/tmp/example-repo"):
    """A conversation DB with the tables agy uses; `calls` = [(model, in, out, cache, think, cascade)]."""
    con = sqlite3.connect(path)
    con.execute(
        "create table gen_metadata (idx integer primary key, data blob, size integer)"
    )
    con.execute(
        "create table trajectory_metadata_blob (id text primary key, data blob)"
    )
    for i, (model, a, b, c, d, cas) in enumerate(calls):
        con.execute(
            "insert into gen_metadata values (?, ?, 0)",
            (i, gen_metadata(model, cas or cid, a, b, c, d)),
        )
    con.execute(
        "insert into trajectory_metadata_blob values ('main', ?)",
        (field(3, field(1, f"file://{workspace}")) + b"\x10\x01",),
    )
    con.commit()
    con.close()


def step(i, t, typ, **kw):
    return json.dumps(
        {
            "step_index": i,
            "source": "MODEL",
            "type": typ,
            "status": "DONE",
            "created_at": t,
            **kw,
        }
    )


def agy_home(
    root,
    coord="c0000000-0000-4000-8000-00000000000a",
    worker="c0000000-0000-4000-8000-00000000000b",
    repo="/tmp/example-repo",
):
    """A minimal agy home with one swarm: coordinator + one worker, two board posts."""
    root = pathlib.Path(root)
    sg = root / "brain" / coord / ".system_generated"
    (sg / "swarm").mkdir(parents=True)
    (sg / "logs").mkdir(parents=True)
    (sg / "subagents").mkdir(parents=True)
    (sg / "tasks").mkdir(parents=True)
    (sg / "swarm/swarm.json").write_text(
        json.dumps(
            {"version": 1, "swarm_id": coord, "created_at": "2027-01-15T08:00:00Z"}
        )
    )
    (sg / "swarm/board.jsonl").write_text(
        json.dumps(
            {
                "seq": 1,
                "agent": "coordinator",
                "kind": "brief",
                "text": "@dev-1 You are `dev-1`.",
                "time": "2027-01-15 08:00:10",
                "request_id": "r1",
            }
        )
        + "\n"
        + json.dumps(
            {
                "seq": 2,
                "agent": "dev-1",
                "text": "@reviewer [review] #1 issue-1",
                "time": "2027-01-15 08:05:00",
                "request_id": "r2",
            }
        )
        + "\n"
    )
    (sg / "swarm/members.json").write_text(
        json.dumps(
            {
                "title": "Example swarm",
                "members": {
                    "coordinator": {
                        "conversation_id": coord,
                        "role": "coordinator",
                        "phase": "RUNNING",
                        "killed": False,
                        "model": "gemini-4-argon-high",
                        "workspace": "/secret/path",
                    },
                    "dev-1": {
                        "conversation_id": worker,
                        "role": "worker",
                        "phase": "RUNNING",
                        "killed": False,
                        "model": "gemini-4-argon-high",
                    },
                },
            }
        )
    )
    (sg / "swarm/plan.json").write_text(
        json.dumps(
            {
                "goal": "g",
                "groups": [{"name": "Workers", "ReadMe": "x", "workers": ["dev-1"]}],
            }
        )
    )
    (sg / f"subagents/{worker}.json").write_text(
        json.dumps(
            {
                "conversationId": worker,
                "subagentDescriptor": {
                    "typeName": "worker",
                    "role": "Swarm Worker (dev-1)",
                },
            }
        )
    )
    (sg / "tasks/task-1.log").write_text(
        "- [agent:self] UX: journey: done, turn 1 (c0000000-0000-4000-8000-00000000000c): {}\n"
    )
    (sg / "logs/transcript.jsonl").write_text(
        "\n".join(
            [
                step(
                    0,
                    "2027-01-15T08:00:00Z",
                    "USER_INPUT",
                    source="USER_EXPLICIT",
                    content="<USER_REQUEST>/swarm go",
                ),
                step(
                    1,
                    "2027-01-15T08:00:05Z",
                    "PLANNER_RESPONSE",
                    model="gemini-4-argon-high",
                    input_tokens="1000",
                    cache_read_tokens="5000",
                    output_tokens="100",
                ),
                step(2, "2027-01-15T08:00:06Z", "GENERIC", content="tool output"),
            ]
        )
        + "\n"
    )
    wsg = root / "brain" / worker / ".system_generated" / "logs"
    wsg.mkdir(parents=True)
    (wsg / "transcript.jsonl").write_text(
        "\n".join(
            [
                step(
                    0,
                    "2027-01-15T08:01:00Z",
                    "PLANNER_RESPONSE",
                    model="gemini-4-argon-high",
                    input_tokens=2000,
                    cache_read_tokens=0,
                    output_tokens=200,
                ),
                step(
                    1,
                    "2027-01-15T08:02:00Z",
                    "ERROR_MESSAGE",
                    source="SYSTEM",
                    error="API error (attempt 1): RESOURCE_EXHAUSTED (code 429): TPM quota exhausted.",
                ),
                step(
                    2,
                    "2027-01-15T08:03:00Z",
                    "ERROR_MESSAGE",
                    source="SYSTEM",
                    error="API error (attempt 1): stream idle timeout",
                ),
            ]
        )
        + "\n"
    )
    (root / "conversations").mkdir()
    token_db(
        root / "conversations" / f"{coord}.db",
        coord,
        [("gemini-4-argon-high", 1000, 100, 5000, 30, None)],
        repo,
    )
    token_db(
        root / "conversations" / f"{worker}.db",
        worker,
        [
            ("gemini-4-argon-high", 2000, 200, 0, 50, None),
            ("gemini-4-argon-high", 9999, 9999, 0, 0, coord),
        ],
        repo,
    )
    return root, coord, worker
