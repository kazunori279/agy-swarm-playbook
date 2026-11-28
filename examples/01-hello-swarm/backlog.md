# Backlog: Hello Swarm

Filed in order by `tools/seed_issues.py`, so GitHub numbers them #1..#5.

## #1 Greet the world and a name
labels: P0
blocked_by:

Make `hello` print `Hello, World!` and `hello NAME` print `Hello, NAME!` (R-1, R-2; A-1, A-2). Add the language table from R-6 with `en` as its only entry, so the other languages can be added in parallel without touching each other's files. Add unit tests.

## #2 Japanese greeting
labels: P1
blocked_by: 1

Add `ja` (R-3; A-3) as its own module under `src/hello/langs/`, registered with one line. Add a unit test.

## #3 Spanish and French greetings
labels: P1
blocked_by: 1

Add `es` and `fr` (R-3; A-4, A-5), one module each, registered with one line each. Add unit tests.

## #4 Unknown languages and --list
labels: P1
blocked_by: 1

`--lang` with an unknown code prints the error from R-3 to stderr and exits 2 (A-6). `--list` prints the known codes, sorted, one per line (R-4; A-7). Read the codes from the language table, so they stay right as languages are added. Add unit tests.

## #5 --shout
labels: P2
blocked_by: 2, 3

`--shout` prints the greeting in upper case (R-5; A-8), for every language. Add unit tests, including one for `ja`.
