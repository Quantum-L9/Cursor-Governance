#!/bin/bash
cd ${FL_ROOT:?set FL_ROOT}/fl3
mkdir -p receipts reports
FORMATS="markdown mermaid maturity-csv repository-yaml json graph-jsonl neo4j-candidate risk-markdown bridge-gaps-json bridge-gaps-markdown capability-discovery-json capability-discovery-markdown dependency-resolution-json dependency-resolution-markdown uncertainty-json uncertainty-markdown"
for P in P1-platform P2-governance P3-applications-a P4-applications-b; do
  repos=$(python3 -c "import json;print(' '.join(json.load(open('partitions.json'))['$P']))")
  rb=(); ib=(); for r in $repos; do rb+=(--repository-bundle "rmp/$r"); ib+=(--input-bundle "rmp/$r"); done
  echo "== $P"
  if [ ! -s receipts/validate-$P.json ]; then install/topo/bin/l9-topology validate-packet --repo-root ${TOPOLOGY_CHECKOUT:?set TOPOLOGY_CHECKOUT} --input-bundle packets/$P "${rb[@]}" > receipts/validate-$P.json; echo "validate exit $?"; fi
  for F in $FORMATS; do install/topo/bin/l9-topology render-report --repo-root ${TOPOLOGY_CHECKOUT:?set TOPOLOGY_CHECKOUT} --input-bundle packets/$P --format $F --out reports/$P/$F > reports/render-$P-$F.log 2>&1; echo "render $F exit $?"; done
  install/topo/bin/l9-topology verify-determinism --repo-root ${TOPOLOGY_CHECKOUT:?set TOPOLOGY_CHECKOUT} "${ib[@]}" > receipts/determinism-$P.json; echo "determinism exit $?"
done
