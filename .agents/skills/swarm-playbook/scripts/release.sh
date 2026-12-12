#!/usr/bin/env bash
# release.sh N NAME: give up NAME's claim on issue N (see claim.sh).
# Deletes refs/claims/N on origin only while it still holds NAME's claim, and removes the
# claimed:NAME label. Run it for a worker only after that worker has stopped: one still running
# keeps working on N, and once the ref is gone another worker can claim N. Exits 0 when the claim is gone (also when NAME held nothing), 1 when the
# ref holds another worker's claim, which stays.
set -euo pipefail
n=$1 name=$2
ref=refs/claims/$n
commit=$(GIT_AUTHOR_NAME=swarm GIT_AUTHOR_EMAIL=swarm@invalid GIT_AUTHOR_DATE='@0 +0000' \
  GIT_COMMITTER_NAME=swarm GIT_COMMITTER_EMAIL=swarm@invalid GIT_COMMITTER_DATE='@0 +0000' \
  git -c commit.gpgsign=false commit-tree "$(git hash-object -t tree /dev/null)" -m "claim #$n for $name")
held=$(git ls-remote origin "$ref" | cut -f1)
if [[ -n $held && $held != "$commit" ]]; then
  echo "#$n is claimed by another worker, not $name: left as it is" >&2
  exit 1
fi
if [[ -n $held ]]; then
  git push -q --force-with-lease="$ref:$commit" origin ":$ref"
fi
gh issue edit "$n" --remove-label "claimed:$name" >/dev/null 2>&1 || true
echo "released #$n for $name"
