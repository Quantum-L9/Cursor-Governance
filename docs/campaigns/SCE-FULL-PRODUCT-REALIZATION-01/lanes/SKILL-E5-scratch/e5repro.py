"""SX-9 and SX-11 on the current skill, with synthetic packs only."""
import copy
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import time
from collections import Counter
from pathlib import Path

W = "/root/.l9/gov-worktrees/skill-e2__SKILL-E4/skills/l9-architecture-expression"
A = "/root/.l9/authority/.github"
R = "d00784301547a2e3fd97ff2fbb36b22093d7deff"
C = "/home/user/quantum-l9/l9-semantic-compiler-engine"
os.environ.update(L9_SEMANTIC_COMPILER_SRC=C, L9_AUTHORITY_ROOT=A)
sys.path[:0] = [W + "/tests", W + "/scripts"]
import specimens as S  # noqa: E402

CASES = "conformance/fixture-cases.yaml"


def qualify(made):
    t = time.time()
    done = subprocess.run(
        [sys.executable, "-B", W + "/scripts/qualify_compiler_input.py", "qualify", str(made.pack),
         "--reference-donor", str(made.donor)], capture_output=True, text=True)
    return json.loads(done.stdout), len(done.stdout), time.time() - t


def grown(n):
    made = S.dependency(Path(tempfile.mkdtemp()), R, Path(A))
    cases = made.files[CASES]["fixture_cases"]
    first = cases[0]
    for i in range(n):
        case = copy.deepcopy(first)
        case["id"] = f"tally.more_{i}"
        case["when"]["steps"][0]["request"] = {"entries": [i, i + 1, 5]}
        case["expect"]["assertions"][0]["operand"] = 2 * i + 6
        cases.append(case)
    return made.write()


print("SX-9")
for n in (0, 100, 400):
    report, size, seconds = qualify(grown(n))
    rows = report["for_review"].get("values_absent_from_their_evidence", [])
    where = Counter(r.get("artifact", "?").split("/")[-1] for r in rows)
    print(n, report["outcome"], "rows", len(rows), dict(where), f"{size/1e6:.2f} MB {seconds:.1f}s")
print("one row:", json.dumps(rows[-1])[:400])

print("SX-11: one rule of a generated operation weakened, acceptance unchanged")
made = S.dependency_with_behavior(Path(tempfile.mkdtemp()), R, Path(A))
guard = made.files["behavior/record-loan.yaml"]["steps"]
limit = next(s for s in guard if s.get("guard", {}).get("require", {}).get("op") == "le")
limit["guard"]["require"]["op"] = "lt"
report, *_ = qualify(made.write())
print("weakened comparison:", report["outcome"], [f["code"] for f in report["findings"]])
print("topics that mention it:", [k for k, v in report["for_review"].items() if "lt" in json.dumps(v)][:3])
