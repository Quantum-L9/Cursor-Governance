"""Build two tampered successors (checksums recomputed) that the package validator must refuse."""

import hashlib
import json
import subprocess
import sys
import zipfile

zpath, v4zip, policy, outdir, validator, py = sys.argv[1:7]
src = zipfile.ZipFile(zpath)
d = {i.filename: src.read(i.filename) for i in src.infolist()}
R = "CTO-Meta-TOP-Residual/"


def build(name, mut):
    e = dict(d)
    mut(e)
    s = {
        k[len(R) :]: hashlib.sha256(v).hexdigest()
        for k, v in e.items()
        if k != R + "SHA256SUMS.json"
    }
    e[R + "SHA256SUMS.json"] = json.dumps({"sha256_by_path": s}).encode()
    p = f"{outdir}/{name}"
    with zipfile.ZipFile(p, "w") as z:
        for k, v in e.items():
            z.writestr(k, v)
    return p


def o10(e):
    g = json.loads(e[R + "v5/planning/task-graph.json"])
    g["scope_lock"]["fleet_rollout"] = True
    e[R + "v5/planning/task-graph.json"] = json.dumps(g).encode()


res = []
for name, desc, mut in [
    (
        "neg-v4edit.zip",
        "append one byte to V4 CTO-KICKOFF.md (SHA256SUMS recomputed)",
        lambda e: e.__setitem__(R + "CTO-KICKOFF.md", e[R + "CTO-KICKOFF.md"] + b"x"),
    ),
    ("neg-o10.zip", "v5 task-graph scope_lock.fleet_rollout=true (SHA256SUMS recomputed)", o10),
]:
    p = build(name, mut)
    r = subprocess.run(
        [
            py,
            "-I",
            validator,
            p,
            "--predecessor",
            v4zip,
            "--graph",
            "v5/planning/task-graph.json",
            "--allowed-relation",
            "depends_on",
            "--policy",
            policy,
        ],
        capture_output=True,
        text=True,
    )
    out = json.loads(r.stdout)
    res.append(
        {
            "mutation": desc,
            "expected": "FAIL",
            "exit_code": r.returncode,
            "observed": f"{out['status']} {out.get('error', '')}",
        }
    )
json.dump(
    {"validator": validator, "validator_negative_controls": res},
    open(f"{outdir}/VALIDATION-NEGATIVES.json", "w"),
    indent=2,
)
print(json.dumps(res, indent=1))
