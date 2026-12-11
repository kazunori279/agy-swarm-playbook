# Spec check configuration for this repository

The playbook is itself a spec: the coordinator, workers and scripts follow it. The example
project's spec ships with it, so it is checked here too.

## Sources

- examples/02-live-ai-concierge/template/spec/REQUIREMENTS.md and ACCEPTANCE.md: the parts listed
  in examples/02-live-ai-concierge/template/.agents/swarm/spec_check.md, with its out-of-scope list.
- .agents/skills/swarm-playbook/SKILL.md: "Order of work", "Limits" (ramp-up, ceiling, sweeps),
  "Start" and "Every time you wake up" (filling the pool, takeover, second reviewer, retiring,
  spec check, sweeps, cleanup).
- .agents/skills/swarm-playbook/scripts/claim.sh, ready.sh and land.sh, and the limits in
  scripts/ux_sweep.py: where SKILL.md defers to them, as the rules the coordinator relies on.
- tools/swarm-dash/health.py DEFAULTS: the numbers that encode SKILL.md's limits, checked against
  the text.

## Out of scope

- references/principles.md and the README: explanations, not rules.
- How well a worker implements or a reviewer judges: judgment, not a rule.
- git and flock behavior inside land.sh beyond "one landing at a time".
