"""The CLI: report, compare and the HTTP server, on the fixture and the demo data."""

import io
import json
import pathlib
import re
import shutil
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from contextlib import redirect_stdout
from http.server import ThreadingHTTPServer

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import demo  # noqa: E402
import metrics  # noqa: E402
import store  # noqa: E402
import swarm_dash  # noqa: E402

FIXTURE = HERE / "fixtures" / "run-basic"


def embedded(html):
    m = re.search(
        r'<script id="embedded" type="application/json">(.*?)</script>', html, re.S
    )
    return json.loads(m.group(1))


class Static(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = pathlib.Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def run_cli(self, *argv):
        with redirect_stdout(io.StringIO()) as out:
            swarm_dash.main(list(argv))
        return out.getvalue()

    def test_report_is_self_contained(self):
        out = self.d / "r.html"
        self.run_cli("report", str(FIXTURE), "-o", str(out))
        html = out.read_text()
        st = embedded(html)
        self.assertTrue(st["meta"]["report"])
        self.assertEqual(st["flow"]["closed"], 3)
        self.assertNotRegex(html, r'(src|href)="https?://')  # no CDN, no web fonts
        self.assertNotIn("</script><", json.dumps(st))

    def test_report_without_board_text(self):
        out = self.d / "r.html"
        self.run_cli("report", str(FIXTURE), "--no-board-text", "-o", str(out))
        self.assertNotIn("You are `reviewer`", out.read_text())

    def test_compare(self):
        other = self.d / "run-b"
        shutil.copytree(FIXTURE, other)
        run = json.loads((other / "run.json").read_text())
        run.update(id="run-b", title="second run")
        (other / "run.json").write_text(json.dumps(run))
        out = self.d / "c.html"
        self.run_cli("compare", str(FIXTURE), str(other), "-o", str(out))
        data = embedded(out.read_text())
        self.assertEqual(
            [r["title"] for r in data["compare"]], ["fixture swarm", "second run"]
        )

    def test_demo_has_every_panel(self):
        d = demo.generate(self.d / "demo", end=1800000000 + 86400)
        st = metrics.state(store.load(d), wall=0, prices=swarm_dash.load_prices(None))
        self.assertTrue(st["meta"]["live"])
        self.assertGreater(st["flow"]["closed"], 10)
        self.assertGreater(st["merge"]["conflicts"], 0)
        self.assertTrue(st["quality"]["ux"]["available"])
        self.assertTrue(st["alerts"])
        posts = st["board"]["messages"]
        self.assertEqual([p["t"] for p in posts], sorted(p["t"] for p in posts))


class Server(unittest.TestCase):
    def test_endpoints(self):

        class A:
            prices = None
            config = None
            no_board_text = False

        def get_state():
            return swarm_dash.state_of(FIXTURE, A)

        srv = ThreadingHTTPServer(
            ("127.0.0.1", 0),
            swarm_dash.handler(get_state, lambda rid: None, lambda: []),
        )
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{srv.server_address[1]}"
        try:
            page = urllib.request.urlopen(base + "/").read().decode()
            self.assertIn("swarm-dash", page)
            st = json.loads(urllib.request.urlopen(base + "/api/state").read())
            for k in (
                "meta",
                "health",
                "alerts",
                "timeline",
                "graph",
                "flow",
                "merge",
                "board",
                "cost",
                "quality",
                "scorecard",
            ):
                self.assertIn(k, st)
            self.assertEqual(
                json.loads(urllib.request.urlopen(base + "/api/runs").read()), []
            )
            with self.assertRaises(urllib.error.HTTPError) as e:
                urllib.request.urlopen(base + "/api/run/nope")
            self.assertEqual(e.exception.code, 404)
        finally:
            srv.shutdown()
            srv.server_close()

    def test_no_swarm_yet_is_503(self):
        srv = ThreadingHTTPServer(
            ("127.0.0.1", 0),
            swarm_dash.handler(lambda: None, lambda rid: None, lambda: []),
        )
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            with self.assertRaises(urllib.error.HTTPError) as e:
                urllib.request.urlopen(
                    f"http://127.0.0.1:{srv.server_address[1]}/api/state"
                )
            self.assertEqual(e.exception.code, 503)
            self.assertIn("no swarm found", json.loads(e.exception.read())["error"])
        finally:
            srv.shutdown()
            srv.server_close()


if __name__ == "__main__":
    unittest.main()
