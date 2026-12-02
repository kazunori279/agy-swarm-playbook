#!/usr/bin/env python3
"""swarm-dash: watch an agy swarm that follows the swarm playbook.

  swarm_dash.py serve   [--port 8790] [--host 127.0.0.1]   collect and serve the live page
  swarm_dash.py collect [--once]                           collect only (prints the state with --once)
  swarm_dash.py report  RUN -o report.html                 one self-contained HTML file
  swarm_dash.py compare RUN RUN ... -o compare.html        several runs side by side
  swarm_dash.py runs                                       list archived runs

Sources (all optional, auto-discovered): agy's files under --agy-home, the swarm event log
written by land.sh/claim.sh/ux_sweep.py, GitHub through `gh`, `git log` of main, and the
ux.jsonl / deploy.jsonl feeds. Data stays on this machine; the server binds 127.0.0.1.
Standard library only.
"""

import argparse
import json
import os
import pathlib
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import collect  # noqa: E402
import demo  # noqa: E402
import metrics  # noqa: E402
import store  # noqa: E402

PAGE = HERE / "web" / "index.html"
PLACEHOLDER = '<script id="embedded" type="application/json">null</script>'


def load_prices(path):
    p = pathlib.Path(path) if path else HERE / "prices.json"
    try:
        return json.loads(p.read_text())
    except (OSError, ValueError) as e:
        print(f"prices: {e} (cost shows tokens only)", file=sys.stderr)
        return {}


def load_config(arg):
    if not arg:
        return {}
    p = pathlib.Path(arg).expanduser()
    return json.loads(p.read_text() if p.exists() else arg)


def state_of(run_dir, a):
    S = store.load(run_dir)
    return metrics.state(
        S,
        wall=time.time(),
        prices=load_prices(a.prices),
        cfg=load_config(a.config),
        board_text=not a.no_board_text,
    )


def embed(data):
    html = PAGE.read_text()
    blob = json.dumps(data, separators=(",", ":")).replace("</", "<\\/")
    return html.replace(
        PLACEHOLDER, f'<script id="embedded" type="application/json">{blob}</script>', 1
    )


def make_collector(a, log=None):
    return collect.Collector(
        repo_dir=a.repo,
        agy_home=a.agy_home,
        conversation=a.conversation,
        slug=a.slug,
        events=a.events,
        ux=a.ux,
        deploy=a.deploy,
        use_github=not a.no_github,
        log=log,
    )


class Live:
    """The collector loop of `serve` and `collect`: every 30 s, plus one sample per minute."""

    def __init__(self, a):
        self.a = a
        self.c = make_collector(a, log=self.log if a.verbose else None)
        self.run_dir = None
        self.lock = threading.Lock()
        self.last_sample = 0.0

    def log(self, msg):
        print(time.strftime("%H:%M:%S"), msg, file=sys.stderr, flush=True)

    def tick(self):
        with self.lock:
            try:
                d = self.c.collect_once()
            except Exception as e:  # keep serving what we have
                self.log(f"collect failed: {type(e).__name__}: {e}")
                return
            if d is None:
                return
            self.run_dir = d
            if time.time() - self.last_sample >= 60:
                self.last_sample = time.time()
                try:
                    store.append_jsonl(
                        d / "samples.jsonl", [metrics.sample(state_of(d, self.a))]
                    )
                except Exception as e:  # noqa: BLE001
                    self.log(f"sample failed: {e}")

    def loop(self):
        while True:
            self.tick()
            time.sleep(collect.INTERVAL_S)


def handler(get_state, get_run, list_runs):
    class H(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def send(self, code, body, ctype):
            data = body if isinstance(body, bytes) else body.encode()
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            path = self.path.split("?", 1)[0]
            try:
                if path == "/":
                    self.send(200, PAGE.read_bytes(), "text/html; charset=utf-8")
                elif path == "/api/state":
                    st = get_state()
                    if st is None:
                        self.send(
                            503,
                            json.dumps(
                                {
                                    "error": "no swarm found yet: start /swarm, or pass --agy-home, --repo or --conversation"
                                }
                            ),
                            "application/json",
                        )
                    else:
                        self.send(200, json.dumps(st), "application/json")
                elif path == "/api/runs":
                    self.send(200, json.dumps(list_runs()), "application/json")
                elif path.startswith("/api/run/"):
                    st = get_run(path[len("/api/run/") :])
                    self.send(
                        200 if st else 404,
                        json.dumps(st or {"error": "no such run"}),
                        "application/json",
                    )
                else:
                    self.send(404, "not found", "text/plain")
            except Exception as e:  # one bad request must not stop the server
                self.send(
                    500,
                    json.dumps({"error": f"{type(e).__name__}: {e}"}),
                    "application/json",
                )

    return H


def cmd_serve(a):
    if a.demo:
        d = pathlib.Path(tempfile.mkdtemp(prefix="swarm-dash-demo-"))
        demo.generate(d, end=time.time())
        get_dir = lambda: d  # noqa: E731
        print(f"demo data (synthetic) in {d}")
    elif a.run:
        d = store.find_run(a.run)
        get_dir = lambda: d  # noqa: E731
    else:
        live = Live(a)
        threading.Thread(target=live.loop, daemon=True).start()
        get_dir = lambda: live.run_dir  # noqa: E731
    cache = {"t": 0, "st": None, "dir": None}

    def get_state():
        d = get_dir()
        if d is None:
            return None
        if time.time() - cache["t"] > 5 or cache["dir"] != d:
            cache.update(t=time.time(), st=state_of(d, a), dir=d)
        return cache["st"]

    def get_run(rid):
        for d, run in store.list_runs():
            if d.name == rid:
                return state_of(d, a)
        return None

    def list_runs():
        return [
            {
                "id": d.name,
                "title": run.get("title"),
                "start": run.get("start"),
                "repo": run.get("repo"),
            }
            for d, run in store.list_runs()
        ]

    if a.host not in ("127.0.0.1", "localhost", "::1"):
        print(
            f"warning: serving on {a.host}; the page shows board messages to anyone who can reach it",
            file=sys.stderr,
        )
    srv = ThreadingHTTPServer((a.host, a.port), handler(get_state, get_run, list_runs))
    print(f"swarm-dash on http://{a.host}:{srv.server_address[1]}/", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


def cmd_collect(a):
    live = Live(a)
    if a.once:
        live.tick()
        if live.run_dir is None:
            sys.exit(
                "no swarm found: start /swarm, or pass --agy-home, --repo or --conversation"
            )
        st = state_of(live.run_dir, a)
        print(
            json.dumps(
                st
                if a.full
                else {
                    k: st[k]
                    for k in ("meta", "sources", "health", "alerts", "scorecard")
                },
                indent=1,
            )
        )
        print(f"run store: {live.run_dir}", file=sys.stderr)
        return
    print(f"collecting every {collect.INTERVAL_S} s (Ctrl-C to stop)", flush=True)
    try:
        live.loop()
    except KeyboardInterrupt:
        pass


def run_dir_for(ref, a):
    if ref == "demo":
        d = pathlib.Path(tempfile.mkdtemp(prefix="swarm-dash-demo-"))
        return demo.generate(d, end=time.time())
    return store.find_run(ref)


def cmd_report(a):
    st = state_of(run_dir_for(a.run, a), a)
    st["meta"]["report"] = True
    pathlib.Path(a.output).write_text(embed(st))
    print(f"wrote {a.output}")


def cmd_compare(a):
    runs = [metrics.compare_summary(state_of(run_dir_for(r, a), a)) for r in a.runs]
    pathlib.Path(a.output).write_text(
        embed(
            {"compare": runs, "meta": {"title": "swarm-dash: compare", "report": True}}
        )
    )
    print(f"wrote {a.output}")


def cmd_runs(a):
    rows = store.list_runs()
    if not rows:
        print(f"no runs under {store.CACHE}")
    for d, run in rows:
        start = time.strftime("%Y-%m-%d %H:%M", time.localtime(run.get("start") or 0))
        print(f"{d.name}\t{start}\t{run.get('title') or ''}\t{run.get('repo') or ''}")


def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="swarm_dash.py", description=__doc__.split("\n\n")[0]
    )
    sub = ap.add_subparsers(dest="cmd", required=True)
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument(
        "--repo", default=".", help="the project's working copy (default: .)"
    )
    common.add_argument(
        "--agy-home",
        help="agy's antigravity-cli dir, or a HOME containing it (default: ~/.gemini/antigravity-cli)",
    )
    common.add_argument(
        "--conversation",
        help="the coordinator's conversation id (default: the newest swarm of this repository)",
    )
    common.add_argument(
        "--slug", help="OWNER/NAME on GitHub (default: from the origin remote)"
    )
    common.add_argument(
        "--events",
        help="the event log (default: $SWARM_EVENTS or ~/.cache/agy-swarm/<repo key>/events.jsonl)",
    )
    common.add_argument(
        "--ux", help="UX score feed (default: <repo>/.agents/swarm/ux.jsonl)"
    )
    common.add_argument(
        "--deploy", help="deploy feed (default: <repo>/.agents/swarm/deploy.jsonl)"
    )
    common.add_argument(
        "--no-github", action="store_true", help="do not call the GitHub API"
    )
    common.add_argument(
        "--prices", help="price table (default: prices.json next to this script)"
    )
    common.add_argument(
        "--config",
        help="alert thresholds as JSON or a JSON file, e.g. '{\"stale_claim_min\": 60}'",
    )
    common.add_argument(
        "--no-board-text",
        action="store_true",
        help="show board signals only, not message bodies",
    )
    common.add_argument("-v", "--verbose", action="store_true")
    s = sub.add_parser("serve", parents=[common], help="collect and serve the page")
    s.add_argument("--port", type=int, default=8790)
    s.add_argument("--host", default="127.0.0.1")
    s.add_argument("--run", help="serve an archived run instead of collecting")
    s.add_argument("--demo", action="store_true", help="serve synthetic demo data")
    s.set_defaults(fn=cmd_serve)
    s = sub.add_parser("collect", parents=[common], help="collect into the run store")
    s.add_argument(
        "--once", action="store_true", help="collect once and print a summary"
    )
    s.add_argument(
        "--full", action="store_true", help="with --once, print the whole state"
    )
    s.set_defaults(fn=cmd_collect)
    s = sub.add_parser(
        "report", parents=[common], help="write one run as a self-contained HTML file"
    )
    s.add_argument("run", help="run id, unique prefix, run directory, or 'demo'")
    s.add_argument("-o", "--output", default="swarm-report.html")
    s.set_defaults(fn=cmd_report)
    s = sub.add_parser(
        "compare", parents=[common], help="write several runs side by side"
    )
    s.add_argument("runs", nargs="+")
    s.add_argument("-o", "--output", default="swarm-compare.html")
    s.set_defaults(fn=cmd_compare)
    s = sub.add_parser("runs", parents=[common], help="list archived runs")
    s.set_defaults(fn=cmd_runs)
    a = ap.parse_args(argv)
    a.fn(a)


if __name__ == "__main__":
    main()
