#!/usr/bin/env bash
# land.sh N: land the approved branch issue-N on main, one landing at a time.
#
# 1. Outside the lock: rebase on origin/main and run the full check (VERIFY, default
#    `make verify`). Slow checks never hold the lock.
# 2. Inside the lock: fetch, rebase again, run only the quick check (VERIFY_FAST, default
#    `make verify-fast`) and push to main. LOCK_IN/LOCK_OUT lines time how long it was held.
#    The lock is one file per remote on this machine (MERGE_LOCK overrides it), so every
#    working copy of the repository, shared or cloned, waits for the same lock.
# 3. After the push: run the full check again on what was pushed. If it fails, fix it at
#    once or file a P1 `regression` issue naming the commit.
#
# Run it from the worker's working copy with issue-N checked out. Exit codes:
# 0 landed and re-verified, 1 a check or rebase failed (nothing pushed),
# 2 the lock was not free within LOCK_WAIT seconds (run again), 3 landed but the re-check failed.
set -uo pipefail
n=$1
VERIFY=${VERIFY:-make verify}
VERIFY_FAST=${VERIFY_FAST:-make verify-fast}
LOCK_WAIT=${LOCK_WAIT:-1800}
remote=$(git remote get-url origin)
lock=${MERGE_LOCK:-${TMPDIR:-/tmp}/swarm-merge-$(printf '%s' "$remote" | sha1sum | cut -c1-12).lock}

git fetch -q origin && git rebase origin/main || {
  echo "rebase failed: resolve it keeping both sides' changes, then run again"; exit 1; }
$VERIFY || { echo "full check failed on issue-$n: fix it on the branch and run again"; exit 1; }

exec 9>"$lock"
if ! flock -w "$LOCK_WAIT" 9; then
  echo "merge lock not free within ${LOCK_WAIT}s: run land.sh again"; exit 2
fi
echo "LOCK_IN $(date +%s)"
git fetch -q origin && git rebase origin/main && $VERIFY_FAST && git push -q origin HEAD:main
r=$?
echo "LOCK_OUT $(date +%s)"
flock -u 9
if [ $r -ne 0 ]; then
  echo "landing issue-$n failed inside the lock (nothing pushed): fix it and run again"; exit 1
fi

git push -q origin --delete "issue-$n" 2>/dev/null || true
sha=$(git rev-parse --short HEAD)
if ! $VERIFY; then
  echo "landed $sha but the full check now fails on main: fix it at once or file a P1 regression naming $sha"
  exit 3
fi
echo "landed issue-$n as $sha"
