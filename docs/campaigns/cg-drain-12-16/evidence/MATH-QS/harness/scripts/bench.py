"""A19: run bench_one.py in fresh interpreters; write bench.json."""

import json
import statistics
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
out = Path(sys.argv[1])
py = sys.executable


def one(*args):
    r = subprocess.run([py, "-I", str(HERE / "bench_one.py"), *args], capture_output=True, text=True, check=True)
    return json.loads(r.stdout.strip().splitlines()[-1])


imports = [one("import") for _ in range(7)]
result = {
    "class": "measured",
    "note": "every number below was observed in this run; nothing is modeled",
    "cold_import": {
        "what": "fresh interpreter: import numpy, scipy.optimize (OS page cache warm)",
        "runs": 7,
        "median_s": statistics.median(r["cold_import_s"] for r in imports),
        "min_s": min(r["cold_import_s"] for r in imports),
        "max_s": max(r["cold_import_s"] for r in imports),
        "maxrss_kib_median": statistics.median(r["maxrss_kib"] for r in imports),
    },
    "sizes": [one("solve", str(n), str(reps)) for n, reps in ((12, 21), (50, 7), (200, 3))],
}
out.write_text(json.dumps(result, indent=2) + "\n")
print(json.dumps(result, indent=2))
