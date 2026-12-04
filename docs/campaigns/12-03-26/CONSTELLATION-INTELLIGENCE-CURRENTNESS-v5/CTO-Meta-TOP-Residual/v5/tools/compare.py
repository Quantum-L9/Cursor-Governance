import json
import subprocess
import sys

repo, base, head = sys.argv[1:4]
o = subprocess.run(
    ["gh", "api", "--method", "GET", f"repos/Quantum-L9/{repo}/compare/{base}...{head}"],
    capture_output=True,
    text=True,
)
if o.returncode:
    print("ERR", o.stderr[:300])
    sys.exit(1)
c = json.loads(o.stdout)
print("status", c["status"], "ahead", c["ahead_by"], "behind", c["behind_by"])
for m in c["commits"]:
    print(m["sha"][:10], m["commit"]["message"].splitlines()[0][:100])
for f in c["files"]:
    print(f["status"][:1], f["filename"])
