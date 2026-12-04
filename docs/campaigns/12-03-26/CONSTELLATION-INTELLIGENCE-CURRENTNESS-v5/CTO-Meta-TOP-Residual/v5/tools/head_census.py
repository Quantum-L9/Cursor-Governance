import json
import subprocess
import sys

for r in sys.argv[1:]:
    o = subprocess.run(
        ["gh", "api", "--method", "GET", f"repos/Quantum-L9/{r}/commits/main"],
        capture_output=True,
        text=True,
    )
    if o.returncode:
        print(r, "ERR", o.stderr.strip()[:160])
        continue
    c = json.loads(o.stdout)
    print(
        r,
        c["sha"][:12],
        c["commit"]["committer"]["date"],
        c["commit"]["message"].splitlines()[0][:80],
    )
