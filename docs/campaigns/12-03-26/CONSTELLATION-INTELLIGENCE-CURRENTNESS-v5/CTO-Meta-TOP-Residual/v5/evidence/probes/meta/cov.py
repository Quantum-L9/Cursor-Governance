import collections
import json
import sys

for f in sys.argv[1:]:
    r = json.load(open(f))
    print("FILE", f)
    print(" keys", sorted(r.keys()))
    for k in sorted(r.keys()):
        if k != "entries":
            v = json.dumps(r[k])
            print("  ", k, "=", v[:400])
    ents = r.get("entries", [])
    c = collections.Counter((e.get("disposition"), e.get("carrier"), e.get("reason")) for e in ents)
    for k, v in sorted(c.items(), key=str):
        print("   disp", k, v)
    for e in ents:
        if e.get("disposition") != "indexed" or e.get("carrier") not in ("central_manifest",):
            if e.get("carrier") == "inventory_only":
                continue
            print(
                "   nonindexed",
                {
                    k: e.get(k)
                    for k in ("path", "disposition", "carrier", "reason", "mode", "object_type")
                },
            )
    inv = [e["path"] for e in ents if e.get("carrier") == "inventory_only"]
    print("   inventory_only sample", inv[:8], "n", len(inv))
