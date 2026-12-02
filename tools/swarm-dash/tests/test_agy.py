"""agy file readers on synthetic files."""

import pathlib
import sqlite3
import sys
import tempfile
import unittest

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))

import agy  # noqa: E402
import synth  # noqa: E402


class Parse(unittest.TestCase):
    def test_times_are_utc(self):
        self.assertEqual(agy.parse_time("2027-01-15 08:00:00"), 1800000000)
        self.assertEqual(agy.parse_time("2027-01-15T08:00:00Z"), 1800000000)
        self.assertIsNone(agy.parse_time("not a time"))
        self.assertIsNone(agy.parse_time(None))

    def test_board_post(self):
        p = agy.board_post(
            '{"seq": 3, "agent": "dev-1", "text": "[merged] #2", "time": "2027-01-15 08:00:30", "request_id": "x"}'
        )
        self.assertEqual(
            p,
            {
                "seq": 3,
                "t": 1800000030,
                "agent": "dev-1",
                "kind": None,
                "text": "[merged] #2",
            },
        )
        self.assertIsNone(agy.board_post("{bad"))
        self.assertIsNone(agy.board_post('{"no": "seq"}'))

    def test_steps(self):
        t = "2027-01-15T08:00:00Z"
        self.assertEqual(
            agy.step(
                synth.step(
                    1,
                    t,
                    "PLANNER_RESPONSE",
                    model="m",
                    input_tokens="12",
                    cache_read_tokens="3",
                    output_tokens=4,
                )
            ),
            (1800000000, "model", "m", 12, 3, 4),
        )
        self.assertEqual(
            agy.step(
                synth.step(1, t, "ERROR_MESSAGE", error="RESOURCE_EXHAUSTED (code 429)")
            )[1],
            "quota",
        )
        self.assertEqual(
            agy.step(synth.step(1, t, "ERROR_MESSAGE", error="stream idle timeout"))[1],
            "other",
        )
        self.assertEqual(
            agy.step(synth.step(1, t, "USER_INPUT", content="hi"))[1], "user"
        )
        self.assertIsNone(agy.step('{"type": "GENERIC"}'))
        # a nested "type" inside content comes after the top-level fields and is ignored
        self.assertEqual(
            agy.step(
                synth.step(1, t, "GENERIC", content='{"type": "PLANNER_RESPONSE"}')
            )[1],
            "other",
        )


class Incremental(unittest.TestCase):
    def test_offsets_partial_lines_and_shrink(self):
        with tempfile.TemporaryDirectory() as d:
            f = pathlib.Path(d) / "x.jsonl"
            st = {}
            self.assertEqual(agy.read_new_lines(f, st), [])  # missing file
            f.write_bytes(b'{"a":1}\n{"b":')
            self.assertEqual(agy.read_new_lines(f, st), [b'{"a":1}'])
            with open(f, "ab") as fh:
                fh.write(b"2}\n")
            self.assertEqual(agy.read_new_lines(f, st), [b'{"b":2}'])
            self.assertEqual(agy.read_new_lines(f, st), [])
            f.write_bytes(b'{"c":3}\n')  # rewritten shorter
            self.assertEqual(agy.read_new_lines(f, st), [b'{"c":3}'])
            self.assertTrue(st.pop("reset"))


class Tokens(unittest.TestCase):
    def test_decode_and_skip_forked_calls(self):
        with tempfile.TemporaryDirectory() as d:
            db = pathlib.Path(d) / "w.db"
            synth.token_db(
                db,
                "w",
                [
                    ("gemini-4-argon-high", 10, 2, 30, 1, None),
                    ("gemini-4-argon-high", 5, 1, 0, 0, None),
                    ("other-model", 7, 7, 7, 7, "parent"),
                ],
            )
            got = agy.decode_tokens(db, "w")
            self.assertEqual(
                got,
                {
                    "gemini-4-argon-high": {
                        "calls": 2,
                        "input": 15,
                        "cache_read": 30,
                        "output": 3,
                        "thinking": 1,
                    }
                },
            )

    def test_layout_change_raises(self):
        with tempfile.TemporaryDirectory() as d:
            db = pathlib.Path(d) / "x.db"
            con = sqlite3.connect(db)
            con.execute(
                "create table gen_metadata (idx integer, data blob, size integer)"
            )
            con.execute("insert into gen_metadata values (0, ?, 0)", (b"\xff\xff\xff",))
            con.commit()
            con.close()
            with self.assertRaises(agy.TokenDecodeError):
                agy.decode_tokens(db)
            (pathlib.Path(d) / "notadb.db").write_bytes(b"garbage" * 100)
            with self.assertRaises(agy.TokenDecodeError):
                agy.decode_tokens(pathlib.Path(d) / "notadb.db")

    def test_protobuf(self):
        self.assertEqual(agy.pb_decode(synth.field(1, 150)), [(1, 150)])
        self.assertIsNone(agy.pb_decode(b"\x00"))


class Home(unittest.TestCase):
    def test_discovery_members_children(self):
        with tempfile.TemporaryDirectory() as d:
            home, coord, worker = synth.agy_home(pathlib.Path(d) / "h")
            self.assertEqual(agy.resolve_home(home), home.resolve())
            self.assertEqual(agy.discover(home, "/tmp/example-repo"), coord)
            self.assertEqual(
                agy.discover(home, "/elsewhere"), coord
            )  # falls back to the newest swarm
            self.assertEqual(agy.discover(pathlib.Path(d) / "empty"), None)
            self.assertIn("/tmp/example-repo", agy.workspaces(home, coord))
            m = agy.members(home, coord)
            self.assertEqual(m["dev-1"]["conversation_id"], worker)
            self.assertNotIn("workspace", m["coordinator"])  # paths are not kept
            self.assertEqual(
                agy.children(home, coord),
                {worker: "worker", "c0000000-0000-4000-8000-00000000000c": "workflow"},
            )
            self.assertEqual(
                agy.plan(home, coord)["groups"],
                [{"name": "Workers", "workers": ["dev-1"]}],
            )

    def test_resolve_home_from_a_home_dir(self):
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            (root / ".gemini/antigravity-cli/brain").mkdir(parents=True)
            self.assertEqual(
                agy.resolve_home(root), (root / ".gemini/antigravity-cli").resolve()
            )


if __name__ == "__main__":
    unittest.main()
