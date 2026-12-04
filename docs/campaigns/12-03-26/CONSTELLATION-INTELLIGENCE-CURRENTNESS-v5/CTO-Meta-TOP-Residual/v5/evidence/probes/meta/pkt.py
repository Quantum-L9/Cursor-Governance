import hashlib
import json
import sys

for f in sys.argv[1:]:
    try:
        raw = open(f, "rb").read()
        p = json.loads(raw)
    except Exception as e:
        print(f, "ERR", e)
        continue
    pl = p.get("payload", {})
    c = pl.get("interpretation_coverage") or p.get("interpretation_coverage")
    diags = [d.get("code") for d in pl.get("diagnostics", [])]
    covd = sorted(
        set(
            d
            for d in diags
            if "coverage" in d or "skip" in d or "unsupported" in d or "budget" in d or "trunc" in d
        )
    )
    fams = []
    if c:
        for fam in c.get("families", []):
            fams.append(
                (
                    fam["family_id"],
                    fam["scope_status"],
                    fam["files_claimed"],
                    fam["assertion_count"],
                    {k: v for k, v in fam["files_skipped"].items() if v},
                )
            )
    print("FILE", f)
    print(
        "  packet_version",
        p.get("packet_version"),
        "producer",
        p.get("producer"),
        "sha256(bytes)",
        hashlib.sha256(raw).hexdigest(),
    )
    print("  semantic_hash", p.get("semantic_hash"), "packet_id", p.get("packet_id"))
    print("  coverage keys", sorted(c.keys()) if c else None)
    if c:
        print("  tracked_tree", c.get("tracked_tree"), "receipt", c.get("tracked_coverage_receipt"))
        for x in fams:
            print("   fam", x)
    print("  diag codes(coverage-ish)", covd, "n_diag", len(diags))
    print("  all diag codes", sorted(set(diags)))
    src = pl.get("source") or p.get("source") or {}
    print("  top keys", sorted(p.keys()), "payload keys", sorted(pl.keys()))
