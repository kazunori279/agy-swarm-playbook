"""A synthetic run store for `serve --demo` and `report --demo`: a three-hour swarm made up
from a fixed seed (no real data). It exercises every panel: ramp-up, claim races, reviews
with points, conflicts, a re-check failure, retirement, sweeps, a reopen, UX audits,
deploys, quota errors, and a few open alerts at the end.
"""

import datetime
import json
import pathlib
import random

import store

TITLES = [
    "Show the greeting",
    "Read the name argument",
    "Japanese greeting",
    "Spanish greeting",
    "French greeting",
    "List languages",
    "Unknown language error",
    "Shout option",
    "Config file",
    "Color output",
    "Quiet flag",
    "Version flag",
    "Help text",
    "Time of day greeting",
    "Plural names",
    "Unicode names",
    "Exit codes",
    "Logging",
    "German greeting",
    "Italian greeting",
    "Batch mode",
    "JSON output",
    "Man page",
    "Shell completion",
]


def _iso(t):
    return datetime.datetime.fromtimestamp(t, datetime.timezone.utc).strftime(
        "%Y-%m-%dT%H:%M:%SZ"
    )


def generate(out_dir, end=None, hours=3.0, seed=7):
    rng = random.Random(seed)
    out = pathlib.Path(out_dir)
    (out / "github").mkdir(parents=True, exist_ok=True)
    end = int(end) // 60 * 60
    t0 = end - int(hours * 3600)
    minutes = int(hours * 60)
    conv = {}

    def cid(name):
        if name not in conv:
            conv[name] = "%08x-%04x-4%03x-8%03x-%012x" % tuple(
                rng.getrandbits(b) for b in (32, 16, 12, 12, 48)
            )
        return conv[name]

    issues = {}
    for n, title in enumerate(TITLES, 1):
        blocked = (
            [1] if 2 <= n <= 8 else ([n - 6] if n > 12 and rng.random() < 0.4 else [])
        )
        issues[n] = {
            "number": n,
            "title": title,
            "state": "open",
            "created_at": _iso(t0 - 900),
            "closed_at": None,
            "updated_at": _iso(t0 - 900),
            "user": "demo",
            "labels": ["P0" if n == 1 else "P1" if n <= 10 else "P2"],
            "blocked_by": blocked,
            "found_by": None,
        }
    posts, events, gh, landings, agents, members_log, ux, deploys, samples = (
        [],
        [],
        [],
        [],
        [],
        [],
        [],
        [],
        [],
    )
    seq = [0]

    def post(t, agent, text, kind=None):
        seq[0] += 1
        posts.append(
            {"seq": seq[0], "t": t, "agent": agent, "kind": kind, "text": text}
        )

    def ev(t, kind, issue, worker, **x):
        events.append({"t": t, "kind": kind, "issue": issue, "worker": worker, **x})

    gid = [1000]

    def ghe(t, event, n, label=None):
        gid[0] += 1
        gh.append(
            {
                "id": gid[0],
                "event": event,
                "created_at": _iso(t),
                "issue": n,
                "label": label,
                "actor": "demo",
                "is_pr": False,
            }
        )

    members = {
        "coordinator": {"role": "coordinator", "added": t0, "killed": None},
        "reviewer": {"role": "worker", "added": t0 + 60, "killed": None},
    }
    workers = {}  # name -> state dict
    next_dev = [1]
    lock_free_at = [t0]
    active = {}  # (minute, name) -> model steps
    quota = {}

    def ready_list(now):
        closed = {n for n, i in issues.items() if i["state"] == "closed"}
        return [
            n
            for n, i in sorted(
                issues.items(),
                key=lambda kv: (kv[1]["labels"][0] if kv[1]["labels"] else "P9", kv[0]),
            )
            if i["state"] == "open"
            and not any(l.startswith("claimed:") for l in i["labels"])
            and not set(i["blocked_by"]) - closed
        ]

    def claim(name, n, t):
        issues[n]["labels"].append(f"claimed:{name}")
        ghe(t, "labeled", n, f"claimed:{name}")
        ev(t, "claim_won", n, name, claimed_for=name)
        w = workers[name]
        w.update(
            issue=n,
            phase="work",
            until=t + rng.randint(12, 30) * 60,
            landed=w.get("landed", 0),
        )

    def add_worker(t):
        name = f"dev-{next_dev[0]}"
        next_dev[0] += 1
        members[name] = {"role": "worker", "added": t, "killed": None}
        workers[name] = {"phase": "idle", "landed": 0, "issue": None}
        members_log.append(
            {
                "t": t,
                "name": name,
                "role": "worker",
                "phase": "RUNNING",
                "killed": False,
                "conversation_id": cid(name),
            }
        )
        r = ready_list(t)
        if r:
            claim(name, r[0], t)
        post(
            t,
            "coordinator",
            f"@{name} You are `{name}`, an issue worker. Read AGENTS.md first."
            + (f" Your first issue is #{r[0]}." if r else ""),
            "brief",
        )
        return name

    post(
        t0 + 5,
        "coordinator",
        "@reviewer You are `reviewer`. Review each [review] post against the spec.",
        "brief",
    )
    members_log += [
        {
            "t": t0,
            "name": "coordinator",
            "role": "coordinator",
            "phase": "RUNNING",
            "killed": False,
            "conversation_id": cid("coordinator"),
        },
        {
            "t": t0 + 60,
            "name": "reviewer",
            "role": "worker",
            "phase": "RUNNING",
            "killed": False,
            "conversation_id": cid("reviewer"),
        },
    ]
    review_q = []
    sweep_at = [t0 + 55 * 60, t0 + 140 * 60]
    sweep_live = []
    next_issue = [len(TITLES) + 1]
    for m in range(minutes):
        t = t0 + m * 60
        # The coordinator ramps up: 6 at the start, +3 every 10 minutes while work is ready.
        if m in (1, 11, 21, 31) or (
            m % 10 == 1
            and len(ready_list(t))
            > sum(1 for x, w in workers.items() if w["phase"] == "idle" and not members[x]["killed"])
        ):
            for _ in range(6 if m == 1 else 3):
                if len(
                    [w for w in members.values() if not w["killed"]]
                ) < 14 and ready_list(t):
                    add_worker(t + rng.randint(0, 40))
        if 10 <= m <= 20 and rng.random() < 0.5:
            quota[m] = quota.get(m, 0) + rng.randint(1, 3)
        active[(m, "coordinator")] = 1 if (m % 3 == 0 or rng.random() < 0.3) else 0
        for name, w in list(workers.items()):
            if members[name]["killed"]:
                continue
            n = w.get("issue")
            if w["phase"] == "work":
                active[(m, name)] = rng.randint(1, 3)
                if t >= w["until"]:
                    post(t, name, f"@reviewer [review] #{n} issue-{n}")
                    review_q.append((t + rng.randint(2, 7) * 60, name, n))
                    w["phase"] = "review"
            elif w["phase"] == "fix":
                active[(m, name)] = 1
                if t >= w["until"]:
                    post(t, name, f"@reviewer [review] #{n} issue-{n}")
                    review_q.append((t + rng.randint(2, 5) * 60, name, n))
                    w["phase"] = "review"
            elif w["phase"] == "land":
                active[(m, name)] = 1
                if t >= w["until"]:
                    if rng.random() < 0.22 and not w.get("conflicted"):
                        ev(
                            t,
                            "conflict",
                            n,
                            name,
                            stage=rng.choice(["before_check", "in_lock"]),
                        )
                        w.update(conflicted=True, until=t + 4 * 60)
                        ev(t + 4 * 60, "land_start", n, name, fast=True)
                        continue
                    asked = t
                    lin = max(asked, lock_free_at[0]) + rng.randint(1, 20)
                    held = rng.randint(8, 45)
                    lock_free_at[0] = lin + held
                    ev(lin, "lock_in", n, name, wait_s=lin - asked)
                    ev(lin + held, "lock_out", n, name, held_s=held)
                    sha = "%07x" % rng.getrandbits(28)
                    ev(lin + held, "landed", n, name, sha=sha, wait_s=lin - asked)
                    landings.append(
                        {
                            "sha": sha,
                            "t": lin + held,
                            "fixes": [n],
                            "subject": f"{issues[n]['title']} (Fixes #{n})",
                        }
                    )
                    if rng.random() < 0.05:
                        ev(lin + held + 120, "recheck_failed", n, name, sha=sha)
                    deploys.append(
                        {"t": lin + held + 90, "sha": sha, "ok": rng.random() > 0.06}
                    )
                    issues[n].update(
                        state="closed",
                        closed_at=_iso(lin + held + 5),
                        updated_at=_iso(lin + held + 5),
                    )
                    ghe(lin + held + 5, "closed", n)
                    post(
                        lin + held + 30,
                        name,
                        f"@coordinator [merged] #{n} {issues[n]['title'].lower()}",
                    )
                    w["landed"] += 1
                    w.update(phase="idle", issue=None, conflicted=False)
                    if w["landed"] >= 5:
                        post(lin + held + 40, name, "@coordinator [retire]")
                        members[name]["killed"] = lin + held + 120
                        members_log.append(
                            {
                                "t": lin + held + 120,
                                "name": name,
                                "role": "worker",
                                "phase": "KILLED",
                                "killed": True,
                                "conversation_id": cid(name),
                            }
                        )
                        continue
            if w["phase"] == "idle" and not members[name]["killed"]:
                r = ready_list(t)
                if r:
                    if rng.random() < 0.12 and len(r) > 0:
                        other = rng.choice([x for x in workers if x != name])
                        ev(t, "claim_lost", r[0], other, claimed_for=other, holder=name)
                        ghe(t, "labeled", r[0], f"claimed:{other}")
                        ghe(t + 3, "unlabeled", r[0], f"claimed:{other}")
                    claim(name, r[0], t)
                elif not w.get("idle_posted") and m > 30:
                    post(t, name, "@coordinator [idle]")
                    w["idle_posted"] = True
                    if m < minutes - 25:
                        members[name]["killed"] = t + 180
                        members_log.append(
                            {
                                "t": t + 180,
                                "name": name,
                                "role": "worker",
                                "phase": "KILLED",
                                "killed": True,
                                "conversation_id": cid(name),
                            }
                        )
        for item in [x for x in review_q if x[0] <= t]:
            review_q.remove(item)
            _, name, n = item
            active[(m, "reviewer")] = 2
            if rng.random() < 0.2 and not workers[name].get("pointed"):
                post(
                    t,
                    "reviewer",
                    f"@{name} [reviewed] #{n} src/hello/cli.py:{rng.randint(10, 90)} add a test for the empty name",
                )
                workers[name].update(
                    phase="fix", until=t + rng.randint(4, 9) * 60, pointed=True
                )
            else:
                post(t, "reviewer", f"@{name} [reviewed] #{n} approve")
                workers[name].update(
                    phase="land", until=t + rng.randint(2, 5) * 60, pointed=False
                )
                ev(t + 30, "land_start", n, name, fast=False)
        # Sweeps.
        for s in list(sweep_at):
            if t >= s:
                sweep_at.remove(s)
                ev(
                    t,
                    "sweep_start",
                    None,
                    "main",
                    agents=3,
                    ready=len(ready_list(t)),
                    seeds_open=sum(1 for i in issues.values() if i["state"] == "open"),
                )
                tag = "sweep-%s" % datetime.datetime.fromtimestamp(
                    t, datetime.timezone.utc
                ).strftime("%H%M")
                sweep_live.append(
                    {"t": t, "tag": tag, "convs": [cid(f"{tag}-{k}") for k in range(3)]}
                )
        for sw in list(sweep_live):
            for c in sw["convs"]:
                agents.append(
                    {
                        "m": t // 60,
                        "c": c,
                        "model": "gemini-4-argon-high",
                        "s": 2,
                        "n": 1,
                        "q": 0,
                        "u": 0,
                        "i": 700,
                        "r": 3000,
                        "o": 120,
                    }
                )
            if t - sw["t"] >= 25 * 60:
                sweep_live.remove(sw)
                filed = []
                for k in range(rng.randint(2, 4)):
                    n = next_issue[0]
                    next_issue[0] += 1
                    lab = "regression" if k == 0 and rng.random() < 0.4 else "ux-found"
                    issues[n] = {
                        "number": n,
                        "title": f"Sweep finding {n}",
                        "state": "open",
                        "created_at": _iso(t),
                        "closed_at": None,
                        "updated_at": _iso(t),
                        "user": "demo",
                        "labels": ["P1" if lab == "regression" else "P2", lab],
                        "blocked_by": [],
                        "found_by": f"{sw['tag']}-{k + 1}",
                    }
                    filed.append(n)
                ev(t, "sweep_filed", None, "main", issues=filed, minutes=25)
                post(
                    t + 20,
                    "coordinator",
                    f"Sweep filed {', '.join('#%d' % x for x in filed)}; adding workers",
                )
        if m == 150:
            closed = [n for n, i in issues.items() if i["state"] == "closed"]
            if closed:
                n = closed[2]
                issues[n].update(state="open", closed_at=None)
                ghe(t, "reopened", n)
        # Health samples, one per minute.
        alive = [
            x for x, v in members.items() if v["killed"] is None or v["killed"] > t
        ]
        samples.append(
            {
                "t": t,
                "workers_active": sum(1 for x in alive if active.get((m, x))),
                "workers_waiting": sum(
                    1 for x in alive if not active.get((m, x)) and x != "coordinator"
                ),
                "workers_killed": sum(
                    1 for v in members.values() if v["killed"] and v["killed"] <= t
                ),
                "ready": len(ready_list(t)),
                "closed": sum(1 for i in issues.values() if i["state"] == "closed"),
                "quota_10m": sum(v for k, v in quota.items() if m - 10 < k <= m),
            }
        )
        if m % 30 == 29:
            done = sum(1 for i in issues.values() if i["state"] == "closed")
            ux.append(
                {
                    "t": t,
                    "sha": landings[-1]["sha"] if landings else None,
                    "score": round(min(92, 52 + done * 1.4 + rng.uniform(-3, 3)), 1),
                }
            )
    # Leave a few things open for the alerts: a claim with no review for 55 minutes, and an
    # approval 40 minutes ago with no [merged] post.
    live_workers = [x for x in workers if not members[x]["killed"]]
    open_ = []
    for title, label in (("Owner request: say goodbye too", "owner-request"), ("Shout keeps accents", "P2")):
        n = next_issue[0]
        next_issue[0] += 1
        issues[n] = {"number": n, "title": title, "state": "open", "created_at": _iso(end - 80 * 60),
                     "closed_at": None, "updated_at": _iso(end - 80 * 60), "user": "demo",
                     "labels": [label], "blocked_by": [], "found_by": None}
        open_.append(n)
    if live_workers:
        w = live_workers[0]
        n = open_[0]
        issues[n]["labels"].append(f"claimed:{w}")
        ghe(end - 55 * 60, "labeled", n, f"claimed:{w}")
        ev(end - 55 * 60, "claim_won", n, w, claimed_for=w)
        n2 = open_[1]
        w2 = live_workers[-1]
        issues[n2]["labels"].append(f"claimed:{w2}")
        ghe(end - 70 * 60, "labeled", n2, f"claimed:{w2}")
        post(end - 50 * 60, w2, f"@reviewer [review] #{n2} issue-{n2}")
        post(end - 40 * 60, "reviewer", f"@{w2} [reviewed] #{n2} approve")
    # Write the store.
    for (m, name), n in active.items():
        if n:
            agents.append(
                {
                    "m": t0 // 60 + m,
                    "c": cid(name),
                    "model": "gemini-4-argon-high",
                    "s": n + 1,
                    "n": n,
                    "q": 0,
                    "u": 1 if (name == "coordinator" and m == 0) else 0,
                    "i": 900 * n,
                    "r": 6000 * n,
                    "o": 160 * n,
                }
            )
    for m, q in quota.items():
        agents.append(
            {
                "m": t0 // 60 + m,
                "c": cid("coordinator"),
                "model": None,
                "s": q,
                "n": 0,
                "q": q,
                "u": 0,
                "i": 0,
                "r": 0,
                "o": 0,
            }
        )
    agents.sort(key=lambda r: r["m"])
    convs = {
        cid(n): {"name": n, "type": "coordinator" if n == "coordinator" else "worker"}
        for n in members
    }
    for r in agents:
        convs.setdefault(r["c"], {"name": None, "type": "workflow"})
    mem = {
        n: {
            "conversation_id": cid(n),
            "role": v["role"],
            "phase": "KILLED" if v["killed"] else "RUNNING",
            "killed": bool(v["killed"]),
            "model": "gemini-4-argon-high",
        }
        for n, v in members.items()
    }
    live = [n for n, v in members.items() if not v["killed"] and n.startswith("dev-")]
    plan = {
        "goal": "Finish the demo backlog",
        "groups": [
            {"name": "Issue workers", "workers": live[: max(1, len(live) // 2)]},
            {"name": "Second wave", "workers": live[max(1, len(live) // 2) :]},
            {"name": "Review", "workers": ["reviewer"]},
        ],
    }
    store.write_json(
        out / "run.json",
        {
            "id": "demo",
            "title": "hello-swarm (demo data)",
            "conversation": cid("coordinator"),
            "start": t0,
            "repo": "(demo)",
            "slug": None,
            "demo": True,
            "last_collect": end,
            "last_new_data": end,
            "sources": {
                k: {"ok": True, "last_read": end, "last_new": end}
                for k in (
                    "board",
                    "members",
                    "transcripts",
                    "tokens",
                    "events",
                    "github",
                    "git",
                    "feeds",
                )
            },
        },
    )
    store.write_json(out / "members.json", mem)
    store.write_json(out / "plan.json", plan)
    store.write_json(out / "convs.json", convs)
    store.write_json(
        out / "github/issues.json", sorted(issues.values(), key=lambda i: i["number"])
    )
    tokens = {}
    for r in agents:
        if r["n"]:
            m = tokens.setdefault(r["c"], {"source": "db", "models": {}})[
                "models"
            ].setdefault(
                r["model"],
                {"calls": 0, "input": 0, "cache_read": 0, "output": 0, "thinking": 0},
            )
            m["calls"] += r["n"]
            m["input"] += r["i"]
            m["cache_read"] += r["r"]
            m["output"] += r["o"]
            m["thinking"] += r["o"] // 3
    store.write_json(out / "tokens.json", tokens)
    posts.sort(key=lambda p: (p["t"], p["seq"]))  # agy numbers board posts in time order
    for k, p in enumerate(posts, 1):
        p["seq"] = k
    for name, rows in (
        ("board.jsonl", posts),
        ("events.jsonl", sorted(events, key=lambda e: e["t"])),
        ("github/events.jsonl", sorted(gh, key=lambda e: e["created_at"])),
        ("landings.jsonl", landings),
        ("agents.jsonl", agents),
        ("members_log.jsonl", sorted(members_log, key=lambda r: r["t"])),
        ("ux.jsonl", ux),
        ("deploy.jsonl", deploys),
        ("samples.jsonl", samples),
    ):
        p = out / name
        p.write_text("".join(json.dumps(r) + "\n" for r in rows))
    return out
