#!/usr/bin/env bash
# claim.sh N NAME: claim issue N for worker NAME.
# Exits 0 when NAME holds the claim, 1 when another worker holds it.
# The lock is the ref refs/claims/N on origin. NAME pushes a commit naming itself with a lease
# that lets the push only create the ref. The Git server updates a ref one push at a time, so
# exactly one claimant creates it and every other push is rejected until release.sh deletes it,
# whatever the timing and whatever the names. Claiming again as the holder is harmless. The
# claimed:NAME label is for people to see; the ref decides, and ready.sh skips issues with a ref.
# The claimRef_* theorems in spec/lean/Spec/Swarm.lean prove that at most one worker holds the
# ref and that a claim on an unclaimed issue wins. They assume a worker stops working on N before
# its claim is released (release.sh, or land.sh after landing); the coordinator must kill a worker
# before releasing its claim.
set -euo pipefail
n=$1 name=$2
ref=refs/claims/$n

# ev KIND [JSON-FIELDS]: append one line to the swarm event log that swarm-dash reads, next
# to the merge lock's key: $HOME/.cache/agy-swarm/<sha1 of the remote, 12>/events.jsonl, or
# SWARM_EVENTS (/dev/null turns it off). The worker is SWARM_WORKER, else the branch
# (claimed_for names the claimant, which differs when the coordinator claims for a new worker).
# Logging never changes the output or the exit code.
ev() {
  {
    local f=${SWARM_EVENTS:-} w=${SWARM_WORKER:-} i=${n//[^0-9]/}
    [[ -n $f ]] || f=${HOME:-}/.cache/agy-swarm/$(printf '%s' "$(git remote get-url origin)" | sha1sum | cut -c1-12)/events.jsonl
    [[ -n $w ]] || w=$(git branch --show-current)
    mkdir -p "$(dirname "$f")"
    printf '{"t":%s,"kind":"%s","issue":%s,"worker":"%s"%s}\n' "$(date +%s)" "$1" "${i:-null}" \
      "${w//[^A-Za-z0-9._\/-]/}" "${2:+,$2}" >>"$f"
  } 2>/dev/null || true
}
# The claim commit: an empty tree with fixed dates, so NAME always makes the same commit and the
# holder can recognize its own claim.
commit=$(GIT_AUTHOR_NAME=swarm GIT_AUTHOR_EMAIL=swarm@invalid GIT_AUTHOR_DATE='@0 +0000' \
  GIT_COMMITTER_NAME=swarm GIT_COMMITTER_EMAIL=swarm@invalid GIT_COMMITTER_DATE='@0 +0000' \
  git -c commit.gpgsign=false commit-tree "$(git hash-object -t tree /dev/null)" -m "claim #$n for $name")
if git push -q --force-with-lease="$ref:" origin "$commit:$ref" 2>/dev/null; then
  held=$commit
else
  held=$(git ls-remote origin "$ref" | cut -f1)
fi
if [[ $held == "$commit" ]]; then
  # The label only shows the claim. If adding it fails, the claim still stands: reporting a loss
  # here would leave the ref holding the issue for nobody.
  { gh label create "claimed:$name" --color BFD4F2 --force >/dev/null &&
    gh issue edit "$n" --add-label "claimed:$name" >/dev/null; } 2>/dev/null ||
    echo "warning: claimed #$n as $name but could not add the claimed:$name label" >&2
  ev claim_won "\"claimed_for\":\"${name//[^A-Za-z0-9._\/-]/}\""
  echo "claimed #$n as $name"
else
  first="another worker"
  if [[ -n $held ]] && git fetch -q --no-write-fetch-head origin "$ref" 2>/dev/null; then
    first=$(git log -1 --format=%s "$held" | sed -n 's/^claim #[0-9]* for //p')
  fi
  ev claim_lost "\"claimed_for\":\"${name//[^A-Za-z0-9._\/-]/}\",\"holder\":\"${first//[^A-Za-z0-9._\/-]/}\""
  echo "#$n is held by ${first:-another worker}; pick another issue" >&2
  exit 1
fi
