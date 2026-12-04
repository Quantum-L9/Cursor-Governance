#!/usr/bin/env bash
# Build adversarial scratch git repos. Arg: base dir.
set -euo pipefail
B="$1"
rm -rf "$B"; mkdir -p "$B"
gi() { git init -q -b main "$1"; git -C "$1" config user.email d@x; git -C "$1" config user.name d; }
WF='name: ci
on: [push]
jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
'

# A: tracked-but-gitignored workflow and manifest
A="$B/a-ignored"; gi "$A"
mkdir -p "$A/.github/workflows" "$A/pkg"
printf '%s' "$WF" > "$A/.github/workflows/ci.yml"
printf '{"name":"pkg","dependencies":{"left-pad":"1.0.0"}}\n' > "$A/pkg/package.json"
printf '# A\n' > "$A/README.md"
printf '.github/workflows/ci.yml\npkg/\n' > "$A/.gitignore"
git -C "$A" add -- README.md .gitignore
git -C "$A" add -f -- .github/workflows/ci.yml pkg/package.json
git -C "$A" commit -q -m a

# B: unsupported / malformed grammar
Bq="$B/b-grammar"; gi "$Bq"
mkdir -p "$Bq/.github/workflows"
printf 'name: broken\non: [push\njobs: {{{ not yaml\n' > "$Bq/.github/workflows/broken.yml"
printf '{ "name": "x", "dependencies": { "a": \n' > "$Bq/package.json"
printf 'module example.com/x\n\nrequire github.com/foo/bar v1.2.3\n' > "$Bq/go.mod"
printf 'from setuptools import setup\nsetup(install_requires=["requests"])\n' > "$Bq/setup.py"
printf '# B\n' > "$Bq/README.md"
git -C "$Bq" add -- .github/workflows/broken.yml package.json go.mod setup.py README.md
git -C "$Bq" commit -q -m b

# C: over-size and non-UTF8
C="$B/c-budget"; gi "$C"
mkdir -p "$C/.github/workflows"
python3 -I -c 'import json,sys; d={"name":"big","dependencies":{"dep%d"%i:"1.0.%d"%i for i in range(20000)}}; open(sys.argv[1],"w").write(json.dumps(d, indent=2))' "$C/package.json"
printf 'name: latin\non: [push]\njobs:\n  b:\n    runs-on: ubuntu-latest # caf\xe9\n    steps:\n      - uses: actions/checkout@v4\n' > "$C/.github/workflows/latin.yml"
printf '# C\n' > "$C/README.md"
git -C "$C" add -- package.json .github/workflows/latin.yml README.md
git -C "$C" commit -q -m c

# D: empty supported scope
D="$B/d-empty"; gi "$D"
printf '# D\n' > "$D/README.md"
git -C "$D" add -- README.md
git -C "$D" commit -q -m d

# E: dirty worktree vs committed revision
E="$B/e-dirty"; gi "$E"
mkdir -p "$E/.github/workflows"
printf '%s' "$WF" > "$E/.github/workflows/ci.yml"
printf '# E\n' > "$E/README.md"
git -C "$E" add -- .github/workflows/ci.yml README.md
git -C "$E" commit -q -m e
printf '%s' "$WF" | sed 's/build:/build:\n    needs: []/' > /dev/null
printf '%s  extra:\n    runs-on: ubuntu-latest\n    steps:\n      - uses: actions/setup-node@v4\n' "$WF" > "$E/.github/workflows/ci.yml"
printf '%s' "$WF" > "$E/.github/workflows/untracked.yml"
rm -f "$E/README.md"

# G: symlinks and gitlink
G="$B/g-links"; gi "$G"
mkdir -p "$G/real"
printf '# G\n' > "$G/README.md"
printf 'x\n' > "$G/real/file.txt"
ln -s real "$G/dirlink"
ln -s real/file.txt "$G/filelink"
git -C "$G" add -- README.md real/file.txt dirlink filelink
git -C "$G" update-index --add --cacheinfo 160000,1111111111111111111111111111111111111111,sub
git -C "$G" commit -q -m g
echo done
