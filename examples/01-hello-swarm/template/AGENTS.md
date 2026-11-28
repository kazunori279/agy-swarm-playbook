# Hello Swarm

Build the command-line greeter in `spec/REQUIREMENTS.md`. `spec/ACCEPTANCE.md` says when it is done.

## Commands

- `make verify`: lint (`python -m compileall`) and all unit tests. A change is done when it passes.
- `make verify-fast`: the quick check run inside the merge lock: the same unit tests with a 60 s limit plus `make smoke` (the `hello` command runs and prints a greeting).

## Rules

- Python 3.10+, standard library only. Tests use `unittest` and run with `python -m unittest`.
- The work is the open GitHub issues. Each issue names its dependencies in a "Blocked by:" line. Commit with `Fixes #N`.
- One language per module under `src/hello/langs/`, registered in one table (R-6), so workers adding languages do not edit the same file.
- Tests never touch the network.
