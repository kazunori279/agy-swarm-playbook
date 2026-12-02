"""Health rules: the playbook's own limits, checked against the current state.

evaluate(ctx, cfg) is pure: ctx is the dict metrics.health_context() builds, cfg the
thresholds below (overridable with --config). Each alert is {id, level, title, detail,
since, link}. level is "red" (the swarm is stuck or main is broken) or "amber" (a rule
of the playbook is being broken).
"""

DEFAULTS = {
    "active_s": 300,  # a member with a model step this recently is working
    "queue_stalled_min": 60,  # no landing for this long while issues are ready
    "approved_unmerged_min": 30,  # SKILL.md: take over an approved branch after 30 min
    "stale_claim_min": 45,  # claimed, no [review] post
    "idle_min": 10,  # worker with no step and no claim while issues are ready
    "retire_after": 5,  # SKILL.md: retire a worker after 5 landed issues
    "quota_window_min": 10,  # ramp-up rule: < 5 quota errors in the last 10 min
    "quota_max": 5,
    "team_cap": 30,  # SKILL.md: at most 30 agents alive
    "conflict_rate_max": 0.30,  # conflicts / landing attempts over the last hour
    "conflict_min_attempts": 4,
    "lock_wait_p90_min": 10,
    "lock_min_samples": 3,
    "sweep_gap_min": 80,  # ux_sweep.py gap, 30 when nothing is ready
    "sweep_gap_empty_min": 30,
    "sweep_grace_min": 20,  # a sweep is due at the gap; alert this much later
    "coordinator_silent_min": 45,
    "telemetry_gap_min": 10,
    "stall_min": 15,  # a @coordinator post unanswered this long is a stall
    "finished_after_h": 6,  # no new data for this long: show the run as finished
}


def _m(s):
    return f"{s / 60:.0f} min" if s < 5400 else f"{s / 3600:.1f} h"


def _issue_link(slug, n):
    return f"https://github.com/{slug}/issues/{n}" if slug else None


def evaluate(ctx, cfg=None):
    c = {**DEFAULTS, **(cfg or {})}
    now, slug, out = ctx["now"], ctx.get("slug"), []
    ready = ctx.get("ready")

    def add(id_, level, title, detail, since=None, link=None):
        out.append(
            {
                "id": id_,
                "level": level,
                "title": title,
                "detail": detail,
                "since": since,
                "link": link,
            }
        )

    # Queue stalled: nothing landed for 60 min while issues are ready.
    last = ctx.get("last_landing") or ctx["start"]
    if ready and now - last >= c["queue_stalled_min"] * 60:
        add(
            "queue_stalled",
            "red",
            "Queue stalled",
            f"no landing on main for {_m(now - last)} while {ready} issues are ready",
            last,
        )

    # Approved, not merged.
    for n, t in sorted(ctx.get("approved_unmerged", {}).items()):
        if now - t >= c["approved_unmerged_min"] * 60:
            add(
                f"approved_unmerged:{n}",
                "amber",
                f"#{n} approved, not merged",
                f"[reviewed] approve {_m(now - t)} ago and no [merged]: hand it to a fresh worker",
                t,
                _issue_link(slug, n),
            )

    # Stale claim: claimed, no [review] since.
    for cl in ctx.get("claims_open", []):
        if (
            cl.get("t")
            and not cl.get("reviewed_since")
            and now - cl["t"] >= c["stale_claim_min"] * 60
        ):
            add(
                f"stale_claim:{cl['issue']}",
                "amber",
                f"Stale claim #{cl['issue']}",
                f"claimed by {cl['worker']} {_m(now - cl['t'])} ago, no [review] yet",
                cl["t"],
                _issue_link(slug, cl["issue"]),
            )

    # Idle workers.
    idle = [
        w
        for w in ctx.get("workers", [])
        if w["role"] == "worker"
        and not w["killed"]
        and not w["has_claim"]
        and now - (w.get("last_step") or w.get("added") or now) >= c["idle_min"] * 60
    ]
    if ready and idle:
        add(
            "idle_workers",
            "amber",
            f"{len(idle)} idle worker{'s' * (len(idle) > 1)}",
            f"{', '.join(w['name'] for w in idle[:8])} without a claim for > {c['idle_min']} min "
            f"while {ready} issues are ready",
        )

    # Overdue to retire.
    for w in ctx.get("workers", []):
        if (
            w["role"] == "worker"
            and not w["killed"]
            and w.get("landed", 0) >= c["retire_after"]
        ):
            add(
                f"retire:{w['name']}",
                "amber",
                f"{w['name']} overdue to retire",
                f"{w['landed']} landed issues; replace it with a fresh worker",
            )

    # Ramp-up blocked.
    q = ctx.get("quota_recent", 0)
    if q >= c["quota_max"]:
        add(
            "ramp_blocked",
            "amber",
            "Ramp-up blocked",
            f"{q} quota errors (429) in the last {c['quota_window_min']} min: do not add agents now",
        )

    # Team size cap.
    alive = ctx.get("agents_alive", 0)
    if alive > c["team_cap"]:
        add(
            "team_cap",
            "amber",
            "Over the team size cap",
            f"{alive} agents alive (cap {c['team_cap']}, sweep agents included)",
        )

    # Conflict rate.
    att, conf = ctx.get("attempts_1h", 0), ctx.get("conflicts_1h", 0)
    if att >= c["conflict_min_attempts"] and conf / att > c["conflict_rate_max"]:
        add(
            "conflict_rate",
            "amber",
            "Conflict rate high",
            f"{conf} of {att} landing attempts in the last hour conflicted ({conf / att:.0%})",
        )

    # Lock contention.
    waits = sorted(ctx.get("lock_waits_1h", []))
    if len(waits) >= c["lock_min_samples"]:
        p90 = waits[min(len(waits) - 1, int(len(waits) * 0.9))]
        if p90 > c["lock_wait_p90_min"] * 60:
            add(
                "lock_contention",
                "amber",
                "Merge lock contention",
                f"lock wait p90 {_m(p90)} over the last hour",
            )

    # Sweep overdue (only for projects that sweep at all).
    if ctx.get("has_sweeps"):
        gap = (c["sweep_gap_empty_min"] if ready == 0 else c["sweep_gap_min"]) + c[
            "sweep_grace_min"
        ]
        ls = ctx.get("last_sweep_start") or ctx["start"]
        if now - ls >= gap * 60:
            add(
                "sweep_overdue",
                "amber",
                "Sweep overdue",
                f"no sweep started for {_m(now - ls)}",
                ls,
            )

    # Coordinator silent.
    lc = ctx.get("coordinator_last") or ctx["start"]
    if now - lc >= c["coordinator_silent_min"] * 60:
        add(
            "coordinator_silent",
            "red",
            "Coordinator silent",
            f"no coordinator step or board post for {_m(now - lc)}",
            lc,
        )

    # Main red.
    if ctx.get("main_red"):
        r = ctx["main_red"]
        add(
            "main_red",
            "red",
            "Main is red",
            f"the full check failed on main after landing {r.get('sha') or ''} (#{r.get('issue')}) "
            "and nothing landed since",
            r.get("t"),
        )

    # Telemetry gap (live runs only).
    if ctx.get("live"):
        lc_ = ctx.get("last_collect")
        nd = ctx.get("last_new_data")
        if lc_ and ctx["wall"] - lc_ >= c["telemetry_gap_min"] * 60:
            add(
                "telemetry_gap",
                "red",
                "Collector stopped",
                f"nothing collected for {_m(ctx['wall'] - lc_)}",
                lc_,
            )
        elif (
            nd and now - nd >= c["telemetry_gap_min"] * 60 and ctx.get("members_alive")
        ):
            add(
                "telemetry_gap",
                "amber",
                "Telemetry gap",
                f"no new data from any source for {_m(now - nd)}",
                nd,
            )

    order = {"red": 0, "amber": 1}
    return sorted(out, key=lambda a: (order[a["level"]], a["id"]))
