#!/usr/bin/env bash
# ready.sh: list the issues a worker may start now, best first.
# An issue is ready when it is open, has no claim (a refs/claims/N ref on origin, see claim.sh,
# or a claimed:* label), no spec-gap label, and no issue named on any of its "Blocked by:" lines
# is still open (the same rule as ux_sweep.py; a number that is not an open issue does not block).
# A spec-gap issue is a question for the owner about what the spec means (spec_check.py files
# them), so no worker takes it. Order: owner-request, regression, then the backlog; inside each,
# P0, P1, P2 (no priority label counts as P2; ux-found P2 after backlog P2), then issue number.
# Usage: ready.sh [--count]
set -euo pipefail
json=$(gh issue list --state open --limit 500 --json number,title,labels,body)
claims=$(git ls-remote origin 'refs/claims/*' | sed -n 's|.*refs/claims/\([0-9]*\)$|\1|p' | tr '\n' ' ')
python3 - "$json" "${1:-}" "$claims" <<'EOF'
import json, re, sys
issues, mode = json.loads(sys.argv[1]), sys.argv[2]
claimed = {int(n) for n in sys.argv[3].split()}
open_ = {i["number"] for i in issues}
def rank(i):
    names = {l["name"] for l in i["labels"]}
    group = 0 if "owner-request" in names else 1 if "regression" in names else 2
    pri = next((int(n[1]) for n in sorted(names) if re.fullmatch(r"P[0-2]", n)), 2)
    late = group == 2 and pri == 2 and "ux-found" in names
    return (group, pri, late, i["number"])
ready = []
for i in issues:
    names = {l["name"] for l in i["labels"]}
    if "spec-gap" in names or i["number"] in claimed or any(n.startswith("claimed:") for n in names):
        continue
    lines = re.findall(r"^Blocked by:(.*)$", i["body"] or "", re.M)
    if {int(n) for line in lines for n in re.findall(r"#(\d+)", line)} & open_:
        continue
    ready.append(i)
ready.sort(key=rank)
if mode == "--count":
    print(len(ready))
else:
    for i in ready:
        labels = " ".join(sorted(l["name"] for l in i["labels"]))
        print(f"#{i['number']}\t{labels}\t{i['title']}")
    print(f"{len(ready)} ready")
EOF
