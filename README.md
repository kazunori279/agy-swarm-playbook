# agy swarm playbook

English | [日本語](README_ja.md)

![agy swarm playbook overview: GitHub issues, issue workers and a reviewer under /swarm, main, the running app, and a UX sweep that files new issues](docs/images/overview-en.png)

How to run [agy](https://antigravity.google) `/swarm` as a development team
that works for hours, not minutes: the practices that held up over multiple
twelve-hour benchmark runs, packaged as an agy skill, with a five-minute
example and a real 92-issue project to try them on.

> **Note:** This is a personal project, not an official Google product. It is
> not supported by Google, and Google makes no warranties about it.

> `/swarm` is built for broad tasks that take minutes to hours (its docs give
> that as the typical horizon). Stretched to a whole backlog for twelve hours,
> the coordinator becomes the bottleneck, the board fills up, and nobody finds
> the next piece of work. The fix is not a better prompt; it is
> moving state and mechanics out of the swarm.

## Quick start (5 minutes)

Needs `agy`, `gh` (logged in), `git`, and Python 3.10+.

```bash
git clone https://github.com/kazunori279/agy-swarm-playbook
cd agy-swarm-playbook
tools/new_project.sh examples/01-hello-swarm/template examples/01-hello-swarm/backlog.md <you>/hello-swarm --private
cd hello-swarm && agy
```

Then paste the `/swarm` line from [examples/01-hello-swarm](examples/01-hello-swarm/README.md).
You will see a worker claim #1, a reviewer approve it, `land.sh` take the lock
for a few seconds, and then three workers pick up #2-#4 in parallel on their
own. At the end, `make verify` passes on `main` with all 5 issues closed.

## The idea in one picture

```mermaid
flowchart LR
  Coord["Coordinator<br/>adds and kills workers,<br/>launches sweeps,<br/>does no work"]
  Issues[("1 GitHub issues<br/>the task list")]
  subgraph Fix["/swarm fixes"]
    direction TB
    Workers["2 Issue workers<br/>claim their own issue,<br/>branch, implement, test"]
    Rev["3 Reviewer<br/>reads every diff"]
    Workers -- "[review] #N" --> Rev
    Rev -- "approve" --> Workers
  end
  Main[("4 main<br/>one landing at a time")]
  App["5 Running app"]
  Sweep["6 UX sweep<br/>run_workflow finds,<br/>at most every 80 min"]
  Issues -- "ready.sh<br/>claim.sh" --> Workers
  Workers -- "land.sh" --> Main
  Main -- "deploy" --> App
  App -- "tested like a user" --> Sweep
  Sweep -- "new issues" --> Issues
  Coord -.-> Fix
  Coord -.-> Sweep
  classDef store fill:#e8f0fe,stroke:#4285f4,color:#174ea6
  classDef find fill:#fef7e0,stroke:#f9ab00,color:#7a4f01
  classDef fix fill:#e6f4ea,stroke:#34a853,color:#0d652d
  classDef coord fill:#f1f3f4,stroke:#5f6368,color:#202124
  class Issues,Main,App store
  class Sweep find
  class Workers,Rev fix
  class Coord coord
```

Three moves do most of the work:

1. **State lives outside the board.** GitHub issues are the task list,
   labels are the locks, `Blocked by: #N` lines are the dependencies. The
   board carries one-line signals like `[review] #12` and `[merged] #12`.
2. **Code decides the mechanics, models decide only what needs judgment.**
   Claiming, merge order, checks and deploys are scripts. Workers implement;
   one reviewer judges each diff.
3. **The swarm fixes, a workflow finds.** Workers clear the backlog; a
   time-boxed UX sweep (`run_workflow`) tests the running app and files what
   it finds as new issues, so the team never runs out of work.

## The eleven practices

| # | Practice | What goes wrong without it |
|---|---|---|
| 1 | **Keep state outside the board** (issues, labels, git) | The task list lives in the coordinator's context and is lost at the first compaction |
| 2 | **Code for mechanics, models for judgment** | The run depends on an LLM coordinator; when it stalls, everything stalls (one run lost 103 minutes) |
| 3 | **Workers claim their own next issue** | Workers wait for assignments; merge conflicts (47 in 84 landings before, 0 after) |
| 4 | **Separate fixing from finding** | The swarm idles once the seed backlog is done (1-1.6 busy workers, 3 new issues vs 37) |
| 5 | **The coordinator does no work** | Its context grows, it slows down, and the unwatched swarm quietly stops |
| 6 | **Review before the lock, quick check inside it, full check after** | Lock jams, or a clean-looking rebase breaks production (once for 58 minutes) |
| 7 | **Ramp up, cap, and retire workers** | Quota storms that slow every agent; drifting long-lived workers (28 compactions) |
| 8 | **Write decisions into the spec, incidents into AGENTS.md** | Workers choose differently where the spec is silent; the same bug returns |
| 9 | **Judge with fresh eyes** (screenshots, another agent) | "Map present" reported for 10 hours while every reviewer saw blank maps |
| 10 | **Give agents their own environment** | Agents delete people's data and fight over connections |
| 11 | **Check the spec in Lean before building on it** | Workers fill gaps in the spec by guessing, each differently; contradictions surface as bugs hours later |

The reasoning and the numbers behind each one are in
[`principles.md`](.agents/skills/swarm-playbook/references/principles.md).

## Life of an issue

```mermaid
sequenceDiagram
  autonumber
  participant W as dev-3
  participant GH as GitHub
  participant R as reviewer
  participant L as merge lock
  participant M as main
  W->>GH: ready.sh, then claim.sh 12 dev-3 (ref refs/claims/12, label claimed:dev-3)
  W->>W: git switch -c issue-12 origin/main, implement, test
  W->>GH: push branch issue-12
  W->>R: @reviewer [review] #35;12 issue-12
  R->>R: read issue + diff against spec and AGENTS.md
  R-->>W: [reviewed] #35;12 approve, or file:line points to fix
  W->>W: land.sh 12: rebase + full check (outside the lock)
  W->>L: acquire (LOCK_IN)
  W->>M: rebase + quick check + push with Fixes #35;12
  W->>L: release (LOCK_OUT, seconds later)
  W->>W: full check again on what was pushed
  M-->>GH: issue #35;12 closes
  W->>GH: ready.sh, claim the next issue (no coordinator needed)
```

## The coordinator's loop

```mermaid
flowchart TB
  Wake(["woken by the board<br/>or a sweep ending"]) --> Fill{"ready issues ><br/>idle workers?"}
  Fill -- yes --> Add["add workers<br/>(12 to start, +6 per 10 min,<br/>30 agents max)"]
  Fill -- no --> Stuck
  Add --> Stuck{"approved > 30 min<br/>but not merged?"}
  Stuck -- yes --> Take["hand it to a fresh worker:<br/>land the approved branch"]
  Stuck -- no --> Retire
  Take --> Retire{"[idle] or [retire]<br/>posted?"}
  Retire -- yes --> Kill["kill, free its claims,<br/>replace if work waits"]
  Retire -- no --> Sweep
  Kill --> Sweep{"sweep due?"}
  Sweep -- yes --> Launch["run_workflow ux_sweep.py"]
  Sweep -- no --> End(["end the turn"])
  Launch --> End
```

## What's in this repository

```
.agents/skills/swarm-playbook/     the agy skill (works when you run agy in a project that has it)
  SKILL.md                         the coordinator's playbook
  references/briefs.md             worker and reviewer briefs to paste
  references/principles.md         why each rule exists, with the benchmark numbers
  scripts/ready.sh                 list ready issues, best first
  scripts/claim.sh                 claim an issue by creating refs/claims/N; exactly one racer wins
  scripts/release.sh               release a claim (only the holder's ref is deleted)
  scripts/land.sh                  rebase, check, lock, quick check, push, re-check
  scripts/ux_sweep.py              the finder: a run_workflow script with built-in limits
  scripts/spec_check.py            the spec check: a run_workflow script that writes the spec as a Lean model
  scripts/lean_gate.sh             decides whether a Lean model passes (build, no sorry/axiom, axiom audit, kernel re-check)
  scripts/spec_publish.py          opens the model's pull request and files spec-gap issues
  templates/                       AGENTS.md, sweep.md and spec_check.md to start a project of your own
tools/
  new_project.sh                   create a GitHub repo from a template, install the skill, file the backlog
  seed_issues.py                   file a backlog.md as issues #1..#N with "Blocked by:" lines
  swarm-dash/                      a local dashboard: health, flow, merge queue, board, cost, quality
tests/test_lean_gate.py            lean_gate.sh against the known ways to pass it without a proof
tests/test_ready.py                ready.sh and ux_sweep.py agree on what is ready, and the order of work
examples/
  01-hello-swarm/                  5 issues, about 5 minutes, Python standard library only
  02-live-ai-concierge/            the real one: spec, 12 UI screenshots, scaffold, 92-issue backlog
```

## Try it

**1. The five-minute version.** See [Quick start (5 minutes)](#quick-start-5-minutes) above
(details in [examples/01-hello-swarm](examples/01-hello-swarm/README.md)).

**2. The real project.** [examples/02-live-ai-concierge](examples/02-live-ai-concierge/README.md)
builds a voice concierge (Gemini Live API, ADK, maps, routes, weather, search)
from a scaffold and 92 issues. Start with "P0 issues only".

**3. Your own project.** Copy `.agents/skills/swarm-playbook/` into your
repository's `.agents/skills/`, start `AGENTS.md` and `.agents/swarm/sweep.md`
from the templates, make sure `make verify` and `make verify-fast` exist
(or set `VERIFY` / `VERIFY_FAST` for `land.sh`), file your backlog with
`tools/seed_issues.py`, and start `/swarm` with a line that mentions the
swarm-playbook skill. Nothing in the skill assumes a web app: the sweep tests
whatever `sweep.md` describes (a UI, a CLI, an HTTP API or a library). If the
project calls an LLM or a live API, also fill in sweep.md's "Real-service
checks" and add `make verify-live`; tests with a fake model cannot see what the
real model decides (see
[principles.md](.agents/skills/swarm-playbook/references/principles.md#check-a-models-decisions-against-the-real-model)).

## Checklist before a long run

- [ ] Issues with priority labels and `Blocked by:` lines; `ready.sh` lists what can start now
- [ ] `make verify` passes without network or credentials; `make verify-fast` runs in under a minute and includes a smoke test made of past outages
- [ ] `AGENTS.md` with the project rules every agent must follow
- [ ] A spec that decides the choices you care about (services, data sources, error behavior)
- [ ] A deployment of the app for the agents alone, if there is an app
- [ ] `.agents/swarm/sweep.md` with how to test and a list of journeys
- [ ] If the project calls an LLM or a live API: real-service checks in sweep.md and a `make verify-live`
- [ ] Credentials that will not expire mid-run; a model quota that fits 12-30 agents
- [ ] `swarm-dash` running (`python3 tools/swarm-dash/swarm_dash.py serve`), so the run is archived as it goes

## Watching a swarm

The Swarm UI shows the board and who is waiting on whom. `tools/swarm-dash`
adds what it does not: whether the swarm is healthy, whether work is flowing,
and what it costs. Start it in the project's working copy before a long run:

```bash
python3 /path/to/agy-swarm-playbook/tools/swarm-dash/swarm_dash.py serve
# open http://127.0.0.1:8790/  (or try it first with: serve --demo)
```

![swarm-dash overview tab, on synthetic demo data](docs/images/swarm-dash.png)

It shows a health strip with alerts taken from this playbook's own rules
(stale claims, approved branches nobody landed, idle workers, a stuck merge
queue, quota errors, a silent coordinator, main left red), a timeline with one
lane per member, a hive view of the team, agents at once and closed issues over
time, the merge queue (attempts, conflicts, lock wait and hold), the board, token
use, quality (reopens, sweep findings, and a UX score curve if you
feed one), and the six challenges from the benchmark rated for your run. A
replay bar steps back through the run. `report` writes one run as a single HTML
file and `compare` puts several runs on the same charts.

- **Data sources:** agy's local files (swarm board, members, transcripts, token
  counts), GitHub issues and events through `gh`, `git log` of `main`, and an
  event log that `land.sh`, `claim.sh` and `ux_sweep.py` write. It archives as it
  goes, because agy deletes old conversations.
- **Privacy:** everything stays on your machine. The server listens on
  127.0.0.1 only; transcripts are reduced to counts; `--no-board-text` hides
  board messages.
- **Tokens, and cost if you add prices:** the page shows token counts. To see
  an estimated cost, add your models' prices to `tools/swarm-dash/prices.json`
  (empty by default); the page then labels the cost as an estimate.
- **The event log:** the scripts append one JSON line per claim, landing step
  and sweep to `~/.cache/agy-swarm/<repo key>/events.jsonl`. It is on by default
  and never changes a script's output; `export SWARM_EVENTS=/dev/null` turns it
  off.

Details, metric definitions and alert thresholds:
[tools/swarm-dash/README.md](tools/swarm-dash/README.md).

## When not to use a swarm

On the benchmark's backlog, a single agent (`/goal`) reached about 97% of the
best swarm's score at about 12% of the cost; quality did not depend on the
model, but speed and cost did. Use a swarm when you need the extra quality,
stability or throughput. `/swarm` as shipped is also excellent, without any of
this, for short parallel read-only work: auditing a spec for contradictions,
investigating a regression from several angles, reviewing a large diff.

## Where the numbers come from

A benchmark that gave agy teams the same spec, scaffold and 92-issue backlog
(`examples/02-live-ai-concierge`) and let each run for 12 hours, with a
simulated product owner, QA checks and periodic audits by fresh reviewers
scoring the deployed app out of 100. Multiple runs compared single agents,
swarms, workflows and third-party harnesses. The setup packaged here was the
most stable at the top (audit scores 81-83 on Gemini models, 135-150 issues
closed per 12 hours). Your mileage will vary with the project and the model;
the failure modes are what transfer.

## License

Apache 2.0. See [LICENSE](LICENSE).

This is a personal project and not an official Google product.
