import json
import subprocess
import sys

for r in sys.argv[1:]:
    out = subprocess.run(
        [
            "gh",
            "api",
            "--method",
            "GET",
            f"repos/Quantum-L9/{r}/pulls?state=all&per_page=20&sort=updated&direction=desc",
        ],
        capture_output=True,
        text=True,
    )
    print("==", r, out.returncode, out.stderr.strip()[:200])
    if out.returncode == 0:
        for p in json.loads(out.stdout):
            print(
                p["number"],
                p["state"],
                p.get("merged_at") or "-",
                p["updated_at"],
                p["head"]["ref"],
                "|",
                p["title"][:90],
            )
