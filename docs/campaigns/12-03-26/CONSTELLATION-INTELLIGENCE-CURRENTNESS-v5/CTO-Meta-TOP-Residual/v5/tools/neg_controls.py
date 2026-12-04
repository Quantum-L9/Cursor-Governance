"""Negative controls: each mutation of gen_v5.py must make its self-check exit non-zero."""

import subprocess
import sys
from pathlib import Path

SRC = Path(sys.argv[1]).read_text()
V4 = sys.argv[2]
OUTDIR = sys.argv[3]
PY = sys.executable
MUTATIONS = {
    "R1 without H-MEM-REL": ('"producer_release", W, ["R0"]', '"producer_release", W, ["M3b"]'),
    "active depends on parked": ('W, ["H-DRIFT-D", "H-GRAPH"]', 'W, ["H-DRIFT-D", "H-CTRL"]'),
    "case routed to superseded": ('route["A04"] = ["M1", "H-CI"]', 'route["A04"] = ["T4"]'),
    "missing subclaims": ('"Z03": ["Z03.m1', '"Z03x": ["Z03.m1'),
    "trace drift": ('(("X07", "T3"), ', "("),
    "cycle": ('"evidence_only", W, ["M2", "M1"]', '"evidence_only", W, ["M2", "M1", "M3b"]'),
}
ok = True
for name, (old, new) in MUTATIONS.items():
    assert SRC.count(old) == 1, name
    mutated = Path(OUTDIR) / "neg_gen.py"
    mutated.write_text(SRC.replace(old, new))
    p = subprocess.run(
        [PY, "-I", str(mutated), V4, str(Path(OUTDIR) / "negout")], capture_output=True, text=True
    )
    verdict = "CAUGHT" if p.returncode != 0 else "MISSED"
    ok &= verdict == "CAUGHT"
    print(
        f"{verdict}: {name}: {p.stdout.strip().splitlines()[0] if p.stdout.strip() else p.stderr.strip()[:120]}"
    )
sys.exit(0 if ok else 1)
