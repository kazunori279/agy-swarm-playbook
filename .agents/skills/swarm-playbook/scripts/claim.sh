#!/usr/bin/env bash
# claim.sh N NAME: claim issue N for worker NAME with a claimed:NAME label.
# Exits 0 when NAME holds the claim, 1 when another worker holds it (NAME's label is removed).
# Two workers that claim the same issue at once both see two labels; the name that sorts
# first keeps it, so exactly one of them wins without talking to anyone.
set -euo pipefail
n=$1 name=$2
gh label create "claimed:$name" --color BFD4F2 --force >/dev/null
gh issue edit "$n" --add-label "claimed:$name" >/dev/null
sleep 2
first=$(gh issue view "$n" --json labels | python3 -c '
import json, sys
names = sorted(l["name"][8:] for l in json.load(sys.stdin)["labels"] if l["name"].startswith("claimed:"))
print(names[0] if names else "")')
if [[ $first == "$name" ]]; then
  echo "claimed #$n as $name"
else
  gh issue edit "$n" --remove-label "claimed:$name" >/dev/null
  echo "#$n is held by $first; pick another issue" >&2
  exit 1
fi
