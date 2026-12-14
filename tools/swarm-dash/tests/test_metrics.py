"""Metrics on the hand-written fixture run (tests/fixtures/run-basic): a 89-minute run that
starts at T0 = 1800000000 with a coordinator, a reviewer and three workers. The expected
numbers below were worked out by hand from the fixture files."""

import copy
import json
import pathlib
import sys
import unittest

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import metrics  # noqa: E402
import store  # noqa: E402

T0 = 1800000000
FIXTURE = HERE / "fixtures" / "run-basic"
PRICES = {
    "models": {
        "gemini-4-neon": {"input": 4.0, "cache_read": 0.4, "output": 20.0},
        "gemini-4-hydrogen": {"input": 1.0, "cache_read": 0.1, "output": 5.0},
    }
}
WALL = T0 + 30 * 86400  # long after the run: it is shown as finished, at its last data


def state(S=None, **kw):
    return metrics.state(
        S or store.load(FIXTURE),
        wall=kw.pop("wall", WALL),
        prices=kw.pop("prices", PRICES),
        **kw,
    )


class RunWindow(unittest.TestCase):
    def test_finished_run_ends_at_its_last_data(self):
        st = state()
        self.assertFalse(st["meta"]["live"])
        self.assertEqual(
            st["meta"]["now"], T0 + 89 * 60
        )  # coordinator's last step minute 88
        self.assertEqual(st["health"]["elapsed_s"], 89 * 60)

    def test_live_when_collected_recently(self):
        S = store.load(FIXTURE)
        S["run"]["last_collect"] = T0 + 5400
        st = state(S, wall=T0 + 5400)
        self.assertTrue(st["meta"]["live"])
        self.assertEqual(st["meta"]["now"], T0 + 5400)

    def test_finished_after_hours_without_data(self):
        S = store.load(FIXTURE)
        S["run"]["last_collect"] = T0 + 9 * 3600
        st = state(S, wall=T0 + 9 * 3600)  # collector alive, swarm silent for 7.5 h
        self.assertFalse(st["meta"]["live"])


class Agents(unittest.TestCase):
    def test_running_and_alive(self):
        f = state()["flow"]
        # 120 conversation-minutes with a model call over a 90-minute window
        self.assertEqual(f["agent_hours"], 2.0)
        self.assertEqual(f["agents_avg"], round(120 / 90, 2))
        self.assertEqual(f["agents_peak"], 4)
        self.assertGreater(f["alive_avg"], f["agents_avg"])
        self.assertEqual(f["agents_10min"][0]["t"], T0)
        self.assertEqual(len(f["agents_10min"]), 9)


class Issues(unittest.TestCase):
    def test_closes_follow_reopen(self):
        f = state()["flow"]
        ns = [(p["t"] - T0, p["n"]) for p in f["closed_series"]]
        self.assertEqual(
            ns, [(0, 0), (1800, 1), (3600, 2), (4500, 1), (4800, 2), (5000, 3)]
        )
        self.assertEqual(f["closed"], 3)
        last = f["closed_series"][-1]
        self.assertEqual(
            (last["seed"], last["regression"], last["ux-found"]), (2, 1, 0)
        )

    def test_closes_fall_back_to_closed_at(self):
        S = store.load(FIXTURE)
        S["gh_events"] = []
        f = state(S)["flow"]
        self.assertEqual(f["closed"], 3)  # #1 4800, #2 3600, #7 5000

    def test_ready_follows_blockers_and_claims(self):
        h = state()["health"]
        self.assertEqual(
            h["ready"], 2
        )  # #4 (blocker #2 closed) and #6; #5 waits on open #3
        self.assertEqual(h["claimed"], 1)
        self.assertEqual(h["open"], 4)

    def test_spec_gap_issues_are_not_ready(self):
        S = copy.deepcopy(store.load(FIXTURE))
        six = next(i for i in S["issues"] if i["number"] == 6)
        six["labels"] = list(six.get("labels") or []) + ["spec-gap"]
        self.assertEqual(state(S)["health"]["ready"], 1)  # #4 only: #6 waits on the owner

    def test_gantt_and_claim_to_land(self):
        f = state()["flow"]
        rows = {r["issue"]: r for r in f["gantt"]}
        self.assertEqual(sorted(rows), [1, 2, 3])
        self.assertEqual(rows[2]["worker"], "dev-2")  # dev-3 lost the race for #2
        self.assertEqual(rows[1]["landed"], T0 + 1630)
        self.assertEqual(rows[3]["state"], "claimed")
        self.assertEqual(rows[3]["age_s"], 89 * 60 - 2400)
        self.assertEqual(f["claim_to_land_s"], {"p50": 1620.0, "p85": 1620.0, "n": 2})
        self.assertEqual(f["claim_races"], 1)
        self.assertAlmostEqual(f["review_coverage"], 0.667)

    def test_wip(self):
        w = {p["t"] - T0: p for p in state()["flow"]["wip"]}
        self.assertEqual(
            w[1200], {"t": T0 + 1200, "claimed": 0, "review": 1, "closed": 0}
        )
        self.assertEqual(w[3000]["claimed"] + w[3000]["review"], 2)  # #2 and #3


class Merge(unittest.TestCase):
    def test_from_events(self):
        m = state()["merge"]
        self.assertEqual(m["source"], "events")
        self.assertEqual((m["attempts"], m["landed"], m["conflicts"]), (3, 2, 1))
        self.assertEqual(m["conflict_rate"], 0.333)
        self.assertEqual(m["conflicts_by_stage"], {"before_check": 1})
        self.assertEqual(m["wait_s"]["values"], [20, 40])
        self.assertEqual(m["hold_s"]["values"], [30, 20])
        self.assertEqual(m["landings_per_hour"], [2, 0])
        self.assertEqual(m["recheck_failed"], 1)
        self.assertEqual(m["deploys"]["ok"], 1)
        self.assertEqual(m["deploys"]["failed"], 1)

    def test_branch_named_events_map_to_the_claimant(self):
        tl = state()["timeline"]
        self.assertEqual([l["worker"] for l in tl["lock"]], ["dev-1", "dev-2"])
        conflict = [m for m in tl["markers"] if m["kind"] == "conflict"]
        self.assertEqual(conflict[0]["member"], "dev-2")

    def test_git_fallback_without_event_log(self):
        S = store.load(FIXTURE)
        S["events"] = []
        m = state(S)["merge"]
        self.assertEqual(m["source"], "git")
        self.assertEqual(m["landed"], 3)
        self.assertIsNone(m["conflict_rate"])
        self.assertFalse(m["has_events"])

    def test_lock_holder_now(self):
        S = store.load(FIXTURE)
        S["events"].append(
            {
                "t": T0 + 5300,
                "kind": "lock_in",
                "issue": 3,
                "worker": "dev-3",
                "wait_s": 5,
            }
        )
        st = state(S)
        self.assertEqual(st["health"]["lock_holder"]["worker"], "dev-3")


class Board(unittest.TestCase):
    def test_tags_and_multi_line_posts(self):
        b = state()["board"]
        self.assertEqual(b["posts"], 12)
        self.assertEqual(b["by_tag"]["review"], 3)
        self.assertEqual(b["by_tag"]["brief"], 2)
        sig = metrics.signals(store.load(FIXTURE)["posts"])
        approvals = [
            (s["issue"], s["agent"])
            for s in sig
            if s["tag"] == "reviewed" and s["approve"]
        ]
        self.assertEqual(approvals, [(1, "reviewer"), (2, "reviewer"), (9, "reviewer")])
        self.assertEqual(b["review_queue"], [])

    def test_landed_red_clears_the_approval(self):
        posts = [
            {"t": T0, "seq": 1, "agent": "reviewer", "text": "[reviewed] #4 approve"},
            {"t": T0 + 60, "seq": 2, "agent": "dev-1", "text": "@coordinator [landed-red] #4 abc1234"},
        ]
        sig = metrics.signals(posts)
        self.assertEqual(sig[1]["tag"], "landed-red")
        st = metrics.review_state(sig, T0 + 3600)
        self.assertNotIn(4, st["approved"])  # no "approved, not merged" alert for #4
        self.assertNotIn(4, st["merged"])

    def test_only_open_blockers_block(self):
        S = copy.deepcopy(store.load(FIXTURE))
        six = next(i for i in S["issues"] if i["number"] == 6)
        six["blocked_by"] = [1, 99]  # #1 is closed, #99 is not an issue in this run
        self.assertEqual(state(S)["health"]["ready"], 2)  # #4 and #6

    def test_talk_and_hidden_text(self):
        b = state(board_text=False)["board"]
        self.assertTrue(b["text_hidden"])
        self.assertTrue(all("You are" not in m["text"] for m in b["messages"]))
        pairs = {(x["from"], x["to"]): x["n"] for x in b["talk"]}
        self.assertEqual(pairs[("dev-2", "coordinator")], 2)


class Cost(unittest.TestCase):
    def test_estimate_mixes_db_and_transcripts(self):
        c = state()["cost"]
        self.assertTrue(c["estimate"])
        self.assertEqual(c["source"], "mixed")
        # Worked out by hand from PRICES (made-up test prices, $ per 1M tokens; thinking is
        # priced as output).
        def usd(model, inp, cache, out):
            p = PRICES["models"][model]
            return (inp * p["input"] + cache * p["cache_read"] + out * p["output"]) / 1e6

        N, H = "gemini-4-neon", "gemini-4-hydrogen"
        coord = usd(N, 24000, 120000, 2400 + 600)  # tokens.json
        dev1 = usd(H, 68000, 340000, 10200 + 1000)  # tokens.json
        reviewer = 9 * usd(N, 500, 2000, 50)  # transcript rows
        dev2 = 32 * usd(H, 1500, 8000, 200)  # transcript rows
        dev3 = 9 * usd(H, 1000, 4000, 100)
        sweeps = 12 * usd(H, 800, 3000, 100)  # one DB failed to decode
        total = coord + dev1 + reviewer + dev2 + dev3 + sweeps
        self.assertEqual(c["usd"], round(total, 2))
        self.assertEqual(c["by_role"]["coordinator"]["usd"], round(coord, 2))
        self.assertEqual(c["by_role"]["reviewer"]["usd"], round(reviewer, 2))
        self.assertEqual(c["by_role"]["worker"]["usd"], round(dev1 + dev2 + dev3, 2))
        self.assertEqual(c["by_role"]["sweep"]["usd"], round(sweeps, 2))
        self.assertEqual(c["by_role"]["sweep"]["conversations"], 2)
        self.assertEqual(c["by_model"]["gemini-4-neon-high"]["usd"], round(coord + reviewer, 2))
        self.assertEqual(c["by_model"]["gemini-4-hydrogen-high"]["usd"], round(total - coord - reviewer, 2))
        self.assertEqual(c["coordinator_share"], round(coord / total, 4))
        self.assertEqual(c["share_basis"], "usd")
        self.assertAlmostEqual(c["usd_per_closed"], round(c["usd"] / 3, 2), places=2)
        self.assertAlmostEqual(c["burn"][-1]["usd"], c["usd"], places=1)

    def test_unknown_model_shows_tokens_only(self):
        st = state(prices={})
        c = st["cost"]
        self.assertFalse(c["priced"])
        self.assertIsNone(c["usd"])
        self.assertIsNone(c["usd_per_closed"])
        self.assertEqual(c["burn"], [])
        self.assertIsNone(st["health"]["usd"])
        self.assertEqual(st["health"]["tokens"], sum(c["tokens"].values()))
        self.assertEqual(c["unpriced_models"], ["gemini-4-hydrogen-high", "gemini-4-neon-high"])
        self.assertEqual(c["share_basis"], "tokens")
        self.assertGreater(c["coordinator_share"], 0)

    def test_price_prefix_match(self):
        P = {"models": {"gemini-4": {"input": 1}, "gemini-4-neon": {"input": 2}}}
        self.assertEqual(metrics.price_for(P, "gemini-4-neon-high")["input"], 2)
        self.assertEqual(metrics.price_for(P, "gemini-4-hydrogen")["input"], 1)
        self.assertIsNone(metrics.price_for(P, "other"))

    def test_no_tokens_at_all(self):
        S = store.load(FIXTURE)
        S["agents"], S["tokens"] = [], {}
        c = state(S)["cost"]
        self.assertFalse(c["available"])
        self.assertIsNone(state(S)["health"]["usd"])


class UX(unittest.TestCase):
    def test_time_to_80_uses_the_rolling_mean(self):
        q = state()["quality"]["ux"]
        self.assertEqual([p["mean"] for p in q["rolling3"]], [77.67, 81.67, 82.0])
        self.assertEqual(
            q["time_to_80_s"], 4000
        )  # mean(78, 85, 82) = 81.7; min of 3 would never reach 80
        self.assertEqual(q["last3"], 82.0)

    def test_needs_three_audits(self):
        q = metrics.ux_section([{"t": 1, "score": 90}, {"t": 2, "score": 95}], 0)
        self.assertIsNone(q["time_to_80_s"])
        self.assertEqual(q["last3"], 92.5)
        self.assertFalse(metrics.ux_section([], 0)["available"])


class Quality(unittest.TestCase):
    def test_reopens_and_sweeps(self):
        q = state()["quality"]
        self.assertEqual(q["reopened"], 1)
        self.assertEqual(q["reopen_rate"], 0.333)
        self.assertEqual((q["regressions_filed"], q["ux_found_filed"]), (1, 1))
        self.assertEqual(q["sweep_runs"], 1)
        self.assertEqual(
            q["per_sweep"], [{"sweep": "sweep-0905", "filed": 1, "fixed": 0}]
        )


class Members(unittest.TestCase):
    def test_roles_order_and_kill_times(self):
        tl = state()["timeline"]
        self.assertEqual(
            [m["name"] for m in tl["members"]],
            ["coordinator", "reviewer", "dev-1", "dev-2", "dev-3"],
        )
        roles = {m["name"]: m["role"] for m in tl["members"]}
        self.assertEqual(roles["reviewer"], "reviewer")
        killed = {m["name"]: m["killed_t"] for m in tl["members"]}
        self.assertEqual(killed["dev-2"], T0 + 3800)
        self.assertEqual(tl["members"][0]["color"], metrics.COORDINATOR_COLOR)
        self.assertEqual(sum(s["n"] for s in tl["sweep"]), 12)

    def test_killed_before_first_sight_uses_last_activity(self):
        S = store.load(FIXTURE)
        S["members_log"] = [
            r
            for r in S["members_log"]
            if not (r["name"] == "dev-2" and not r["killed"])
        ]
        tl = state(S)["timeline"]
        killed = {m["name"]: m["killed_t"] for m in tl["members"]}
        # the later of its last step (minute 62, so until T0 + 3780) and its last post (3700)
        self.assertEqual(killed["dev-2"], T0 + 3780)

    def test_health_strip_workers(self):
        h = state()["health"]
        self.assertEqual(
            (h["workers_active"], h["workers_waiting"], h["workers_killed"]), (1, 2, 1)
        )


class Stalls(unittest.TestCase):
    def test_unanswered_coordinator_mention(self):
        st = state()
        self.assertEqual(st["stalls"], [{"t": T0 + 1640, "seq": 5, "gap_s": 1360}])


class Scorecard(unittest.TestCase):
    def test_verdicts(self):
        sc = {s["n"]: s for s in state()["scorecard"]}
        self.assertEqual(sc[1]["verdict"], "not solved")  # avg 1.33 running agents
        self.assertEqual(sc[3]["verdict"], "not solved")  # main is red at the end
        self.assertEqual(sc[4]["verdict"], "solved")
        self.assertEqual(sc[5]["verdict"], "partly")  # one stall
        self.assertEqual(sc[6]["verdict"], "partly")  # 2 of 3 landed issues approved
        self.assertIn("1 of 3 attempts conflicted", sc[3]["measured"])

    def test_green_main_and_unknowns(self):
        S = store.load(FIXTURE)
        S["events"].append(
            {
                "t": T0 + 5100,
                "kind": "landed",
                "issue": 7,
                "worker": "dev-1",
                "sha": "ccc3333",
                "wait_s": 1,
            }
        )
        sc = {s["n"]: s for s in state(S)["scorecard"]}
        self.assertEqual(sc[3]["verdict"], "partly")  # 1 of 3 attempts conflicted
        S["events"], S["agents"], S["tokens"] = [], [], {}
        sc = {s["n"]: s for s in state(S)["scorecard"]}
        self.assertEqual(
            (sc[1]["verdict"], sc[2]["verdict"], sc[3]["verdict"], sc[5]["verdict"]),
            ("unknown", "unknown", "unknown", "unknown"),
        )


class Shape(unittest.TestCase):
    SECTIONS = (
        "version",
        "meta",
        "sources",
        "health",
        "alerts",
        "samples",
        "timeline",
        "graph",
        "flow",
        "merge",
        "board",
        "cost",
        "quality",
        "stalls",
        "scorecard",
        "config",
    )

    def test_every_section_and_json(self):
        st = state()
        self.assertEqual(set(st), set(self.SECTIONS))
        json.dumps(st)

    def test_empty_store_does_not_crash(self):
        st = metrics.state({"run": {"start": T0}}, wall=T0 + 60)
        self.assertEqual(set(st), set(self.SECTIONS))
        self.assertEqual(st["flow"]["closed"], 0)
        self.assertIsNone(st["health"]["ready"])

    def test_sample_and_compare(self):
        st = state()
        s = metrics.sample(st)
        self.assertEqual(s["t"], st["meta"]["now"])
        self.assertIn("main_red", s["alerts"])
        c = metrics.compare_summary(st)
        self.assertEqual(c["kpi"]["closed"], 3)
        self.assertEqual(c["closed"][-1], [round(5000 / 3600, 3), 3])
        self.assertEqual(len(c["scorecard"]), 6)

    def test_store_is_not_modified(self):
        S = store.load(FIXTURE)
        before = copy.deepcopy(S)
        state(S)
        self.assertEqual(S, before)


if __name__ == "__main__":
    unittest.main()
