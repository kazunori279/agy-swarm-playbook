# Example 2: build the Live AI Concierge from scratch

The real-world case. A voice concierge web app (Gemini Live API through Google
ADK, FastAPI, vanilla JS) that answers by voice and shows rich cards: weather,
web answers, places on a map, routes, place details, images and videos. The
spec, the acceptance criteria and the 92-issue backlog are the ones the
playbook was measured on; the scaffold in `template/` is the starting point
every team got: a page, scripted mode and one weather card.

| | |
|---|---|
| Spec | [`template/spec/REQUIREMENTS.md`](template/spec/REQUIREMENTS.md), [`ACCEPTANCE.md`](template/spec/ACCEPTANCE.md) (27 criteria), [`ui/`](template/spec/ui) (12 target screenshots) |
| Rules every agent reads | [`template/AGENTS.md`](template/AGENTS.md) |
| Backlog | [`backlog.md`](backlog.md): 92 issues (14 P0, 43 P1, 35 P2), 24 of them need the real Live API |
| Sweep journeys | [`template/.agents/swarm/sweep.md`](template/.agents/swarm/sweep.md) (11 journey groups) |
| Expect | Many hours and a large model bill for a full run (the benchmark ran 12 hours with up to 30 agents); P0 alone is a good first goal |

```mermaid
flowchart LR
  subgraph P0["P0: minimum viable product (14)"]
    L1["#1 typed text through ADK"] --> L2["#2 model voice"]
    L3["#3 microphone"] --> L4["#4 talk by voice"]
    L1 --> L4
    C["#5-#9 core cards and live tools"]
    R["#10-#14 barge-in, reconnect, startup checks"]
  end
  P0 --> P1["P1: settings, other cards, history, memory, visible bugs (43)"]
  P1 --> P2["P2: minor settings, localization, docs, chores (35)"]
```

## Prerequisites

- `agy`, `gh` (logged in), `git`, `uv`, Python 3.13.
- A Google Cloud project with Vertex AI enabled and Application Default
  Credentials (`gcloud auth application-default login`) for live mode.
  Scripted mode and `make verify` need no credentials.
- Optional: a Google Maps JavaScript API key for the maps in the cards.
- Playwright's Chromium for the browser tests: `uv run playwright install chromium`.

## Run it

```bash
# from the root of this repository
tools/new_project.sh examples/02-live-ai-concierge/template examples/02-live-ai-concierge/backlog.md <you>/live-ai-concierge --private
cd live-ai-concierge
cp .env.example .env    # set GOOGLE_CLOUD_PROJECT (and GOOGLE_MAPS_API_KEY if you have one)
uv sync && uv run playwright install chromium && make verify
agy
```

Then type:

```
/swarm Work through this repository's open GitHub issues until none are left, P0 first, following the swarm-playbook skill: a reviewer, a rolling pool of issue workers (each in its own working copy, claiming its own issue with claim.sh and landing it with land.sh after review), starting with at most 12 and growing by 6 every 10 minutes while quota allows, at most 30 agents in all. After each landing that touches the UI or live mode, run tools/deploy.sh and re-test the journey. Launch the UX sweep (scripts/ux_sweep.py) once the P0 issues are closed, then whenever the script allows. The spec is the approval: do not wait for design approvals.
```

To stop after the minimum viable product, say "P0 issues only" instead of
"until none are left".

## Deploy

`template/tools/deploy.sh` deploys the current checkout to Cloud Run as a
public service and prints its URL; the sweep and the workers test that URL.
Give the agents their own deployment rather than one people are using: in
the benchmark, agents sharing a person's server deleted that person's saved
history and fought over connections.

## What good looks like

| Signal | Healthy | Unhealthy, and what to do |
|---|---|---|
| Busy workers vs ready issues | close to each other | many ready, few busy: the coordinator is not filling the pool; remind it of "Every time you wake up" |
| Approved but not merged | under 30 minutes | longer: the stuck-blocker rule should hand it to a fresh worker |
| `LOCK_IN` to `LOCK_OUT` | seconds | minutes: something slow runs inside the lock; move it to `make verify` |
| Re-check after push (`land.sh` exit 3) | rare | frequent: rebases are dropping changes; check how conflicts are resolved |
| New `ux-found` issues per sweep | a few, specific | none for hours: run journeys the sweep has not covered; dozens: tighten the per-hour cap |
| Model quota errors | rare | frequent: stop growing the pool |

## Where the benchmark ended

With this playbook (the "AH" setup) and the same backlog, 12-hour runs closed
135-150 issues and reached the best and most stable audit scores of the
designs compared (81-83 out of 100 on Gemini models). A single agent working
the same backlog reached about 97% of that score at about 12% of the cost, so
run a swarm when the extra quality, stability or speed is worth it.
