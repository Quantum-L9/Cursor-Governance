import pathlib
import sys

S = pathlib.Path(sys.argv[1]) / "stage/v5"
R = [
    (
        "05-discovery-evidence-register.md",
        "| EV-20 | `validate_working_plan.py` on V5 (predecessor V4) | this package | see [`15-validation-receipt.json`](15-validation-receipt.json) | EXECUTED |",
        "| EV-20 | `validate_working_plan.py` on V5 (predecessor V4) | this package | see [`15-validation-receipt.json`](15-validation-receipt.json) | EXECUTED |\n"
        "| EV-21 | Public C1 `GET /healthz` (no credential) | 2026-12-03T23:59Z | package 3.0.0, schema 2.2.0, store postgres healthy, projection none/disabled; agrees with DECISIONS.yaml U02-C1-SERVED (03:31Z) | EXECUTED (read-only) |\n"
        "| EV-22 | Head re-pin via REST before packaging (`tools/head_census.py`, `tools/compare.py`) | 2026-12-04 | Meta `540e13f` and TOP `1adca2d` unchanged. Memory `2b98bfa`→`7e6568b`, 3 commits (3.4.5, `runtime.py` readiness only); no cited seam changed | EXECUTED |\n"
        "| EV-23 | Recorded owner decisions for this campaign | CG `e8c1bdc` `docs/campaigns/12-03-26/constellation-intelligence/DECISIONS.yaml` | VIEW-OWNER, P3-TARGET, RELEASE-BEFORE-CI, ADR-ACCEPT, HX3 bound (see `11`); waves 1–2 merged (Meta #165–#181, TOP #72–#81); no campaign PR open | EXECUTED (read) |",
    ),
    (
        "05-discovery-evidence-register.md",
        "- Any C1, production, or deployed-runtime probe: out of authorized scope.",
        "- Any credentialed C1, production or deployed-runtime probe is out of authorized scope (only the public unauthenticated `/healthz` was read, EV-21).",
    ),
    (
        "05-discovery-evidence-register.md",
        "U-V5-01 deployed Memory build on C1 ·",
        "U-V5-01 exact commit of the C1 Memory build (version 3.0.0 is known, EV-21) ·",
    ),
    (
        "02-authority-revision-census.md",
        "| Operator intent | O01–O10 (V4 `01-intent-and-scope.md`), this assignment | 2026-12-03 | O10 locked; R2 terminal; H-CTRL/H-CI parked |",
        "| Operator intent | O01–O10 (V4 `01-intent-and-scope.md`), this assignment | 2026-12-03 | O10 locked; R2 terminal; H-CTRL/H-CI parked |\n"
        "| Recorded owner decisions | CG `docs/campaigns/12-03-26/constellation-intelligence/DECISIONS.yaml` | `e8c1bdc` | VIEW-OWNER, P3-TARGET, RELEASE-BEFORE-CI, ADR-ACCEPT, HX3 bind V5 ([register](11-operator-decision-register.md)); open: C1-UPGRADE, CARRIER-POLICY, RELEASE-SET → OD-12, OD-11, OD-09 |",
    ),
    (
        "02-authority-revision-census.md",
        "| `2b98bfa1790a543fe3b110f5fd0416576436d84d` (package 3.4.4) | `4f3c7622` |",
        "| discovery at `2b98bfa1790a543fe3b110f5fd0416576436d84d` (3.4.4); re-pinned main `7e6568b2c77d` (3.4.5) before packaging | `4f3c7622` |",
    ),
]
for f, a, b in R:
    p = S / f
    t = p.read_text()
    if t.count(a) != 1:
        raise SystemExit(f"{f}: {t.count(a)} x {a[:50]!r}")
    p.write_text(t.replace(a, b))
print("ok", len(R))
