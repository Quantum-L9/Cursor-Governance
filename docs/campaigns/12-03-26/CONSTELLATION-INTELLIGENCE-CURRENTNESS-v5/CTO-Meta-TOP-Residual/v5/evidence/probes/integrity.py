import hashlib
import json
import os
import sys
import zipfile

pack, out = sys.argv[1], sys.argv[2]


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def safe_extract(zp, dest):
    os.makedirs(dest, exist_ok=True)
    with zipfile.ZipFile(zp) as z:
        for i in z.infolist():
            n = i.filename
            if n.startswith("/") or ".." in n.split("/"):
                print("UNSAFE MEMBER", n)
                continue
            z.extract(i, dest)
            # report symlinks/attrs
            mode = (i.external_attr >> 16) & 0o170000
            if mode == 0o120000:
                print("SYMLINK MEMBER", n)


print("== V4 SHA256SUMS.json")
sums = json.load(open(os.path.join(pack, "SHA256SUMS.json")))["sha256_by_path"]
allfiles = set()
for r, d, f in os.walk(pack):
    for x in f:
        allfiles.add(os.path.relpath(os.path.join(r, x), pack))
bad = 0
for p, h in sorted(sums.items()):
    fp = os.path.join(pack, p)
    if not os.path.exists(fp):
        print("MISSING", p)
        bad += 1
        continue
    a = sha(fp)
    if a != h:
        print("MISMATCH", p, a, h)
        bad += 1
print("listed", len(sums), "mismatches/missing", bad)
print("unlisted files:", sorted(allfiles - set(sums) - {"SHA256SUMS.json"}))

v2 = os.path.join(out, "v2")
v3 = os.path.join(out, "v3")
safe_extract(os.path.join(pack, "provenance/predecessor-v2.zip"), v2)
safe_extract(os.path.join(pack, "provenance/predecessor-v3.zip"), v3)

print("== predecessor-members.json vs V2 zip")
mem = json.load(open(os.path.join(pack, "provenance/predecessor-members.json")))
print(
    "archive sha claim matches",
    mem["archive_sha256"] == sha(os.path.join(pack, "provenance/predecessor-v2.zip")),
)
root2 = os.path.join(v2, "cto-constellation-campaign")
b = 0
for p, h in mem["member_sha256"].items():
    a = sha(os.path.join(root2, p))
    if a != h:
        print("V2 MEMBER MISMATCH", p)
        b += 1
print("members", len(mem["member_sha256"]), "mismatch", b)
# V2 internal SHA256SUMS
print("== V2 internal SHA256SUMS")
b = 0
n = 0
for line in open(os.path.join(root2, "SHA256SUMS")):
    line = line.strip()
    if not line:
        continue
    h, p = line.split(None, 1)
    p = p.lstrip("*")
    n += 1
    fp = os.path.join(root2, p)
    if not os.path.exists(fp):
        print("V2 SUM MISSING", p)
        b += 1
        continue
    if sha(fp) != h:
        print("V2 SUM MISMATCH", p)
        b += 1
print("v2 sums", n, "bad", b)

print("== V3 internal SHA256SUMS.json")
root3 = os.path.join(v3, "CTO-Meta-TOP-Residual")
s3 = json.load(open(os.path.join(root3, "SHA256SUMS.json")))
s3 = s3.get("sha256_by_path", s3)
b = 0
for p, h in s3.items():
    fp = os.path.join(root3, p)
    if not os.path.exists(fp):
        print("V3 SUM MISSING", p)
        b += 1
        continue
    if sha(fp) != h:
        print("V3 SUM MISMATCH", p)
        b += 1
print("v3 sums", len(s3), "bad", b)

print("== V3 embedded items vs V4 copies")
for p in [
    "provenance/predecessor-v2.zip",
    "provenance/agent-handoff-2026-12-03.md",
    "provenance/predecessor-members.json",
]:
    print(p, "identical V3==V4:", sha(os.path.join(root3, p)) == sha(os.path.join(pack, p)))

print("== V3 -> V4 per-path diff status")
for r, d, f in os.walk(root3):
    for x in f:
        rp = os.path.relpath(os.path.join(r, x), root3)
        v4p = os.path.join(pack, rp)
        st = (
            "ABSENT_IN_V4"
            if not os.path.exists(v4p)
            else ("SAME" if sha(v4p) == sha(os.path.join(r, x)) else "CHANGED")
        )
        print(" ", st, rp)
