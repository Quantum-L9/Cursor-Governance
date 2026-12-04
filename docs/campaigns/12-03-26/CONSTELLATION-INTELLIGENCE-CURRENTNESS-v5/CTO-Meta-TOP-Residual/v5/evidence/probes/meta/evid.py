import json
import sys

p = json.load(open(sys.argv[1]))
pl = p["payload"]
print("subject", json.dumps(p.get("subject"))[:300])
print("source_snapshot", json.dumps(p.get("source_snapshot"))[:300])
print("repositories[0]", json.dumps(pl["repositories"][0])[:600])
ev = pl["evidence"]
print("evidence keys", sorted(ev[0].keys()))
for e in ev[:2]:
    print("evidence", json.dumps(e)[:500])
asr = pl["assertions"]
print("assertion keys", sorted(asr[0].keys()))
for a in asr[:2]:
    print("assertion", json.dumps(a)[:700])
wf = [a for a in asr if "workflow" in a.get("extractor_id", "")][:1]
for a in wf:
    print("wf assertion", json.dumps(a)[:700])
print("artifact keys", sorted(pl["artifacts"][0].keys()))
print("artifact0", json.dumps(pl["artifacts"][0])[:400])
