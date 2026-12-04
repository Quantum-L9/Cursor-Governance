#!/usr/bin/env bash
S=/tmp/claude-0/s/109293099801/scratchpad/disc/meta
T=$S/tree
O=$S/out/apply; rm -rf "$O"; mkdir -p "$O"; chmod 700 "$O"
R=$S/adv-apply; rm -rf "$R"; git clone -q "$S/adv/d-empty" "$R"
cd "$R" || exit 1
git config user.email d@x; git config user.name d
mkdir -p .l9
printf 'schema: l9.meta-authority/v1\nwriter:\n  repository: Quantum-L9/l9-meta-injector\n  ref: v4\ndefault_carrier: central_manifest\nlegacy_writers: forbidden\ninline_allow: []\n' > .l9/meta-authority.yaml
printf 'print(1)\n' > app.py
git add -- .l9/meta-authority.yaml app.py; git commit -q -m auth
rev=$(git rev-parse HEAD)
run() { node "$T/scripts/operation-cli.js" "$@" --repository test/apply --revision "$rev" --out "$O/$1-$2.json"; echo "  exit=$?"; }
echo "apply #1"; node "$T/scripts/operation-cli.js" tracked-apply . --repository test/apply --revision "$rev" --out "$O/apply1.json"; echo "  exit=$?"
git status --porcelain
sha256sum .l9/metadata-index.jsonl 2>/dev/null
echo "apply #2 (same commit, index now untracked)"; node "$T/scripts/operation-cli.js" tracked-apply . --repository test/apply --revision "$rev" --out "$O/apply2.json"; echo "  exit=$?"
sha256sum .l9/metadata-index.jsonl 2>/dev/null
git add -- .l9/metadata-index.jsonl; git commit -q -m index; rev2=$(git rev-parse HEAD)
echo "check after commit"; node "$T/scripts/operation-cli.js" tracked-check . --repository test/apply --revision "$rev2" --out "$O/check2.json"; echo "  exit=$?"
echo "apply #3 on committed index"; node "$T/scripts/operation-cli.js" tracked-apply . --repository test/apply --revision "$rev2" --out "$O/apply3.json"; echo "  exit=$?"; git status --porcelain
echo "dirty: modify app.py then apply"; printf 'print(2)\n' > app.py
node "$T/scripts/operation-cli.js" tracked-apply . --repository test/apply --revision "$rev2" --out "$O/apply4.json"; echo "  exit=$?"; git status --porcelain
git checkout -q -- app.py
echo "stale revision: apply with previous commit"; node "$T/scripts/operation-cli.js" tracked-apply . --repository test/apply --revision "$rev" --out "$O/apply5.json"; echo "  exit=$?"; git status --porcelain
echo "rename same basename across dirs"; mkdir -p x y; printf 'a\n' > x/same.md; git add -- x/same.md; git commit -q -m x; git mv x/same.md y/same.md; git commit -q -m mv; rev3=$(git rev-parse HEAD)
node "$T/scripts/operation-cli.js" tracked-check . --repository test/apply --revision "$rev3" --out "$O/check3.json"; echo "  check exit=$?"
node "$T/scripts/operation-cli.js" tracked-apply . --repository test/apply --revision "$rev3" --out "$O/apply6.json"; echo "  apply exit=$?"; git status --porcelain; git diff --stat
