"""Metrics: pure functions from a loaded run store (store.load) to the page state.

state(S, ...) returns the JSON served at /api/state and embedded in reports. Nothing here
reads files or the clock (the caller passes `wall`), so every number can be tested on a
hand-written store. Definitions, where the blog's numbers came from a different rule, are
written next to the code and in tools/swarm-dash/README.md.
"""

import collections
import re

import health

VERSION = 1
TAG = re.compile(r"\[(\w+(?:-\w+)*)\]")
MENTION = re.compile(r"@([A-Za-z][\w.-]*)")
ISSUE = re.compile(r"#(\d+)")
BRANCH = re.compile(r"^issue-(\d+)$")
PALETTE = [
    "#9b7fd4",
    "#c86fb4",
    "#4fb0a5",
    "#d98a4e",
    "#7fb36a",
    "#6f8fcb",
    "#c9a0dc",
    "#d4706f",
    "#5fa8c9",
    "#b3b35a",
]
COORDINATOR_COLOR, REVIEWER_COLOR, SWEEP_COLOR = "#e0a63c", "#5fb3b3", "#8a8a8f"
KINDS = ("seed", "ux-found", "regression", "owner-request")
TERMINAL = ("landed", "conflict", "check_failed", "lock_wait_timeout", "lock_in")


def quantile(vals, q):
    """Nearest-rank quantile; None for no values."""
    v = sorted(x for x in vals if x is not None)
    return v[min(len(v) - 1, int(len(v) * q))] if v else None


def mean(vals):
    v = [x for x in vals if x is not None]
    return sum(v) / len(v) if v else None


def iso_t(s):
    """GitHub's '2026-11-26T10:51:52Z' to epoch seconds."""
    if not s:
        return None
    import datetime

    try:
        return datetime.datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def issue_kind(issue):
    labels = set(issue.get("labels") or [])
    for k in ("owner-request", "regression", "ux-found"):
        if k in labels:
            return k
    return "seed"


def role_of(name, ctype=None):
    if ctype == "coordinator" or name == "coordinator":
        return "coordinator"
    if ctype == "workflow":
        return "sweep"
    if name and name.startswith("reviewer"):
        return "reviewer"
    if ctype in ("worker", None) and name:
        return "worker"
    return "other"


# --- board ------------------------------------------------------------------------------


def signals(posts):
    """One row per tagged line of the board: {t, seq, agent, tag, issue, approve, to}.
    A post can hold several lines (a reviewer answering two workers at once)."""
    out = []
    for p in posts:
        if p.get("kind") == "brief":
            continue
        for line in (p.get("text") or "").splitlines():
            m = TAG.search(line)
            if not m:
                continue
            n = ISSUE.search(line[m.end() :])
            out.append(
                {
                    "t": p.get("t"),
                    "seq": p.get("seq"),
                    "agent": p.get("agent"),
                    "tag": m.group(1).lower(),
                    "issue": int(n.group(1)) if n else None,
                    "approve": bool(re.search(r"\bapprove", line[m.end() :], re.I)),
                    "to": MENTION.findall(line),
                }
            )
    return out


def first_tag(p):
    if p.get("kind") == "brief":
        return "brief"
    m = TAG.search(p.get("text") or "")
    return m.group(1).lower() if m else "-"


def review_state(sigs, until):
    """Per issue: review intervals, approvals not yet followed by [merged], merged times."""
    pending, approved, merged, intervals, approve_t = {}, {}, {}, [], {}
    for s in sorted(
        (s for s in sigs if s["t"] is not None and s["t"] <= until),
        key=lambda s: (s["t"], s["seq"]),
    ):
        n = s["issue"]
        if n is None:
            continue
        if s["tag"] == "review":
            pending.setdefault(n, s)
        elif s["tag"] == "reviewed":
            if n in pending:
                intervals.append((n, pending.pop(n)["t"], s["t"]))
            if s["approve"]:
                approved[n] = s["t"]
                approve_t.setdefault(n, s["t"])
        elif s["tag"] == "landed-red":
            approved.pop(n, None)  # on main, but the check after the push failed
        elif s["tag"] == "merged":
            merged.setdefault(n, s["t"])
            approved.pop(n, None)
            if n in pending:
                intervals.append((n, pending.pop(n)["t"], s["t"]))
    for n, s in pending.items():
        intervals.append((n, s["t"], None))
    return {
        "pending": pending,
        "approved": approved,
        "merged": merged,
        "intervals": intervals,
        "approve_t": approve_t,
    }


# --- the run ----------------------------------------------------------------------------


class Run:
    """Indexes over one loaded store, shared by the sections below."""

    def __init__(self, S, wall, cfg):
        self.S, self.cfg = S, cfg
        self.run = S.get("run") or {}
        self.posts = sorted(
            (p for p in S.get("posts", []) if p.get("t")), key=lambda p: p["seq"]
        )
        self.events = sorted(
            (e for e in S.get("events", []) if isinstance(e.get("t"), (int, float))),
            key=lambda e: e["t"],
        )
        self.issues = {i["number"]: i for i in S.get("issues", []) if "number" in i}
        self.gh_events = sorted(
            (
                dict(e, t=iso_t(e.get("created_at")))
                for e in S.get("gh_events", [])
                if not e.get("is_pr")
            ),
            key=lambda e: e["t"] or 0,
        )
        self.landings_git = sorted(S.get("landings", []), key=lambda x: x["t"])
        self.convs = S.get("convs", {})
        self.close_t = {}
        self.close_times = {}
        self.members_now = S.get("members", {})
        # Per-conversation activity from the transcripts.
        self.minutes = collections.defaultdict(
            lambda: collections.Counter()
        )  # cid -> minute -> model steps
        self.step_minutes = collections.defaultdict(set)
        self.quota = collections.Counter()
        self.user_turns = collections.Counter()
        for r in S.get("agents", []):
            c, m = r.get("c"), r.get("m")
            if c is None or m is None:
                continue
            if r.get("n"):
                self.minutes[c][m] += r["n"]
            if r.get("s", r.get("n")):
                self.step_minutes[c].add(m)
            self.quota[m] += r.get("q", 0)
            self.user_turns[c] += r.get("u", 0)
        times = (
            [self.run.get("start")]
            + [p["t"] for p in self.posts]
            + [e["t"] for e in self.events]
        )
        times += [(max(ms) + 1) * 60 for ms in self.step_minutes.values() if ms]
        times += [x["t"] for x in self.landings_git] + [
            e["t"] for e in self.gh_events if e["t"]
        ]
        times = [t for t in times if t]
        self.start = self.run.get("start") or (min(times) if times else wall)
        self.data_end = max(times) if times else self.start
        lc = self.run.get("last_collect")
        # Live: the collector ran in the last 5 minutes and the swarm wrote something in the
        # last finished_after_h hours; otherwise the run is shown as finished, at its last data.
        self.live = (bool(lc) and wall - lc < 300
                     and wall - self.data_end < cfg["finished_after_h"] * 3600)
        self.now = max(wall, self.data_end) if self.live else self.data_end
        if self.run.get("demo"):  # demo data: shown as live, frozen at its last minute
            self.live, self.now, wall = True, self.data_end, self.data_end
        self.wall = wall
        self._members()

    # Members: names, roles, colors, lifetimes.
    def _members(self):
        name_of = {}
        for c, v in self.convs.items():
            if v.get("name"):
                name_of[c] = v["name"]
        for n, m in self.members_now.items():
            if m.get("conversation_id"):
                name_of[m["conversation_id"]] = n
        self.name_of = name_of
        self.conv_of = {n: c for c, n in name_of.items()}
        log = collections.defaultdict(list)
        for r in self.S.get("members_log", []):
            log[r.get("name")].append(r)
        first_post = {}
        last_post = {}
        for p in self.posts:
            first_post.setdefault(p["agent"], p["t"])
            last_post[p["agent"]] = p["t"]
        names = list(self.members_now) or [n for n in name_of.values()]
        if "coordinator" not in names and any(
            v.get("type") == "coordinator" for v in self.convs.values()
        ):
            names.insert(0, "coordinator")
        seen = set()
        order = []
        for n in names:
            if n not in seen:
                seen.add(n)
                order.append(n)
        rows = []
        for n in order:
            m = self.members_now.get(n, {})
            c = m.get("conversation_id") or self.conv_of.get(n)
            role = role_of(
                n,
                "coordinator"
                if m.get("role") == "coordinator"
                else (self.convs.get(c, {}).get("type") if c else None),
            )
            mins = sorted(self.step_minutes.get(c, ()))
            first_act = mins[0] * 60 if mins else None
            last_act = (mins[-1] + 1) * 60 if mins else None
            lg = log.get(n, [])
            cands = [
                x
                for x in (lg[0]["t"] if lg else None, first_act, first_post.get(n))
                if x
            ]
            added = min(cands) if cands else self.start
            killed = bool(m.get("killed") or m.get("phase") == "KILLED")
            killed_t = None
            if killed:
                kill_rows = [
                    x for x in lg if x.get("killed") or x.get("phase") == "KILLED"
                ]
                if kill_rows and kill_rows[0] is not lg[0]:
                    killed_t = kill_rows[0]["t"]
                else:  # already killed when the collector first saw it
                    killed_t = max(
                        [x for x in (last_act, last_post.get(n)) if x] or [added]
                    )
            rows.append(
                {
                    "name": n,
                    "conv": c,
                    "role": role,
                    "added": added,
                    "killed": killed,
                    "killed_t": killed_t,
                    "first_step": first_act,
                    "last_step": last_act,
                    "model": m.get("model"),
                }
            )
        role_rank = {"coordinator": 0, "reviewer": 1, "worker": 2, "other": 3}
        rows.sort(key=lambda r: (role_rank.get(r["role"], 3), r["added"], r["name"]))
        k = 0
        for r in rows:
            if r["role"] == "coordinator":
                r["color"] = COORDINATOR_COLOR
            elif r["role"] == "reviewer":
                r["color"] = REVIEWER_COLOR
            else:
                r["color"] = PALETTE[k % len(PALETTE)]
                k += 1
        self.member_rows = rows
        self.by_name = {r["name"]: r for r in rows}
        self.sweep_convs = [
            c for c, v in self.convs.items() if v.get("type") == "workflow"
        ]

    def alive_at(self, r, t):
        return r["added"] <= t and (r["killed_t"] is None or t < r["killed_t"])

    def coordinator(self):
        return next((r for r in self.member_rows if r["role"] == "coordinator"), None)


# --- claims and issues --------------------------------------------------------------------


def claim_index(R):
    """Claim intervals per issue: [{worker, start, end}] from GitHub label events, else from
    claim_won events; plus the claim race count."""
    claims = collections.defaultdict(list)
    open_ = {}
    for e in R.gh_events:
        lab = e.get("label") or ""
        if not lab.startswith("claimed:") or e["t"] is None:
            continue
        key = (e["issue"], lab[8:])
        if e["event"] == "labeled" and key not in open_:
            open_[key] = {"worker": lab[8:], "start": e["t"], "end": None}
            claims[e["issue"]].append(open_[key])
        elif e["event"] == "unlabeled" and key in open_:
            open_.pop(key)["end"] = e["t"]
    won = [e for e in R.events if e["kind"] == "claim_won"]
    for e in won:
        n, w = e.get("issue"), e.get("claimed_for") or e.get("worker")
        if n is None:
            continue
        if not any(
            c["worker"] == w and abs(c["start"] - e["t"]) < 120 for c in claims[n]
        ):
            claims[n].append({"worker": w, "start": e["t"], "end": None})
    # A claim ends when its issue first closes after it (the label stays on a closed issue).
    for n, cl in claims.items():
        cl.sort(key=lambda c: c["start"])
        for c in cl:
            ct = next((t for t in R.close_times.get(n, []) if t >= c["start"]), None)
            if c["end"] is None and ct:
                c["end"] = ct
    races = sum(1 for e in R.events if e["kind"] == "claim_lost")
    if (
        not races
    ):  # no event log: a loser's label shows as labeled then unlabeled within minutes
        races = sum(
            1
            for cl in claims.values()
            for c in cl
            if c["end"] and c["end"] - c["start"] < 120 and len(cl) > 1
        )
    return claims, races


def holder(cl):
    """The claim that counts: the latest one that was not a lost race (a label added and
    removed within two minutes)."""
    won = [c for c in cl if not (c["end"] and c["end"] - c["start"] < 120)]
    return (won or cl)[-1] if cl else None


def closes(R):
    """Issues closed during the run, as a step series of the count still closed, by kind.
    From GitHub close/reopen events; falls back to closed_at when there are no events."""
    evs = [
        (e["t"], e["event"], e["issue"])
        for e in R.gh_events
        if e["event"] in ("closed", "reopened")
        and e["t"]
        and e["t"] >= R.start
        and e["issue"] in R.issues
    ]
    if not any(k == "closed" for _, k, _ in evs):
        evs = [
            (iso_t(i.get("closed_at")), "closed", n)
            for n, i in R.issues.items()
            if i.get("state") == "closed"
            and (iso_t(i.get("closed_at")) or 0) >= R.start
        ]
    evs.sort()
    state, series = {}, [{"t": R.start, "n": 0, **{k: 0 for k in KINDS}}]
    close_t, reopened = {}, collections.Counter()
    R.close_times = collections.defaultdict(list)
    count = collections.Counter()
    for t, k, n in evs:
        kind = issue_kind(R.issues[n])
        if k == "closed" and not state.get(n):
            state[n] = True
            count[kind] += 1
            close_t[n] = t
            R.close_times[n].append(t)
        elif k == "reopened":
            reopened[n] += 1
            if state.get(n):
                state[n] = False
                count[kind] -= 1
                close_t.pop(n, None)
        else:
            continue
        series.append(
            {"t": t, "n": sum(count.values()), **{x: count[x] for x in KINDS}}
        )
    return series, close_t, reopened


def ready_now(R):
    if not R.issues:
        return None
    # Same rule as ready.sh: blocked while any listed issue is open.
    open_ = {n for n, i in R.issues.items() if i.get("state") == "open"}
    n = 0
    for i in R.issues.values():
        if i.get("state") != "open" or any(
            l.startswith("claimed:") or l == "spec-gap" for l in i.get("labels") or []
        ):
            continue
        if set(i.get("blocked_by") or []) & open_:
            continue
        n += 1
    return n


# --- sections -----------------------------------------------------------------------------


def landing_times(R):
    """(times, source): landed events when the event log has any landing attempts, else
    first-parent commits on main that fix an issue."""
    if any(e["kind"] == "land_start" for e in R.events):
        return [e["t"] for e in R.events if e["kind"] == "landed"], "events"
    return [x["t"] for x in R.landings_git if x.get("fixes")], "git"


def who(R, e, claims):
    """The member an event belongs to: SWARM_WORKER when it names one; for a branch name
    issue-N, whoever claimed N."""
    w = e.get("worker") or ""
    if w in R.by_name:
        return w
    m = BRANCH.match(w)
    n = int(m.group(1)) if m else e.get("issue")
    cl = holder([c for c in claims.get(n, []) if c["start"] <= e["t"] + 60])
    if cl:
        return cl["worker"]
    return e.get("claimed_for") or w or None


def lock_intervals(R, claims):
    out, open_ = [], {}
    for e in R.events:
        key = (e.get("issue"), e.get("worker"))
        if e["kind"] == "lock_in":
            open_[key] = e
        elif e["kind"] == "lock_out" and key in open_:
            s = open_.pop(key)
            out.append(
                {
                    "t0": s["t"],
                    "t1": e["t"],
                    "issue": e.get("issue"),
                    "worker": who(R, e, claims),
                }
            )
    holder = None
    for key, s in open_.items():
        if R.now - s["t"] < 1800:
            holder = {
                "t0": s["t"],
                "issue": s.get("issue"),
                "worker": who(R, s, claims),
            }
            out.append(
                {
                    "t0": s["t"],
                    "t1": None,
                    "issue": s.get("issue"),
                    "worker": holder["worker"],
                }
            )
    return sorted(out, key=lambda x: x["t0"]), holder


def merge_section(R, claims, landing_ts, landing_src):
    ev = collections.defaultdict(list)
    for e in R.events:
        ev[e["kind"]].append(e)
    attempts = len(ev["land_start"])
    conflicts = ev["conflict"]
    waits = [
        e.get("wait_s")
        for e in ev["lock_in"]
        if isinstance(e.get("wait_s"), (int, float))
    ]
    holds = [
        e.get("held_s")
        for e in ev["lock_out"]
        if isinstance(e.get("held_s"), (int, float))
    ]
    hours = int((R.now - R.start) // 3600) + 1
    per_h = [0] * hours
    for t in landing_ts:
        h = int((t - R.start) // 3600)
        if 0 <= h < hours:
            per_h[h] += 1
    # Landings in progress: a land_start with no terminal event after it yet.
    inflight = {}
    for e in R.events:
        key = (e.get("issue"), e.get("worker"))
        if e["kind"] == "land_start":
            inflight[key] = e
        elif e["kind"] in TERMINAL:
            inflight.pop(key, None)
    landing_now = [
        {"issue": e.get("issue"), "worker": who(R, e, claims), "since": e["t"]}
        for e in inflight.values()
        if R.now - e["t"] < 3600
    ]
    deploys = R.S.get("deploys", [])
    return {
        "source": landing_src,
        "has_events": attempts > 0,
        "attempts": attempts,
        "landed": len(landing_ts),
        "conflicts": len(conflicts),
        "conflicts_by_stage": dict(
            collections.Counter(e.get("stage") or "?" for e in conflicts)
        ),
        "conflict_rate": round(len(conflicts) / attempts, 3) if attempts else None,
        "check_failed": len(ev["check_failed"]),
        "lock_timeouts": len(ev["lock_wait_timeout"]),
        "recheck_failed": len(ev["recheck_failed"]),
        "claim_won": len(ev["claim_won"]),
        "claim_lost": len(ev["claim_lost"]),
        "wait_s": {
            "p50": quantile(waits, 0.5),
            "p90": quantile(waits, 0.9),
            "max": max(waits, default=None),
            "values": waits[-500:],
        },
        "hold_s": {
            "p50": quantile(holds, 0.5),
            "p90": quantile(holds, 0.9),
            "max": max(holds, default=None),
            "values": holds[-500:],
        },
        "landings_per_hour": per_h,
        "landings": sorted(landing_ts),
        "attempt_times": [e["t"] for e in ev["land_start"]],
        "conflict_times": [e["t"] for e in conflicts],
        "in_progress": landing_now,
        "deploys": {
            "ok": sum(1 for d in deploys if d.get("ok", True)),
            "failed": sum(1 for d in deploys if d.get("ok") is False),
            "times": [d.get("t") for d in deploys if d.get("t")],
        },
    }


def agents_series(R):
    """Agents at once, two rules over the same minutes (coordinator, members and sweep agents):
    running: a conversation made at least one model call in that minute (this plan's rule);
    alive: the minute lies between its first and last transcript step (the rule behind the
    blog's "avg 10.8, max 38"). The chart shows 10-minute means. avg = mean over every minute
    of the run; max = the highest 10-minute mean; peak = the highest single minute.
    Agent hours = running minutes / 60."""
    m0, m1 = int(R.start // 60), int(R.now // 60)
    n = max(1, m1 - m0 + 1)
    run_, alive = [0] * n, [0] * n
    for c, mins in R.minutes.items():
        for m in mins:
            if m0 <= m <= m1:
                run_[m - m0] += 1
    for c, mins in R.step_minutes.items():
        if mins:
            for m in range(max(m0, min(mins)), min(m1, max(mins)) + 1):
                alive[m - m0] += 1

    def bins(vals):
        return [round(sum(vals[i:i + 10]) / len(vals[i:i + 10]), 2) for i in range(0, n, 10)]

    rb, ab = bins(run_), bins(alive)
    return {
        "ten_min": [{"t": (m0 + i * 10) * 60, "mean": rb[i], "alive": ab[i]} for i in range(len(rb))],
        "avg": round(sum(run_) / n, 2),
        "max": max(rb, default=0),
        "peak": max(run_, default=0),
        "alive_avg": round(sum(alive) / n, 2),
        "alive_max": max(ab, default=0),
        "alive_peak": max(alive, default=0),
        "agent_hours": round(sum(run_) / 60, 2),
    }


def flow_section(R, claims, close_series, agents, rev, landing_by_issue):
    # Issue Gantt: every issue claimed during the run.
    rows = []
    for n, cl in claims.items():
        if not cl or (cl[-1]["start"] < R.start - 3600 and n not in R.close_t):
            continue
        i = R.issues.get(n, {})
        land = landing_by_issue.get(n)
        closed = R.close_t.get(n)
        rv = next((s for (k, s, _) in rev["intervals"] if k == n), None)
        state = (
            "closed" if closed else "landed" if land else "review" if rv else "claimed"
        )
        start = cl[0]["start"]
        rows.append(
            {
                "issue": n,
                "title": i.get("title", ""),
                "kind": issue_kind(i) if i else "seed",
                "worker": holder(cl)["worker"],
                "claimed": start,
                "review": rv,
                "approved": rev["approve_t"].get(n),
                "landed": land,
                "closed": closed,
                "state": state,
                "age_s": None if closed or land else R.now - start,
                "claims": len(cl),
            }
        )
    rows.sort(key=lambda r: r["claimed"])
    c2l = [
        ((r["landed"] or r["closed"]) - r["claimed"])
        for r in rows
        if (r["landed"] or r["closed"])
    ]
    # WIP and cumulative flow, every 5 minutes.
    wip, step = [], 300
    t = R.start
    ci = 0
    while t <= R.now + 1:
        claimed = sum(
            1
            for cl in claims.values()
            if any(c["start"] <= t and (c["end"] is None or c["end"] > t) for c in cl)
        )
        review = sum(
            1 for (_, s, e) in rev["intervals"] if s <= t and (e is None or e > t)
        )
        while ci + 1 < len(close_series) and close_series[ci + 1]["t"] <= t:
            ci += 1
        wip.append(
            {
                "t": t,
                "claimed": max(0, claimed - review),
                "review": review,
                "closed": close_series[ci]["n"] if close_series else 0,
            }
        )
        t += step
    closed_n = close_series[-1]["n"] if close_series else 0
    return {
        "agents_10min": agents["ten_min"],
        "agents_avg": agents["avg"],
        "agents_max": agents["max"],
        "agents_peak": agents["peak"],
        "alive_avg": agents["alive_avg"],
        "alive_max": agents["alive_max"],
        "alive_peak": agents["alive_peak"],
        "agent_hours": agents["agent_hours"],
        "closed_series": close_series,
        "closed": closed_n,
        "closed_per_agent_hour": round(closed_n / agents["agent_hours"], 2)
        if agents["agent_hours"]
        else None,
        "wip": wip,
        "wip_now": wip[-1] if wip else None,
        "gantt": rows[-300:],
        "claim_to_land_s": {
            "p50": quantile(c2l, 0.5),
            "p85": quantile(c2l, 0.85),
            "n": len(c2l),
        },
    }


def board_section(R, sigs, rev, board_text):
    by_tag = collections.Counter(first_tag(p) for p in R.posts)
    by_agent = collections.Counter(p["agent"] for p in R.posts)
    talk = collections.Counter()
    msgs = []
    for p in R.posts:
        to = sorted(set(MENTION.findall(p.get("text") or "")))
        for x in to:
            talk[(p["agent"], x)] += 1
        text = p.get("text") or ""
        if not board_text:
            text = " ".join(f"[{t}]" for t in TAG.findall(text)) or "(hidden)"
        msgs.append(
            {
                "seq": p["seq"],
                "t": p["t"],
                "agent": p["agent"],
                "to": to,
                "tag": first_tag(p),
                "text": text[:600] + ("…" if len(text) > 600 else ""),
            }
        )
    queue = [
        {
            "issue": n,
            "author": s["agent"],
            "t": s["t"],
            "seq": s["seq"],
            "age_s": R.now - s["t"],
        }
        for n, s in rev["pending"].items()
    ]
    queue.sort(key=lambda q: q["t"])
    tag_series = collections.defaultdict(list)
    for s in sigs:
        tag_series[s["tag"]].append(s["t"])
    return {
        "posts": len(R.posts),
        "by_tag": dict(by_tag.most_common()),
        "by_agent": dict(by_agent.most_common()),
        "review_queue": queue,
        "oldest_review_age_s": queue[0]["age_s"] if queue else None,
        "talk": [{"from": a, "to": b, "n": k} for (a, b), k in talk.most_common(200)],
        "messages": msgs[-1500:],
        "text_hidden": not board_text,
    }


def price_for(prices, model):
    table = (prices or {}).get("models", {})
    best = None
    for key in table:
        if model and model.startswith(key) and (best is None or len(key) > len(best)):
            best = key
    return table.get(best) if best else None


def usd(p, tok):
    return (
        tok.get("input", 0) * p.get("input", 0)
        + tok.get("cache_read", 0) * p.get("cache_read", 0)
        + (tok.get("output", 0) + tok.get("thinking", 0)) * p.get("output", 0)
    ) / 1e6


def cost_section(R, prices, closed):
    """Estimated cost. Tokens come from the conversation DBs when they decode (thinking
    tokens included), else from the transcript steps (no thinking tokens). Prices come from
    prices.json and are always an estimate, not a bill."""
    trans = collections.defaultdict(
        lambda: collections.defaultdict(collections.Counter)
    )
    per_min = collections.defaultdict(float)
    for r in R.S.get("agents", []):
        if r.get("n") and r.get("c"):
            t = trans[r["c"]][r.get("model") or "unknown"]
            t["calls"] += r["n"]
            t["input"] += r.get("i", 0)
            t["cache_read"] += r.get("r", 0)
            t["output"] += r.get("o", 0)
            p = price_for(prices, r.get("model"))
            if p:
                per_min[r["m"]] += usd(
                    p,
                    {
                        "input": r.get("i", 0),
                        "cache_read": r.get("r", 0),
                        "output": r.get("o", 0),
                    },
                )
    book = R.S.get("tokens", {})
    convs = set(trans) | {c for c, v in book.items() if v.get("models")}
    by_model = collections.defaultdict(lambda: collections.Counter())
    by_role = collections.defaultdict(
        lambda: {"usd": 0.0, "tokens": 0, "conversations": 0}
    )
    sources = collections.Counter()
    unpriced = set()
    total_usd = 0.0
    tok_total = collections.Counter()
    for c in convs:
        rec = book.get(c) or {}
        if rec.get("source") == "db" and rec.get("models"):
            models, src = rec["models"], "db"
        else:
            models, src = (
                {m: dict(v) for m, v in trans.get(c, {}).items()},
                "transcript",
            )
        sources[src] += 1
        role = role_of(R.name_of.get(c), R.convs.get(c, {}).get("type"))
        if role == "other" and c in R.convs:
            role = "worker"
        br = by_role[role]
        br["conversations"] += 1
        for model, tk in models.items():
            p = price_for(prices, model)
            u = usd(p, tk) if p else 0.0
            if not p and sum(
                tk.get(k, 0) for k in ("input", "cache_read", "output", "thinking")
            ):
                unpriced.add(model)
            n = sum(tk.get(k, 0) for k in ("input", "cache_read", "output", "thinking"))
            for k in ("calls", "input", "cache_read", "output", "thinking"):
                by_model[model][k] += tk.get(k, 0)
                if k != "calls":
                    tok_total[k] += tk.get(k, 0)
            by_model[model]["usd"] += u
            br["usd"] += u
            br["tokens"] += n
            total_usd += u
    available = bool(convs)
    hours = max((R.now - R.start) / 3600, 1 / 60)
    coord = by_role.get("coordinator", {"usd": 0, "tokens": 0})
    all_tokens = sum(v["tokens"] for v in by_role.values())
    share_basis = "usd" if total_usd and not unpriced else "tokens"
    share = (
        coord["usd"] / total_usd
        if share_basis == "usd" and total_usd
        else coord["tokens"] / all_tokens
        if all_tokens
        else None
    )
    # Burn: per-minute transcript cost, scaled so that it ends at the total.
    burn, cum = [], 0.0
    scale = (
        total_usd / sum(per_min.values()) if per_min and sum(per_min.values()) else 1.0
    )
    m0, m1 = int(R.start // 60), int(R.now // 60)
    for m in range(m0, m1 + 1):
        cum += per_min.get(m, 0.0) * scale
        if (m - m0) % 10 == 0 or m == m1:
            burn.append({"t": m * 60, "usd": round(cum, 4)})
    tok_err = (R.run.get("sources", {}).get("tokens") or {}).get("error")
    # With no price for any model there is no estimate at all: report None, not $0.
    priced = total_usd > 0 or (available and not unpriced and tok_total)
    if not priced:
        total_usd = None
    return {
        "available": available,
        "estimate": True,
        "source": "db"
        if sources and set(sources) == {"db"}
        else "transcript"
        if set(sources) == {"transcript"}
        else "mixed"
        if sources
        else None,
        "note": tok_err,
        "priced": bool(priced),
        "usd": round(total_usd, 2) if priced else None,
        "usd_per_hour": round(total_usd / hours, 2) if priced else None,
        "usd_per_closed": round(total_usd / closed, 2) if priced and closed else None,
        "tokens": dict(tok_total),
        "by_model": {
            m: {k: (round(v, 2) if k == "usd" else v) for k, v in d.items()}
            for m, d in by_model.items()
        },
        "by_role": {
            r: {
                "usd": round(v["usd"], 2),
                "tokens": v["tokens"],
                "conversations": v["conversations"],
            }
            for r, v in by_role.items()
        },
        "coordinator_share": round(share, 4) if share is not None else None,
        "share_basis": share_basis,
        "unpriced_models": sorted(unpriced),
        "burn": burn if priced else [],
        "prices_as_of": (prices or {}).get("as_of"),
    }


def ux_section(rows, start):
    """UX score from the optional ux.jsonl feed. Time to UX 80 = the first audit at which
    the mean of the last 3 audits (rolling, this one included) is >= 80."""
    pts = sorted(
        (
            {"t": r["t"], "score": float(r["score"])}
            for r in rows
            if isinstance(r.get("t"), (int, float))
            and isinstance(r.get("score"), (int, float))
        ),
        key=lambda p: p["t"],
    )
    rolling, t80 = [], None
    for k in range(2, len(pts)):
        m = sum(p["score"] for p in pts[k - 2 : k + 1]) / 3
        rolling.append({"t": pts[k]["t"], "mean": round(m, 2)})
        if t80 is None and m >= 80:
            t80 = pts[k]["t"]
    last3 = round(sum(p["score"] for p in pts[-3:]) / len(pts[-3:]), 2) if pts else None
    return {
        "available": bool(pts),
        "points": pts,
        "rolling3": rolling,
        "time_to_80_t": t80,
        "time_to_80_s": t80 - start if t80 else None,
        "last3": last3,
        "last": pts[-1]["score"] if pts else None,
    }


def quality_section(R, close_series, reopened, ux):
    in_run = [
        i for i in R.issues.values() if (iso_t(i.get("created_at")) or 0) >= R.start
    ]
    filed = collections.Counter(issue_kind(i) for i in in_run)
    fixed = collections.Counter(
        issue_kind(i) for i in in_run if i.get("state") == "closed"
    )
    closed_distinct = len(R.close_t) + sum(1 for n in reopened if n not in R.close_t)
    sweeps = [
        {
            "t": e["t"],
            "kind": e["kind"],
            "issues": e.get("issues"),
            "reason": e.get("reason"),
            "agents": e.get("agents"),
        }
        for e in R.events
        if e["kind"].startswith("sweep_")
    ]
    found = collections.defaultdict(list)
    for i in in_run:
        if i.get("found_by"):
            found[re.sub(r"-\d+$", "", i["found_by"])].append(i["number"])
    per_sweep = [
        {
            "sweep": k,
            "filed": len(v),
            "fixed": sum(1 for n in v if R.issues[n].get("state") == "closed"),
        }
        for k, v in sorted(found.items())
    ]
    reg = sorted(
        iso_t(i.get("created_at"))
        for i in in_run
        if "regression" in (i.get("labels") or [])
    )
    return {
        "reopened": sum(reopened.values()),
        "reopened_issues": sorted(reopened),
        "reopen_rate": round(len(reopened) / closed_distinct, 3)
        if closed_distinct
        else None,
        "filed": dict(filed),
        "fixed": dict(fixed),
        "regressions_filed": filed.get("regression", 0),
        "regression_times": reg,
        "ux_found_filed": filed.get("ux-found", 0),
        "ux_found_fixed": fixed.get("ux-found", 0),
        "sweeps": sweeps,
        "sweep_runs": sum(1 for s in sweeps if s["kind"] == "sweep_start"),
        "sweep_skips": sum(1 for s in sweeps if s["kind"] == "sweep_skipped"),
        "per_sweep": per_sweep,
        "found_by_tag": sum(len(v) for v in found.values()),
        "ux": ux,
    }


def coordinator_stalls(R, cfg):
    """Episodes where a board post mentioned @coordinator and the coordinator took no step
    for stall_min minutes afterwards (it had something to answer and did not)."""
    c = R.coordinator()
    if not c or not c["conv"]:
        return None
    steps = sorted(m * 60 for m in R.step_minutes.get(c["conv"], ()))
    if not steps:
        return None
    import bisect

    lim = cfg["stall_min"] * 60
    out, last_end = [], 0
    for p in R.posts:
        if p["agent"] == "coordinator" or "@coordinator" not in (p.get("text") or ""):
            continue
        if p["t"] < last_end:
            continue
        k = bisect.bisect_left(steps, p["t"] - 59)
        nxt = steps[k] if k < len(steps) else None
        end = nxt if nxt is not None else R.now
        if end - p["t"] >= lim:
            out.append({"t": p["t"], "seq": p["seq"], "gap_s": end - p["t"]})
            last_end = end
    return out


def verdict(v, solved, partly, lower_is_better=False):
    if v is None:
        return "unknown"
    if lower_is_better:
        return "solved" if v <= solved else "partly" if v <= partly else "not solved"
    return "solved" if v >= solved else "partly" if v >= partly else "not solved"


def scorecard(R, flow, merge, board, cost, quality, stalls, dup, main_red):
    """The blog's six swarm challenges, each with a measured value and an explicit rule."""
    seeds_done = None
    seeds = [s for s in flow["closed_series"] if s.get("seed")]
    if seeds and R.issues:
        total = sum(
            1
            for i in R.issues.values()
            if issue_kind(i) == "seed"
            and (iso_t(i.get("created_at")) or 0) <= R.start + 600
        )
        if total and seeds[-1]["seed"] >= total:
            seeds_done = next(s["t"] for s in seeds if s["seed"] >= total) - R.start
    cr = merge["conflict_rate"]
    c3 = (
        "not solved"
        if main_red
        else verdict(cr, 0.10, 0.40, True)
        if merge["has_events"]
        else "unknown"
    )
    rv = flow["review_coverage"]
    rr = quality["reopen_rate"]
    c6 = (
        "unknown"
        if rv is None
        else (
            "solved"
            if rv >= 0.9 and (rr or 0) <= 0.10
            else "partly"
            if rv >= 0.5
            else "not solved"
        )
    )
    share = cost["coordinator_share"]
    nst = None if stalls is None else len(stalls)

    def hm(s):
        return None if s is None else f"{int(s // 3600)}h{int(s % 3600 // 60):02d}"

    return [
        {
            "n": 1,
            "challenge": "Slow models",
            "rule": "agents running avg >= 4: solved, >= 2: partly",
            "measured": f"avg {flow['agents_avg']} running ({flow['alive_avg']} alive), max {flow['agents_max']} (10-min mean)"
            + (f"; seed issues done in {hm(seeds_done)}" if seeds_done else ""),
            "verdict": verdict(
                flow["agents_avg"] if flow["agent_hours"] else None, 4, 2
            ),
        },
        {
            "n": 2,
            "challenge": "Context bloat",
            "rule": "coordinator share <= 10%: solved, <= 25%: partly",
            "measured": (
                f"coordinator {share:.0%} of {'cost' if cost['share_basis'] == 'usd' else 'tokens'}"
                if share is not None
                else "tokens unavailable"
            )
            + f"; {sum(1 for r in R.member_rows if r['role'] != 'coordinator')} member and"
            f" {len(R.sweep_convs)} sweep conversations",
            "verdict": verdict(share, 0.10, 0.25, True),
        },
        {
            "n": 3,
            "challenge": "Conflicts, merges, deploys",
            "rule": "main not red at the end, and conflicts <= 10% of attempts: solved, <= 40%: partly",
            "measured": f"{merge['landed']} landings"
            + (
                f", {merge['conflicts']} of {merge['attempts']} attempts conflicted"
                if merge["has_events"]
                else " (no event log: conflicts unknown)"
            )
            + (f", {merge['deploys']['ok']} deploys" if merge["deploys"]["ok"] else ""),
            "verdict": c3,
        },
        {
            "n": 4,
            "challenge": "Sharing the work",
            "rule": "no issue landed twice: solved, <= 2: partly",
            "measured": f"{board['posts']} board posts, {merge['claim_lost'] or flow['claim_races']} claim races, {dup} issues landed twice",
            "verdict": verdict(dup, 0, 2, True),
        },
        {
            "n": 5,
            "challenge": "State persistence",
            "rule": "no unanswered @coordinator post for 15 min: solved, <= 2 such stalls: partly",
            "measured": "coordinator activity unavailable"
            if nst is None
            else f"{nst} coordinator stalls, {R.user_turns.get((R.coordinator() or {}).get('conv'), 0)} coordinator turns",
            "verdict": verdict(nst, 0, 2, True),
        },
        {
            "n": 6,
            "challenge": "Automated testing and review",
            "rule": ">= 90% of landed issues approved by a reviewer and reopen rate <= 10%: solved; >= 50% approved: partly",
            "measured": (
                "review coverage unknown"
                if rv is None
                else f"{rv:.0%} of landed issues reviewed"
            )
            + f", {quality['ux_found_filed'] + quality['regressions_filed']} issues found by sweeps"
            + (f", reopen rate {rr:.0%}" if rr is not None else ""),
            "verdict": c6,
        },
    ]


def timeline_section(R, sigs, claims, locks):
    m0 = int(R.start // 60)
    members = []
    for r in R.member_rows:
        mins = R.minutes.get(r["conv"], {})
        members.append(
            {
                **{
                    k: r[k]
                    for k in (
                        "name",
                        "role",
                        "color",
                        "added",
                        "killed",
                        "killed_t",
                        "model",
                    )
                },
                "active": sorted(m - m0 for m in mins),
            }
        )
    sweep = collections.Counter()
    for c in R.sweep_convs:
        for m in R.minutes.get(c, {}):
            sweep[m - m0] += 1
    markers = []
    for s in sigs:
        if s["tag"] in ("review", "reviewed", "merged", "idle", "retire"):
            markers.append(
                {
                    "t": s["t"],
                    "member": s["agent"],
                    "kind": s["tag"],
                    "issue": s["issue"],
                    "seq": s["seq"],
                    "approve": s["approve"],
                }
            )
    for p in R.posts:
        if p.get("kind") == "brief":
            markers.append(
                {
                    "t": p["t"],
                    "member": "coordinator",
                    "kind": "brief",
                    "seq": p["seq"],
                    "to": MENTION.findall(p.get("text") or "")[:3],
                }
            )
    for e in R.events:
        if e["kind"] in ("claim_won", "conflict"):
            markers.append(
                {
                    "t": e["t"],
                    "member": e.get("claimed_for")
                    if e["kind"] == "claim_won"
                    else who(R, e, claims),
                    "kind": "claim" if e["kind"] == "claim_won" else "conflict",
                    "issue": e.get("issue"),
                    "stage": e.get("stage"),
                }
            )
    if not any(e["kind"] == "claim_won" for e in R.events):
        for n, cl in claims.items():
            for c in cl:
                markers.append(
                    {
                        "t": c["start"],
                        "member": c["worker"],
                        "kind": "claim",
                        "issue": n,
                    }
                )
    for r in R.member_rows:
        if r["killed_t"]:
            markers.append({"t": r["killed_t"], "member": r["name"], "kind": "killed"})
    markers.sort(key=lambda x: x["t"] or 0)
    return {
        "t0": R.start,
        "t1": R.now,
        "members": members,
        "sweep": [{"m": m, "n": n} for m, n in sorted(sweep.items())],
        "markers": markers,
        "lock": locks,
    }


def graph_section(R, sigs, rev):
    plan = R.S.get("plan") or {}
    groups = [
        {"name": g["name"], "workers": [w for w in g.get("workers", [])]}
        for g in plan.get("groups", [])
    ]
    named = {w for g in groups for w in g["workers"]}
    rest = [
        r["name"]
        for r in R.member_rows
        if r["role"] != "coordinator" and r["name"] not in named
    ]
    if not groups:
        by = collections.defaultdict(list)
        for n in rest:
            by[
                {"reviewer": "Reviewers"}.get(R.by_name[n]["role"], "Issue workers")
            ].append(n)
        groups = [{"name": k, "workers": v} for k, v in by.items()]
    elif rest:
        groups.append({"name": "Other members", "workers": rest})
    # Who waits on whom: a pending [review] waits on its reviewer; an approved branch waits
    # on its author; [idle] and "blocked by" wait on the coordinator.
    waits = []
    for n, s in rev["pending"].items():
        to = next((x for x in s["to"] if x.startswith("reviewer")), "reviewer")
        waits.append({"from": s["agent"], "to": to, "t": s["t"], "issue": n})
    return {
        "groups": groups,
        "waits": waits,
        "closed": len(R.close_t),
        "issues_open": sum(1 for i in R.issues.values() if i.get("state") == "open"),
    }


def health_context(R, ready, claims, rev, landing_ts, locks_holder, merge, cfg):
    now = R.now
    open_claims = []
    for n, i in R.issues.items():
        if i.get("state") != "open":
            continue
        for lab in i.get("labels") or []:
            if not lab.startswith("claimed:"):
                continue
            w = lab[8:]
            cl = [c for c in claims.get(n, []) if c["worker"] == w]
            t = cl[-1]["start"] if cl else None
            reviewed = (
                any(k == n and s >= (t or 0) for (k, s, _) in rev["intervals"])
                or n in rev["approved"]
            )
            open_claims.append(
                {"issue": n, "worker": w, "t": t, "reviewed_since": reviewed}
            )
    holders = {c["worker"] for c in open_claims}
    landed_by = collections.Counter()
    for e in R.events:
        if e["kind"] == "landed":
            landed_by[who(R, e, claims)] += 1
    if not landed_by:
        for n, t in R.close_t.items():
            cl = claims.get(n)
            if cl:
                landed_by[holder(cl)["worker"]] += 1
    workers = []
    for r in R.member_rows:
        if r["role"] == "coordinator":
            continue
        workers.append(
            {
                "name": r["name"],
                "role": r["role"],
                "killed": r["killed"] or bool(r["killed_t"] and r["killed_t"] <= now),
                "has_claim": r["name"] in holders,
                "last_step": r["last_step"],
                "added": r["added"],
                "landed": landed_by.get(r["name"], 0),
            }
        )
    qmin = int((now - cfg["quota_window_min"] * 60) // 60)
    alive_members = [r for r in R.member_rows if R.alive_at(r, now)]
    sweep_active = sum(
        1
        for c in R.sweep_convs
        if any(m >= int((now - cfg["active_s"]) // 60) for m in R.minutes.get(c, {}))
    )
    hour = [e for e in R.events if e["t"] >= now - 3600]
    recheck = [e for e in R.events if e["kind"] == "recheck_failed"]
    main_red = None
    if recheck and not any(
        e["kind"] == "landed" and e["t"] > recheck[-1]["t"] for e in R.events
    ):
        main_red = recheck[-1]
    co = R.coordinator()
    co_last = (
        max(
            [
                x
                for x in (
                    (co or {}).get("last_step"),
                    max(
                        (p["t"] for p in R.posts if p["agent"] == "coordinator"),
                        default=None,
                    ),
                )
                if x
            ]
            or [None]
        )
        if co
        else None
    )
    approved_unmerged = {}
    landed_issues = {e.get("issue"): e["t"] for e in R.events if e["kind"] == "landed"}
    for n, t in rev["approved"].items():
        if (landed_issues.get(n) or 0) > t or (R.close_t.get(n) or 0) > t:
            continue
        approved_unmerged[n] = t
    sweeps = [e["t"] for e in R.events if e["kind"] == "sweep_start"]
    return {
        "now": now,
        "wall": R.wall,
        "start": R.start,
        "slug": R.run.get("slug"),
        "live": R.live,
        "ready": ready,
        "last_landing": max(landing_ts) if landing_ts else None,
        "approved_unmerged": approved_unmerged,
        "claims_open": open_claims,
        "workers": workers,
        "quota_recent": sum(v for m, v in R.quota.items() if m >= qmin),
        "agents_alive": len(alive_members) + sweep_active,
        "members_alive": len(alive_members),
        "attempts_1h": sum(1 for e in hour if e["kind"] == "land_start"),
        "conflicts_1h": sum(1 for e in hour if e["kind"] == "conflict"),
        "lock_waits_1h": [
            e["wait_s"]
            for e in hour
            if e["kind"] == "lock_in" and isinstance(e.get("wait_s"), (int, float))
        ],
        "has_sweeps": any(e["kind"].startswith("sweep_") for e in R.events),
        "last_sweep_start": max(sweeps) if sweeps else None,
        "coordinator_last": co_last,
        "main_red": main_red,
        "last_collect": R.run.get("last_collect"),
        "last_new_data": R.run.get("last_new_data"),
        "lock_holder": locks_holder,
    }


def state(S, wall, prices=None, cfg=None, board_text=True):
    cfg = {**health.DEFAULTS, **(cfg or {})}
    R = Run(S, wall, cfg)
    close_series, R.close_t, reopened = closes(R)
    claims, races = claim_index(R)
    sigs = signals(R.posts)
    rev = review_state(sigs, R.now)
    landing_ts, landing_src = landing_times(R)
    landing_by_issue = {}
    for e in R.events:
        if e["kind"] == "landed" and e.get("issue") is not None:
            landing_by_issue.setdefault(e["issue"], e["t"])
    for x in R.landings_git:
        for n in x.get("fixes") or []:
            landing_by_issue.setdefault(n, x["t"])
    fix_count = collections.Counter(
        n for x in R.landings_git for n in set(x.get("fixes") or [])
    )
    ev_count = collections.Counter(
        e.get("issue") for e in R.events if e["kind"] == "landed"
    )
    dup = sum(
        1 for n in set(fix_count) | set(ev_count) if max(fix_count[n], ev_count[n]) >= 2
    )
    agents = agents_series(R)
    locks, holder = lock_intervals(R, claims)
    merge = merge_section(R, claims, landing_ts, landing_src)
    flow = flow_section(R, claims, close_series, agents, rev, landing_by_issue)
    flow["claim_races"] = races
    landed_issues = set(landing_by_issue) | set(R.close_t)
    flow["review_coverage"] = (
        round(
            sum(1 for n in landed_issues if n in rev["approve_t"]) / len(landed_issues),
            3,
        )
        if landed_issues and R.posts
        else None
    )
    board = board_section(R, sigs, rev, board_text)
    cost = cost_section(R, prices, flow["closed"])
    ux = ux_section(S.get("ux", []), R.start)
    quality = quality_section(R, close_series, reopened, ux)
    stalls = coordinator_stalls(R, cfg)
    ready = ready_now(R)
    ctx = health_context(R, ready, claims, rev, landing_ts, holder, merge, cfg)
    alerts = health.evaluate(ctx, cfg)
    now = R.now
    alive = [
        r for r in R.member_rows if R.alive_at(r, now) and r["role"] != "coordinator"
    ]
    act_min = int((now - cfg["active_s"]) // 60)
    active = [
        r for r in alive if any(m >= act_min for m in R.minutes.get(r["conv"], {}))
    ]
    open_issues = [i for i in R.issues.values() if i.get("state") == "open"]
    last_landing = max(landing_ts) if landing_ts else None
    strip = {
        "elapsed_s": now - R.start,
        "workers_active": len(active),
        "workers_waiting": len(alive) - len(active),
        "workers_killed": sum(1 for r in R.member_rows if r["killed"]),
        "sweep_agents_active": ctx["agents_alive"] - ctx["members_alive"],
        "ready": ready,
        "claimed": sum(
            1
            for i in open_issues
            if any(l.startswith("claimed:") for l in i.get("labels") or [])
        )
        if R.issues
        else None,
        "open": len(open_issues) if R.issues else None,
        "closed": flow["closed"],
        "landings_per_hour": sum(1 for t in landing_ts if t >= now - 3600),
        "landings": len(landing_ts),
        "last_landing_age_s": now - last_landing if last_landing else None,
        "lock_holder": holder,
        "landing_now": merge["in_progress"],
        "quota_10m": ctx["quota_recent"],
        "usd": cost["usd"] if cost["available"] else None,
        "tokens": sum(cost["tokens"].values()) if cost["available"] else None,
        "usd_per_hour": cost["usd_per_hour"] if cost["available"] else None,
        "alerts_red": sum(1 for a in alerts if a["level"] == "red"),
        "alerts_amber": sum(1 for a in alerts if a["level"] == "amber"),
    }
    return {
        "version": VERSION,
        "meta": {
            "id": R.run.get("id"),
            "title": R.run.get("title") or R.run.get("slug") or "swarm run",
            "conversation": R.run.get("conversation"),
            "repo": R.run.get("repo"),
            "slug": R.run.get("slug"),
            "start": R.start,
            "now": now,
            "wall": wall,
            "live": R.live,
            "demo": bool(R.run.get("demo")),
            "data_end": R.data_end,
            "last_collect": R.run.get("last_collect"),
        },
        "sources": R.run.get("sources", {}),
        "health": strip,
        "alerts": alerts,
        "samples": S.get("samples", [])[-2000:],
        "timeline": timeline_section(R, sigs, claims, locks),
        "graph": graph_section(R, sigs, rev),
        "flow": flow,
        "merge": merge,
        "board": board,
        "cost": cost,
        "quality": quality,
        "stalls": stalls,
        "scorecard": scorecard(
            R, flow, merge, board, cost, quality, stalls, dup, bool(ctx["main_red"])
        ),
        "config": cfg,
    }


def sample(st):
    """One row of samples.jsonl: the health strip at this moment, for replay."""
    h = st["health"]
    return {
        "t": st["meta"]["now"],
        **{
            k: h.get(k)
            for k in (
                "workers_active",
                "workers_waiting",
                "workers_killed",
                "ready",
                "claimed",
                "closed",
                "landings_per_hour",
                "quota_10m",
                "usd",
                "tokens",
                "alerts_red",
                "alerts_amber",
            )
        },
        "alerts": [a["id"] for a in st["alerts"]],
    }


def compare_summary(st):
    """What `compare` plots for one run: series on an elapsed-hours axis plus key numbers."""
    t0 = st["meta"]["start"]
    hr = lambda t: round((t - t0) / 3600, 3)
    f, m, c, q = st["flow"], st["merge"], st["cost"], st["quality"]
    return {
        "id": st["meta"]["id"],
        "title": st["meta"]["title"],
        "start": t0,
        "hours": round((st["meta"]["now"] - t0) / 3600, 2),
        "agents": [[hr(p["t"]), p["mean"]] for p in f["agents_10min"]],
        "closed": [[hr(p["t"]), p["n"]] for p in f["closed_series"]],
        "burn": [[hr(p["t"]), p["usd"]] for p in c["burn"]],
        "ux": [[hr(p["t"]), p["score"]] for p in q["ux"]["points"]],
        "kpi": {
            "closed": f["closed"],
            "agents_avg": f["agents_avg"],
            "agents_max": f["agents_max"],
            "agent_hours": f["agent_hours"],
            "closed_per_agent_hour": f["closed_per_agent_hour"],
            "landings": m["landed"],
            "attempts": m["attempts"],
            "conflicts": m["conflicts"],
            "usd": c["usd"] if c["available"] else None,
            "usd_per_closed": c["usd_per_closed"],
            "coordinator_share": c["coordinator_share"],
            "board_posts": st["board"]["posts"],
            "reopen_rate": q["reopen_rate"],
            "ux_last3": q["ux"]["last3"],
            "time_to_ux80_s": q["ux"]["time_to_80_s"],
            "claim_to_land_p50_s": f["claim_to_land_s"]["p50"],
        },
        "scorecard": [{"n": s["n"], "verdict": s["verdict"]} for s in st["scorecard"]],
    }
