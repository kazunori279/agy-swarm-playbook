# Spec check configuration

## Sources

- spec/REQUIREMENTS.md: the requirements that describe a state, a transition or a decision:
  R-CONV-4 and R-SCRIPT-3 (barge-in and queueing during replay); R-CONV-5 and R-CONV-6 with the
  `status` row of §11 and the `status` test hook of §12 (the status pill and progress notes);
  R-HIST-1 and R-HIST-2 (tab ids, idle gap, resume or rollover, recap); R-PROF-1, R-MEM-1,
  R-MEM-2, R-SET-3, R-SET-6 and R-SET-7 (profiles, remembered facts, reconnects, clear and
  forget); R-SCRIPT-1 and R-SCRIPT-2 (turn matching and event semantics).
- spec/ACCEPTANCE.md: each criterion against the requirements it cites.

## Out of scope

- Layout, visual design, card contents and UI strings other than the status labels: not rules.
- What the Live model or a live API answers: the spec does not decide it.
