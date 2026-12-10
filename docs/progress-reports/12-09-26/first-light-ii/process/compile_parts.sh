#!/bin/bash
cd ${FL_ROOT:?set FL_ROOT}/fl3
for P in P1-platform P2-governance P3-applications-a P4-applications-b; do
  args=()
  for r in $(python3 -c "import json;print(' '.join(json.load(open('partitions.json'))['$P']))"); do args+=(--input-bundle "rmp/$r"); done
  echo "== $P"; install/topo/bin/l9-topology compile-packet --repo-root ${TOPOLOGY_CHECKOUT:?set TOPOLOGY_CHECKOUT} "${args[@]}" --out "packets/$P"; echo "exit $?"
done
