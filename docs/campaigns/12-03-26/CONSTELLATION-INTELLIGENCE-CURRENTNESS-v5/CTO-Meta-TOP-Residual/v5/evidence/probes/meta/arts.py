import json
import sys

p = json.load(open(sys.argv[1]))
pl = p["payload"]
paths = []
for a in pl.get("artifacts", []):
    paths.append(
        a.get("path") or a.get("relative_path") or a.get("source_path") or a.get("artifact_id")
    )
print("   artifacts:", sorted(str(x) for x in paths)[:20])
print("   source_snapshot:", json.dumps(p.get("source_snapshot"))[:300])
asr = pl.get("assertions", [])
print("   n_assertions", len(asr))
for a in asr[:0]:
    pass
srcs = sorted(
    set(str(a.get("source_path") or (a.get("evidence") or {}).get("source_path")) for a in asr)
)
print("   assertion source paths:", srcs[:20])
for d in pl.get("diagnostics", []):
    if d["code"] not in ("folders-not-emitted",):
        print("   diag", d["code"], d.get("severity"), json.dumps(d.get("details"))[:160])
