#!/usr/bin/env bash
# Run tracked-coverage + repository-model CLI on each adversarial repo.
S=/tmp/claude-0/s/109293099801/scratchpad/disc/meta
T=$S/tree
O=$S/out/adv
rm -rf "$O"; mkdir -p "$O"; chmod 700 "$O"
for r in a-ignored b-grammar c-budget d-empty e-dirty g-links; do
  cd "$S/adv/$r" || continue
  rev=$(git rev-parse HEAD); tree=$(git rev-parse 'HEAD^{tree}')
  echo "=== $r rev=$rev tree=$tree"
  node "$T/scripts/operation-cli.js" tracked-coverage . --repository test/$r --revision "$rev" --out "$O/$r-cov.json"
  echo "tracked-coverage exit=$?"
  if [ -f "$O/$r-cov.json" ]; then
    rs=$(sha256sum "$O/$r-cov.json" | cut -d' ' -f1); echo "receipt_sha256=$rs"
    python3 -I "$S/tools/cov.py" "$O/$r-cov.json" | grep -E "totals|disp|nonindexed|snapshot"
  fi
  node "$T/scripts/repository-model-cli.js" . --name test/$r --revision "git:$rev" --out "$O/$r-rm" > "$O/$r-rm.log" 2>&1
  echo "repository-model exit=$?"; tail -3 "$O/$r-rm.log"
  if [ -f "$O/$r-rm/packet.json" ]; then
    python3 -I "$S/tools/pkt.py" "$O/$r-rm/packet.json" | grep -E "fam|diag codes|tracked_tree"
    python3 -I "$S/tools/arts.py" "$O/$r-rm/packet.json"
  fi
  git status --porcelain | head -5
done
