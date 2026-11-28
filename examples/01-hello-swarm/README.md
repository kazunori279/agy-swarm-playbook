# Example 1: Hello Swarm

The smallest project that shows the whole loop: five issues, three of which
can run in parallel, a reviewer, the merge lock, and workers that claim their
own next issue. It needs only Python 3.10+, `git`, `gh` and `agy`, and takes
about 5 minutes (a trial run closed all five issues in 4).

```mermaid
flowchart LR
  I1["#1 greet world + name<br/>(P0)"] --> I2["#2 Japanese"]
  I1 --> I3["#3 Spanish + French"]
  I1 --> I4["#4 unknown lang + --list"]
  I2 --> I5["#5 --shout (P2)"]
  I3 --> I5
```

After #1 lands, #2, #3 and #4 are ready at once, so three workers run in
parallel; #5 waits for #2 and #3. The spec puts each language in its own
module (R-6), so the parallel workers do not edit the same file.

## Run it

```bash
# from the root of this repository
tools/new_project.sh examples/01-hello-swarm/template examples/01-hello-swarm/backlog.md <you>/hello-swarm --private
cd hello-swarm
agy
```

Then type:

```
/swarm Work through this repository's open GitHub issues until none are left, following the swarm-playbook skill: a reviewer, one issue worker per ready issue (each in its own working copy, claiming its issue with claim.sh and landing it with land.sh after review), workers take their own next issue. No UX sweep for this project.
```

## What to watch

| You should see | Where |
|---|---|
| `dev-1` claims #1 (`claimed:dev-1` label), pushes `issue-1`, posts `@reviewer [review] #1 issue-1` | GitHub issue #1 and the board |
| `reviewer` posts `[reviewed] #1 approve` or points to fix | board |
| `dev-1` runs `land.sh 1`: `LOCK_IN` / `LOCK_OUT` a few seconds apart, then issue #1 closes | worker conversation, GitHub |
| #2, #3, #4 become ready; three workers claim them at the same time | `ready.sh`, labels |
| A worker with nothing left posts `[idle]`; the coordinator kills it | board |
| #5 starts only after #2 and #3 are closed | GitHub |

At the end: `make verify` passes on `main` and every row of
`spec/ACCEPTANCE.md` holds (`PYTHONPATH=src python -m hello --shout --lang es Ada`
prints `¡HOLA, ADA!`).

## Try breaking it

- Add an issue that depends on a closed one and one that depends on an open
  one: only the first shows up in `.agents/skills/swarm-playbook/scripts/ready.sh`.
- Remove the reviewer from the `/swarm` line: workers have nobody to approve
  them and post that they are waiting, which is why the playbook always adds one.
