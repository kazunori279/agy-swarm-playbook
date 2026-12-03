# swarm-dash

A local dashboard for a swarm that follows the swarm playbook: is it alive and
unblocked right now, is work flowing, and what is it costing. Python 3.10+
standard library only; it calls `gh` and `git`, which the playbook needs anyway.

```bash
python3 tools/swarm-dash/swarm_dash.py serve --repo ~/hello-swarm      # then open http://127.0.0.1:8790/
python3 tools/swarm-dash/swarm_dash.py serve --demo                    # synthetic data, no swarm needed
```

Start `serve` before a long run and leave it running: it archives the board,
members and token counts as it goes, because agy deletes old conversations
(about 500 per home).

## Commands

| Command | What it does |
|---|---|
| `serve [--port 8790] [--host 127.0.0.1]` | Collect every 30 s and serve the page; the page polls every 15 s |
| `serve --run RUN` | Serve an archived run without collecting |
| `serve --demo` | Serve a synthetic three-hour run |
| `collect [--once] [--full]` | Collect only; `--once` prints a summary (or the whole state) |
| `report RUN -o report.html` | One self-contained HTML file (no network needed to open it) |
| `compare RUN RUN ... -o compare.html` | Several runs on one set of charts, by hours since each start |
| `runs` | List archived runs |

`RUN` is a run id, a unique prefix of one, a run directory, or `demo`.

Options shared by all commands:

| Option | Default |
|---|---|
| `--repo DIR` | `.`: the project's working copy (its `origin` names the GitHub repository and the run store) |
| `--agy-home DIR` | `~/.gemini/antigravity-cli`; a `HOME` that contains `.gemini/antigravity-cli` works too |
| `--conversation ID` | the newest swarm whose workspace is `--repo`, else the newest swarm in the agy home |
| `--slug OWNER/NAME` | from the `origin` URL |
| `--events FILE` | `$SWARM_EVENTS`, else `~/.cache/agy-swarm/<repo key>/events.jsonl` |
| `--ux FILE`, `--deploy FILE` | `<repo>/.agents/swarm/ux.jsonl`, `<repo>/.agents/swarm/deploy.jsonl` |
| `--no-github` | poll GitHub |
| `--prices FILE` | `prices.json` next to the script |
| `--config JSON` | alert thresholds, inline or a file: `--config '{"stale_claim_min": 60}'` |
| `--no-board-text` | show board signals only, not message bodies |

To point it at another machine's run (for example a copy of a swarm's agy home),
pass `--agy-home` and `--conversation`, and `--repo` for a working copy of the
project, or `--no-github` to skip GitHub.

## What it reads

Each source is read on its own. One that fails turns red under Sources on the
Overview tab; the others keep working.

| Source | Where | Gives |
|---|---|---|
| Swarm board, members, plan | `<agy home>/brain/<coordinator>/.system_generated/swarm/` | posts and their `[review]`/`[reviewed]`/`[merged]`/`[idle]`/`[retire]` signals, members, kills, groups |
| Transcripts | `<agy home>/brain/<conversation>/.system_generated/logs/transcript.jsonl`, read by byte offset | model calls per minute (agents at once), quota errors (429), tokens per call |
| Token DBs | `<agy home>/conversations/<conversation>.db` | tokens per call, thinking included (undocumented format; see Limits) |
| Event log | `~/.cache/agy-swarm/<repo key>/events.jsonl` | landing attempts, conflicts, lock wait and hold, claims, sweeps |
| GitHub | `gh api repos/<r>/issues`, `.../issues/events`, every 60 s with ETags | open, claimed, ready and closed issues, reopens, labels, `Found by:` tags |
| git | a private bare mirror of `origin` under the run store | first-parent commits on `main` and the issues they fix |
| Optional feeds | `ux.jsonl`, `deploy.jsonl` | UX scores, deploys |

The repo key is the first 12 hex digits of the SHA-1 of the `origin` URL, the
same key `land.sh` uses for its merge lock.

## The event log

`land.sh`, `claim.sh` and `ux_sweep.py` append one JSON line per event. It is on
by default; `export SWARM_EVENTS=/dev/null` turns it off, and any other path moves
it. Writing never changes a script's output or exit code. Every line has:

| Field | Meaning |
|---|---|
| `t` | Unix time in seconds |
| `kind` | the event, below |
| `issue` | the issue number, or `null` (sweeps) |
| `worker` | `$SWARM_WORKER`, else the current branch (`issue-12`, which swarm-dash maps to the claimant) |

| Script | `kind` | Extra fields |
|---|---|---|
| `claim.sh` | `claim_won`, `claim_lost` | `claimed_for`; `holder` (who kept it) |
| `land.sh` | `land_start` | `fast` (true with `--fast`) |
| | `check_failed` | `stage`: `full` (before the lock) or `in_lock` |
| | `conflict` | `stage`: `before_check` or `in_lock` |
| | `lock_wait_timeout` | `wait_s` |
| | `lock_in`, `lock_out` | `wait_s` (asked to acquired); `held_s` |
| | `landed`, `recheck_failed` | `sha`; `landed` also has `wait_s` |
| `ux_sweep.py` | `sweep_start` | `agents`, `ready`, `seeds_open` |
| | `sweep_skipped` | `reason` |
| | `sweep_filed` | `issues` (numbers), `minutes` |

## Optional feeds

One JSON object per line; extra fields are ignored.

```
ux.jsonl      {"t": 1767225600, "score": 82.5, "sha": "abc1234", "findings": 3}    score 0-100, one line per audit
deploy.jsonl  {"t": 1767225600, "sha": "abc1234", "ok": true}
```

## Metrics

| Metric | Definition |
|---|---|
| Agents running | conversations (coordinator, members, sweep agents) with at least one model call in a minute; charted as 10-minute means. avg = mean over every minute of the run, max = highest 10-minute mean |
| Agents alive | conversations whose first-to-last transcript step spans the minute (the rule behind the blog's "avg 10.8, max 38"); shown dashed next to running |
| Agent hours | running minutes / 60 |
| Closed issues | closed during the run, by GitHub close and reopen events; a reopened issue drops out until it closes again. Kinds: owner-request, regression, ux-found, else seed |
| Ready | open, no `claimed:` label, every `Blocked by:` issue closed (the `ready.sh` rule) |
| Landings | `landed` events when the event log has landing attempts, else first-parent commits on `main` that fix an issue |
| Conflict rate | `conflict` / `land_start` events |
| Lock wait, hold | `lock_in.wait_s`, `lock_out.held_s` |
| Claim to land | first claim (label event or `claim_won`) to the landing, else the close; p50 and p85 |
| Review coverage | share of landed issues with a `[reviewed] #N approve` post |
| Coordinator share | the coordinator's estimated cost over all (tokens when a model has no price) |
| Cost per closed issue | estimated USD / closed issues (tokens / closed issues with no prices) |
| Reopen rate | reopened issues / issues closed during the run (counts only what someone reopened) |
| Time to UX 80 | the first audit at which the mean of the last 3 audits, this one included, is 80 or more (needs `ux.jsonl`) |
| Coordinator stall | a board post mentioning `@coordinator` followed by 15 minutes with no coordinator step |

The scorecard rates the blog's six swarm challenges with these numbers. Each
verdict follows the rule printed under it; it says "unknown" when the run lacks
the data (no event log, no GitHub, no tokens).

## Alerts

| Alert | Rule (default) |
|---|---|
| Queue stalled | no landing for 60 min while issues are ready |
| Approved, not merged | `[reviewed] #N approve` 30 min ago, no `[merged] #N`, no landing |
| Stale claim | `claimed:` label 45 min old with no `[review] #N` since |
| Idle workers | a live worker with no claim and no model call for 10 min while issues are ready |
| Overdue to retire | a live worker with 5 or more landings |
| Ramp-up blocked | 5 or more quota errors in the last 10 min |
| Over the cap | more than 30 agents alive, sweep agents included |
| Conflict rate high | more than 30% of at least 4 landing attempts in the last hour |
| Lock contention | lock wait p90 over 10 min in the last hour |
| Sweep overdue | no `sweep_start` for 100 min (50 when nothing is ready); only after a first sweep |
| Coordinator silent | no coordinator step or post for 45 min |
| Main is red | a `recheck_failed` with no landing after it |
| Telemetry gap | live runs only: collector stopped for 10 min, or no new data from any source for 10 min |

Every threshold is a key of `--config` (see `DEFAULTS` in `health.py`).

## Tokens and estimated cost

`prices.json` ships empty, so the page shows token counts only. To see an
estimated cost, add your models' prices (USD per 1M tokens) from your
provider's price list. Cost is then tokens times those prices, and the page
labels it as an estimate everywhere. A model matches the longest key it
starts with; thinking tokens are priced as output; a model with no price
shows tokens only.

## Privacy

The server binds `127.0.0.1` and serves only this machine. It reads
transcripts locally and keeps only counts and timestamps from them. Board
messages are stored and shown (truncated to 600 characters); `--no-board-text`
hides them, and reports made with it leave them out. Issue bodies are not kept,
only their `Blocked by:` numbers and `Found by:` tag.

## The run store

```
~/.cache/agy-swarm/<repo key>/
  events.jsonl                 written by the playbook scripts
  mirror.git                   bare mirror of origin, for git log
  runs/<start>-<coordinator>/  one run: board.jsonl, members.json, members/<t>.json, members_log.jsonl,
                               agents.jsonl, tokens.json, convs.json, events.jsonl, landings.jsonl,
                               github/{issues.json, events.jsonl}, samples.jsonl, ux.jsonl, deploy.jsonl,
                               run.json, state.json
```

`SWARM_DASH_CACHE` moves it. `/api/state` returns the same JSON a report embeds:
`meta`, `sources`, `health` (the strip), `alerts`, `samples` (one row per
minute, for replay), `timeline`, `graph`, `flow`, `merge`, `board`, `cost`,
`quality`, `stalls`, `scorecard` and `config`. `/api/runs` lists archived runs
and `/api/run/<id>` returns one.

## Limits

- The token DBs are agy's private format. `agy.py` reads a few protobuf fields;
  if it cannot, the Sources list says so and cost falls back to the token counts
  in transcript steps, which lack thinking tokens.
- Runs from before the event log show landings from git but no conflicts, lock
  times or claim races.
- Times on the page are in the browser's time zone.

## Tests

```bash
python3 -m unittest discover -s tools/swarm-dash/tests
```

The tests use hand-written fixtures (`tests/fixtures/run-basic`) and synthetic
agy homes; they need no network and no agy.
