#!/usr/bin/env bash
# Reproduce every MATH-QS number from a clean venv.
#   bash reproduce.sh [out_dir]
# Network is used only to fetch the hash-locked wheels into a wheelhouse;
# install and every measurement then run offline (--offline --no-index).
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
OUT="${1:-$HERE/out/run-$(date -u +%Y%m%dT%H%M%SZ)}"
PY="${PYTHON312:-python3.12}"
mkdir -p "$OUT"
cd "$HERE"

# 1. wheelhouse, hash-verified against requirements.lock (uv pip compile --generate-hashes)
uv venv -q --seed -p "$PY" "$OUT/tools"
"$OUT/tools/bin/pip" download -q --require-hashes --only-binary=:all: \
  -r requirements.lock -d "$OUT/wheelhouse"
( cd "$OUT/wheelhouse" && sha256sum ./*.whl ) > "$OUT/wheelhouse.sha256"

# 2. clean venv, offline install from the wheelhouse only
uv venv -q -p "$PY" "$OUT/venv"
uv pip install -q --offline --no-index --find-links "$OUT/wheelhouse" --require-hashes \
  -p "$OUT/venv/bin/python" -r requirements.lock

# 3. A19 benchmark, then the test suite + receipt (A02, A04, A06-A14, baselines)
"$OUT/venv/bin/python" -I scripts/bench.py "$OUT/bench.json" > "$OUT/bench.log"
"$OUT/venv/bin/python" -I scripts/compare.py "$OUT/compare.json" > "$OUT/compare.log"
# optional: re-run the relayed W6 replay (external data, read before running) on this venv
if [ -n "${W6_REPLAY_DIR:-}" ]; then
  ( cd "$W6_REPLAY_DIR" && sha256sum -c --ignore-missing SHA256SUMS \
      && "$OUT/venv/bin/python" -I replay/portfolio.py ) > "$OUT/replay.log" 2>&1
fi
"$OUT/venv/bin/python" -I scripts/receipt.py "$OUT" "$OUT/wheelhouse"
echo "receipt: $OUT/receipt.yaml"
