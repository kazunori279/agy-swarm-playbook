"""Health rules on hand-built contexts: each rule fires on its threshold and not below it."""

import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

import health  # noqa: E402

NOW = 1800010000


def ctx(**kw):
    base = {
        "now": NOW,
        "wall": NOW,
        "start": NOW - 4 * 3600,
        "slug": "example/hello",
        "live": False,
        "ready": 0,
        "last_landing": NOW - 60,
        "approved_unmerged": {},
        "claims_open": [],
        "workers": [],
        "quota_recent": 0,
        "agents_alive": 3,
        "members_alive": 3,
        "attempts_1h": 0,
        "conflicts_1h": 0,
        "lock_waits_1h": [],
        "has_sweeps": False,
        "last_sweep_start": None,
        "coordinator_last": NOW - 60,
        "main_red": None,
        "last_collect": None,
        "last_new_data": None,
    }
    base.update(kw)
    return base


def ids(c, cfg=None):
    return [a["id"] for a in health.evaluate(c, cfg)]


def worker(name, **kw):
    w = {
        "name": name,
        "role": "worker",
        "killed": False,
        "has_claim": False,
        "last_step": NOW - 60,
        "added": NOW - 3600,
        "landed": 0,
    }
    w.update(kw)
    return w


class Rules(unittest.TestCase):
    def test_quiet_swarm_has_no_alerts(self):
        self.assertEqual(ids(ctx()), [])

    def test_queue_stalled(self):
        self.assertEqual(ids(ctx(ready=3, last_landing=NOW - 3599)), [])
        self.assertEqual(ids(ctx(ready=3, last_landing=NOW - 3600)), ["queue_stalled"])
        self.assertEqual(
            ids(ctx(ready=0, last_landing=NOW - 7200)), []
        )  # nothing to land
        # no landing yet: counted from the run start
        self.assertEqual(ids(ctx(ready=2, last_landing=None)), ["queue_stalled"])

    def test_approved_not_merged(self):
        a = health.evaluate(ctx(approved_unmerged={12: NOW - 1800, 13: NOW - 1700}))
        self.assertEqual([x["id"] for x in a], ["approved_unmerged:12"])
        self.assertEqual(a[0]["link"], "https://github.com/example/hello/issues/12")

    def test_stale_claim(self):
        c = ctx(
            claims_open=[
                {
                    "issue": 4,
                    "worker": "dev-1",
                    "t": NOW - 2700,
                    "reviewed_since": False,
                },
                {
                    "issue": 5,
                    "worker": "dev-2",
                    "t": NOW - 9000,
                    "reviewed_since": True,
                },
                {
                    "issue": 6,
                    "worker": "dev-3",
                    "t": NOW - 2600,
                    "reviewed_since": False,
                },
            ]
        )
        self.assertEqual(ids(c), ["stale_claim:4"])

    def test_idle_workers_only_while_work_is_ready(self):
        ws = [
            worker("dev-1", last_step=NOW - 600),
            worker("dev-2", last_step=NOW - 599),
            worker("dev-3", last_step=NOW - 3000, has_claim=True),
            worker("reviewer", role="reviewer", last_step=NOW - 3000),
            worker("dev-4", last_step=NOW - 3000, killed=True),
        ]
        a = health.evaluate(ctx(ready=2, workers=ws))
        self.assertEqual([x["id"] for x in a], ["idle_workers"])
        self.assertIn("dev-1", a[0]["detail"])
        self.assertNotIn("dev-2", a[0]["detail"])
        self.assertEqual(ids(ctx(ready=0, workers=ws)), [])

    def test_retire(self):
        ws = [
            worker("dev-1", landed=5),
            worker("dev-2", landed=4),
            worker("dev-3", landed=7, killed=True),
        ]
        self.assertEqual(ids(ctx(workers=ws)), ["retire:dev-1"])

    def test_ramp_and_team_cap(self):
        self.assertEqual(ids(ctx(quota_recent=4)), [])
        self.assertEqual(ids(ctx(quota_recent=5)), ["ramp_blocked"])
        self.assertEqual(ids(ctx(agents_alive=30)), [])
        self.assertEqual(ids(ctx(agents_alive=31)), ["team_cap"])

    def test_conflict_rate(self):
        self.assertEqual(
            ids(ctx(attempts_1h=3, conflicts_1h=3)), []
        )  # too few attempts
        self.assertEqual(ids(ctx(attempts_1h=10, conflicts_1h=3)), [])
        self.assertEqual(ids(ctx(attempts_1h=10, conflicts_1h=4)), ["conflict_rate"])

    def test_lock_contention(self):
        self.assertEqual(ids(ctx(lock_waits_1h=[700, 700])), [])
        self.assertEqual(ids(ctx(lock_waits_1h=[10, 20, 700])), ["lock_contention"])
        self.assertEqual(ids(ctx(lock_waits_1h=[10] * 9 + [700])), ["lock_contention"])
        self.assertEqual(ids(ctx(lock_waits_1h=[10] * 19 + [700])), [])

    def test_sweep_overdue(self):
        self.assertEqual(
            ids(ctx(has_sweeps=False, last_sweep_start=NOW - 9 * 3600)), []
        )
        self.assertEqual(
            ids(ctx(has_sweeps=True, ready=3, last_sweep_start=NOW - 99 * 60)), []
        )
        self.assertEqual(
            ids(ctx(has_sweeps=True, ready=3, last_sweep_start=NOW - 100 * 60)),
            ["sweep_overdue"],
        )
        self.assertEqual(
            ids(ctx(has_sweeps=True, ready=0, last_sweep_start=NOW - 50 * 60)),
            ["sweep_overdue"],
        )

    def test_coordinator_silent(self):
        self.assertEqual(ids(ctx(coordinator_last=NOW - 2699)), [])
        self.assertEqual(ids(ctx(coordinator_last=NOW - 2700)), ["coordinator_silent"])

    def test_main_red(self):
        a = health.evaluate(
            ctx(main_red={"t": NOW - 100, "issue": 7, "sha": "abc1234"})
        )
        self.assertEqual([(x["id"], x["level"]) for x in a], [("main_red", "red")])
        self.assertIn("abc1234", a[0]["detail"])

    def test_telemetry_gap_only_when_live(self):
        self.assertEqual(ids(ctx(live=False, last_collect=NOW - 3600)), [])
        a = health.evaluate(ctx(live=True, last_collect=NOW - 600))
        self.assertEqual([(x["id"], x["level"]) for x in a], [("telemetry_gap", "red")])
        a = health.evaluate(
            ctx(live=True, last_collect=NOW - 30, last_new_data=NOW - 700)
        )
        self.assertEqual(
            [(x["id"], x["level"]) for x in a], [("telemetry_gap", "amber")]
        )
        self.assertEqual(
            ids(
                ctx(
                    live=True,
                    last_collect=NOW - 30,
                    last_new_data=NOW - 700,
                    members_alive=0,
                )
            ),
            [],
        )

    def test_config_overrides_and_order(self):
        c = ctx(
            quota_recent=3, main_red={"t": NOW, "issue": 1}, coordinator_last=NOW - 4000
        )
        self.assertEqual(
            ids(c, {"quota_max": 3}), ["coordinator_silent", "main_red", "ramp_blocked"]
        )


if __name__ == "__main__":
    unittest.main()
