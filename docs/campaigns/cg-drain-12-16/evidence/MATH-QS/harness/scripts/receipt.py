"""Write receipt.yaml for one qualification run.

usage: receipt.py <out_dir> <wheelhouse_dir>
Runs the test suite (junit xml) and reads <out_dir>/bench.json, then writes
<out_dir>/receipt.yaml. A gate is PASS only if every test mapped to it ran and
passed; a gate with no evidence is PENDING, never PASS.
"""

import datetime as dt
import hashlib
import json
import os
import platform
import subprocess
import sys
from pathlib import Path

import defusedxml.ElementTree as ET  # junit xml; no entity or DTD expansion
import numpy
import scipy
import threadpoolctl
import yaml

ROOT = Path(__file__).resolve().parents[1]
out = Path(sys.argv[1])
wheelhouse = Path(sys.argv[2])

CEG = {
    "repository": "Quantum-L9/Cognitive.Engine.Graphs",
    "commit": "59db96ec35147599635f2a1bfcce88190558b002",
    "requires_python": ">=3.12,<3.13",
    "numpy_locked": "2.5.5",
    "numpy_cp312_manylinux_x86_64_sha256": "704d819265e5d1064d932968e9ee85fff2103ccc78c05b878c06943ba27b8507",
}

GATES = {
    "A04": ["tests/test_a04_random_and_cases.py", "tests/test_pack04_cases.py::test_a04"],
    "A06": ["tests/test_a06_a13_statuses.py::test_a06"],
    "A07": ["tests/test_a07_validation.py"],
    "A08": ["tests/test_a08_constraints.py"],
    "A09": ["tests/test_a09_a10_model_ablations.py::test_a09", "tests/test_pack04_cases.py::test_a09"],
    "A10": ["tests/test_a09_a10_model_ablations.py::test_a10", "tests/test_pack04_cases.py::test_a10"],
    "A11": ["tests/test_a11_unknowns.py"],
    "A12": ["tests/test_a12_a14_ties_invariance.py::test_a12"],
    "A13": ["tests/test_a06_a13_statuses.py::test_a13"],
    "A14": ["tests/test_a12_a14_ties_invariance.py::test_a14"],
    "baselines": ["tests/test_baselines.py"],
    "A03": ["tests/test_w6_fixture.py::test_a03"],
    "A05": ["tests/test_w6_fixture.py::test_a05"],
}


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


junit = out / "junit.xml"
proc = subprocess.run([str(Path(sys.executable).parent / "pytest"), "-q", "-p", "no:cacheprovider",
                       f"--junitxml={junit}", "tests/"], cwd=ROOT, capture_output=True, text=True)
(out / "pytest.log").write_text(proc.stdout + proc.stderr)

cases = []
for tc in ET.parse(junit).getroot().iter("testcase"):
    mod = tc.get("classname", "").replace(".", "/") + ".py"
    nodeid = f"{mod}::{tc.get('name')}"
    failed = any(child.tag in ("failure", "error") for child in tc)
    skipped = any(child.tag == "skipped" for child in tc)
    cases.append({"nodeid": nodeid, "outcome": "failed" if failed else "skipped" if skipped else "passed"})

gates = {}
for gate, prefixes in GATES.items():
    sel = [c for c in cases if any(c["nodeid"].startswith(p) for p in prefixes)]
    n_pass = sum(c["outcome"] == "passed" for c in sel)
    if not sel:
        status = "PENDING"
    elif n_pass == len(sel):
        status = "PASS"
    else:
        status = "FAIL"
    gates[gate] = {"status": status, "tests": len(sel), "passed": n_pass,
                   "failed": [c["nodeid"] for c in sel if c["outcome"] != "passed"], "selectors": prefixes}

wheels = {w.name: sha256(w) for w in sorted(wheelhouse.glob("*.whl"))}
np_wheel = [k for k in wheels if k.startswith("numpy-")]
a02_ok = (numpy.__version__ == CEG["numpy_locked"] and platform.python_version().startswith("3.12.")
          and len(np_wheel) == 1 and wheels[np_wheel[0]] == CEG["numpy_cp312_manylinux_x86_64_sha256"])
gates["A02"] = {"status": "PASS" if a02_ok else "FAIL",
                "evidence": "numpy version == CEG lock and installed numpy wheel sha256 == CEG uv.lock cp312 x86_64 hash"}

bench = json.loads((out / "bench.json").read_text()) if (out / "bench.json").exists() else None
gates["A19"] = {"status": "PASS" if bench and all(
    s["statuses"] == ["OPTIMAL"] and s["checker_feasible"] for s in bench["sizes"]) else ("PENDING" if not bench else "FAIL"),
    "evidence": "bench.json: separate setup/solve/validation medians, cold import, peak memory at n=12,50,200"}

harness = sorted(p for p in ROOT.rglob("*") if p.is_file() and "out" not in p.relative_to(ROOT).parts
                 and "__pycache__" not in p.parts and p.suffix in (".py", ".sh", ".lock", ".in", ".md", ".json"))
receipt = {
    "schema": "l9.math-qs.receipt.v1",
    "lane": "MATH-QS",
    "campaign": "cg-drain-12-16",
    "spec": "lane brief SPEC (docs/campaigns/cg-drain-12-16/lanes/MATH-CTO.md absent from Cursor-Governance origin/main)",
    "created_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
    "environment": {
        "python": platform.python_version(),
        "implementation": platform.python_implementation(),
        "numpy": numpy.__version__,
        "scipy": scipy.__version__,
        "platform": platform.platform(),
        "machine": platform.machine(),
        "cpu_count": os.cpu_count(),
        "affinity_cpus": len(os.sched_getaffinity(0)),
        "thread_env": {k: os.environ.get(k) for k in
                       ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "HIGHS_THREADS")},
        "threadpools": [{k: v for k, v in tp.items() if k in ("user_api", "internal_api", "num_threads", "version")}
                        for tp in threadpoolctl.threadpool_info()],
        "highs_threads_note": "milp exposes no thread option; HiGHS ran with its default thread settings (HiGHS thread count not measured)",
        "wheels_sha256": wheels,
        "ceg_constraint_source": CEG,
    },
    "solver_settings": {"presolve": True, "mip_rel_gap": 0.0, "objective_abs_tolerance": 1e-6,
                        "tie_rel_tolerance": 1e-9, "random_seeds": "20261221..20261320 (100)"},
    "pytest": {"exit_code": proc.returncode, "total": len(cases),
               "passed": sum(c["outcome"] == "passed" for c in cases),
               "failed": sum(c["outcome"] == "failed" for c in cases),
               "skipped": sum(c["outcome"] == "skipped" for c in cases)},
    "gates": dict(sorted(gates.items())),
    "bench": bench,
    "harness_sha256": {str(p.relative_to(ROOT)): sha256(p) for p in harness},
    "compare": (lambda c: {"class": "measured", "before_after_summary": c["before_after"]["summary"],
                           "fixed_budget": {k: v for k, v in c["fixed_budget_capacity"].items() if k != "ladder"}}
                )(json.loads((out / "compare.json").read_text())) if (out / "compare.json").exists() else None,
    "w6_replay": {"class": "measured", "log": (out / "replay.log").read_text().splitlines()}
                 if (out / "replay.log").exists() else None,
    "outputs_sha256": {n: sha256(out / n) for n in ("junit.xml", "pytest.log", "bench.json", "compare.json",
                                                    "replay.log") if (out / n).exists()},
}
(out / "receipt.yaml").write_text(yaml.safe_dump(receipt, sort_keys=False, width=120))
print(yaml.safe_dump({"pytest": receipt["pytest"], "gates": {k: v["status"] for k, v in receipt["gates"].items()}},
                     sort_keys=False))
