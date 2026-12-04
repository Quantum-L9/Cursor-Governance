#!/usr/bin/env bash
S=/tmp/claude-0/s/109293099801/scratchpad/disc/meta
cd "$S/top" || exit 1
for b in rm-forged rm-bound rm-unbound adv/e-bound adv/a-omit-bound; do
  n="${b//\//_}"
  timeout 300 "$S/venv/bin/l9-topology" compile-packet --repo-root . --input-bundle "$S/out/$b" --out "$S/out/topo-$n" > "$S/out/topo-$n.log" 2>&1
  echo "$b compile exit=$?"
  tail -3 "$S/out/topo-$n.log" | cut -c1-300
done
