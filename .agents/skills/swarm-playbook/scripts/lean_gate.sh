#!/usr/bin/env bash
# lean_gate.sh [DIR] [BASE]: decide whether the Lean spec model in DIR (default spec/lean) is
# acceptable. The agent that wrote the model does not decide this; this script and Lean's
# kernel do. Checks, in order:
# 1. The spec sources were not edited: nothing outside DIR differs from BASE (a commit,
#    default HEAD), so a model cannot pass by changing the requirements it formalizes.
# 2. `lake build` passes in DIR.
# 3. No sorry, admit, native_decide, decide +native, axiom, implemented_by or extern in the
#    Lean sources (comments are stripped first).
# 4. `#print axioms` on every theorem lists only propext, Classical.choice and Quot.sound.
#    sorryAx (a hole), Lean.ofReduceBool (native evaluation) or any other axiom fails.
# Prints one line per check and exits 0 when all pass, 1 otherwise.
set -uo pipefail
dir=${1:-spec/lean}
base=${2:-HEAD}
root=$(git rev-parse --show-toplevel)
cd "$root" || exit 1
fail=0
ok() { echo "ok   $1"; }
bad() { echo "FAIL $1"; fail=1; }

# 1. Only DIR changed.
outside=$( { git diff --name-only "$base" -- . ":(exclude)$dir"; \
  git ls-files --others --exclude-standard -- . ":(exclude)$dir"; } | sort -u)
if [ -z "$outside" ]; then ok "only $dir changed"; else bad "files outside $dir changed: $(echo $outside)"; fi

[ -f "$dir/lakefile.toml" ] || [ -f "$dir/lakefile.lean" ] || { bad "no Lake project in $dir"; exit 1; }
cd "$dir" || exit 1

# 2. Build.
if out=$(lake build 2>&1); then ok "lake build"; else bad "lake build"; echo "$out" | tail -20; fi

# 3. Forbidden constructs, with line and block comments stripped.
mapfile -t files < <(git ls-files --cached --others --exclude-standard -- '*.lean' | grep -v '^\.lake/')
hits=$(python3 - "${files[@]}" <<'EOF'
import re, sys
bad = re.compile(r"\b(sorry|admit|native_decide|implemented_by|extern)\b|^\s*(private\s+)?axiom\b|decide\s*\+\s*native", re.M)
for path in sys.argv[1:]:
    src = open(path).read()
    src = re.sub(r"/-.*?-/", lambda m: "\n" * m.group(0).count("\n"), src, flags=re.S)
    src = re.sub(r"--.*", "", src)
    for n, line in enumerate(src.splitlines(), 1):
        if bad.search(line):
            print(f"{path}:{n}: {line.strip()}")
EOF
)
if [ -z "$hits" ]; then ok "no sorry/admit/axiom/native_decide"; else bad "forbidden constructs:"; echo "$hits"; fi

# 4. Axioms of every theorem, collected from the sources rather than from a list the agent wrote.
libs=$(python3 -c "import re,sys; t=open(sys.argv[1]).read(); print(' '.join(re.findall(r'name\s*=\s*\"([^\"]+)\"', t.split('[[lean_lib]]',1)[1])) if '[[lean_lib]]' in t else '')" lakefile.toml 2>/dev/null)
audit=$(mktemp --suffix=.lean)
python3 - "$audit" "$libs" "${files[@]}" <<'EOF'
import re, sys
out, libs, paths = sys.argv[1], sys.argv[2].split(), sys.argv[3:]
mods, names = [], []
for p in paths:
    mod = p[:-5].replace("/", ".")
    if not any(mod == l or mod.startswith(l + ".") for l in libs):
        continue
    mods.append(mod)
    src = re.sub(r"/-.*?-/", "", open(p).read(), flags=re.S)
    ns = []
    for line in src.splitlines():
        line = re.sub(r"--.*", "", line)
        m = re.match(r"\s*namespace\s+(\S+)", line)
        if m: ns.append(m.group(1)); continue
        m = re.match(r"\s*end\s+(\S+)\s*$", line)
        if m and ns and ns[-1] == m.group(1): ns.pop(); continue
        m = re.match(r"\s*(?:@\[[^\]]*\]\s*)?(?:private\s+|protected\s+)?theorem\s+([^\s:({\[]+)", line)
        if m: names.append(".".join(ns + [m.group(1)]))
with open(out, "w") as f:
    f.write("".join(f"import {m}\n" for m in mods))
    f.write("".join(f"#print axioms {n}\n" for n in names))
EOF
n=$(grep -c '^#print axioms' "$audit")
res=$(lake env lean "$audit" 2>&1)
rm -f "$audit"
extra=$(echo "$res" | grep -o "depends on axioms: \[[^]]*\]" | tr -d '[]' | sed 's/depends on axioms: //' | tr ',' '\n' \
  | sed 's/^ *//' | grep -v -x -E 'propext|Classical.choice|Quot.sound|' | sort -u)
errs=$(echo "$res" | grep -c -E "^[^ ]+:[0-9]+:[0-9]+: error" || true)
checked=$(echo "$res" | grep -c -E "depends on axioms|does not depend on any axioms" || true)
if [ "$n" -eq 0 ]; then bad "no theorems found"
elif [ "$errs" -gt 0 ] || [ "$checked" -ne "$n" ]; then bad "axiom audit: $checked of $n theorems checked"; echo "$res" | grep -E "^[^ ]+:[0-9]+:[0-9]+: error" | head -5
elif [ -n "$extra" ]; then bad "theorems depend on other axioms: $(echo $extra)"
else ok "axioms of $n theorems: only propext, Classical.choice, Quot.sound"; fi

exit $fail
