# V2 — one attributable observed utilization outcome

Campaign `scu-2026-12` · sub-campaign `scu-2026-12-governance` · lane `V2` (V2–V5) · docs only.
Evidence read at Cursor-Governance `main@60ca938d3035409cc432cf16e35696fbd195edce` and the
GitHub REST state of `Quantum-L9/Cursor-Governance` #1523–#1533 on 2026-12-06.

## The outcome

On 2026-12-05, the auditor-mode binding was restored by G1 (#1523, merge `e94ed397`). Auditor
mode then ran bound to the admitted projections `l9.projection/auditor-execution@1` and
`l9.projection/pr-audit@1`.

Its independent audits returned **seven `AUDIT FAIL` verdicts at pre-merge heads of five pull
requests**: #1523, #1525, #1530, #1531 and #1532. Five of the seven name a distinct defect in the
lane's own change, one per PR. The other two are #1525's second and third FAILs, which arose from
the audit process itself rather than the lane (step 4). Every one of the five PRs
merged only at a head that carries a well-formed `AUDIT PASS` from the same declared auditor,
with required CI green at that head.

The *observed* utilization is this: governance projections, consumed through a mode binding,
made the auditor act as an enforceable pre-merge check that caught real defects. It is a count
of caught-and-repaired defects. It is not a value, a time saving or a rate.

## Attribution chain

Each step names its receipt and the command that reproduces it. `R` is the repository
`Quantum-L9/Cursor-Governance`.

### Step 1 — before G1, auditor mode could not bind

| Receipt | Evidence |
|---|---|
| `governance/auditor-mode/MODE.yaml:61@2ff6c4a0b4dbebcad89d1f66ab61c8a67fe674db` | selects `governance/authority-bindings/auditor-execution.yaml` |
| `git ls-tree` at `2ff6c4a` | that file is absent, so `projection_mode` raises `BINDING_ABSENT`, and auditor mode cannot be ACTIVE. Recorded independently as census finding F8 in `docs/campaigns/scu-2026-12/P4-census.md@60ca938` (merged in #1525). |

```bash
git show 2ff6c4a:governance/auditor-mode/MODE.yaml | sed -n 61p
git ls-tree --name-only 2ff6c4a governance/authority-bindings/ | grep -c auditor   # 0
```

### Step 2 — G1 restored the binding, pinned to a compiler-produced bundle

| Receipt | Evidence |
|---|---|
| #1523 (REST `GET repos/R/pulls/1523`) | merged `2026-12-05T22:22:54Z`, merge commit `e94ed3973b3f1a59741f8fb090ec0aaabb3b9941`, head `251ac7b54f5b2f454a7f1ba2e5543ee17dfe9f0b` |
| `governance/authority-bindings/auditor-execution.yaml@e94ed397` | present; added by commit `0cb03a80` |
| `generated/governance/auditor_execution/bundle.lock.json@e94ed397` | the compiler projection lock: `projection_profile.ref l9.projection/auditor-execution@1`, digest `sha256:67dc9b094ae69554c40349213122739777dc9b78391a2b4708d880e52b854937`, authority revision `acbd296b0714d83000e4262c737e4aa34ace32d3` |

```bash
gh api repos/Quantum-L9/Cursor-Governance/pulls/1523 --jq '.merged_at, .merge_commit_sha, .head.sha'
git ls-tree --name-only e94ed3973b3f governance/authority-bindings/ | grep auditor
git log --diff-filter=A --format='%h %ad' --date=iso -- governance/authority-bindings/auditor-execution.yaml
git show e94ed3973b3f:generated/governance/auditor_execution/bundle.lock.json \
  | python3 -c 'import json,sys;d=json.load(sys.stdin);print(d["authority"]["revision"],d["projection_profile"]["ref"],d["projection_profile"]["digest"])'
```

### Step 3 — auditor mode was ACTIVE on the bound projections (activation witness)

Every verdict comment in step 4 opens with the auditor's own activation report. That report
states that auditor mode is ACTIVE, that `l9.projection/auditor-execution@1` and
`l9.projection/pr-audit@1` are `ADMITTED_AND_CURRENT`, and that the authority root is at
`7ed3ac5` (non-shallow, HEAD == origin/main).

- On #1523, the report is for a worktree of the G1 head `e3183167`, before merge.
- On #1530, #1531 and #1525, the report is for main `b8aff95`, which contains `e94ed397`.

This is a self-report quoted inside the verdict. Its independent corroboration is step 2: the
binding exists and its bundle lock pins the admitted profile digest.

The P5 witness (`docs/campaigns/scu-2026-12/P5-witness.md@60ca938`) records G1
(`ops/autonomy/auditor_mode.py`, `tests/ops/autonomy/test_auditor_mode.py`) as the dependency
closure of the auditor-mode blocker.

```bash
gh api repos/Quantum-L9/Cursor-Governance/issues/comments/7446896109 --jq .body | sed -n 6p
sed -n 20,30p docs/campaigns/scu-2026-12/P5-witness.md
```

### Step 4 — independent verification: seven FAIL verdicts at pre-merge heads

Every row is a REST issue-comment id, parsed by `ops/autonomy/audit_verdict.py`
`parse_comment` (schema `l9.audit-verdict/v1`). The declared auditor in each is
`session_01FYrDGZkHcvjgANpYL5TGsc`.

| PR | FAIL comment id | FAIL head | Defect named (lane's own change) | Executable criterion delivered |
|---|---|---|---|---|
| #1523 | `7446004927` | `e3183167affc` | G1-3 not met: a schema-invalid binding was reported BLOCKED under a reason naming a fault that did not occur (`VERIFIER_JUDGED_ANOTHER_BINDING`), not REJECTED with its own reason | `tests/ops/autonomy/test_auditor_mode.py::test_audit_schema_invalid_binding_is_rejected_as_malformed` (sha256 `b5a5fdab…4879`) |
| #1525 | `7446861467` | `9b2b3328e203` | the census missed binding sites its own R4 command finds, including a second silent-acceptance consumer (`campaign_authority.py:330-339`, F1b) | `test_scu_p4_census_audit.py` (final sha256 `0c95ba6a…c6cd`) |
| #1530 | `7446896109` | `0baba23fabbb` | `check_alternative_evaluation` accepted a contract that compares Strategic Value before three of the four hard constraints | `tests/ops/autonomy/test_architect_mode_a2_audit.py` (sha256 `69289752…3564`) |
| #1531 | `7447023266` | `4e2c6987e12c` | required CI red: the PR's own test asserted exit 0 without controlling the launch-preflight stub it depends on (rules/95 test defect, uncontrolled environment) | none added (the PR's own test was the criterion) |
| #1532 | `7447159856` | `7605d368afa4` | `planner_mode.appraise` coerced scalar `evidence` / `quantities` character by character. Combined non-equivalent quantities were accepted, and a non-list "evidence" was counted as evidenced. | `tests/ops/autonomy/test_planner_sv_appraisal_audit.py` (sha256 `ca9bfe8c…7ee3`) |

**#1525's second and third FAILs** (`7447174745` and `7447427827`) are not lane defects, and they
are **excluded** from the defect count. Both name head `0cad6f1`.
- `7447174745` was issued at a **new** head: `0cad6f1` followed the first FAIL's head `9b2b3328`.
  It was caused by the auditor's own test location (`tests/governance/`, collected by no required
  check).
- `7447427827` was issued at the **unchanged** head `0cad6f1`. It re-issued a corrective patch,
  because the patch in `7447174745` was a pure rename that missed the `parents[3]` edit.
- They show a cost of the audit mechanism itself, recorded here, not hidden.

**PRs audited PASS at the first audited head:** #1524 (`7446045891`), #1526 (`7446116502`),
#1527 (`7446434764`), #1528 (`7447031130`), #1529 (`7446793626`) and #1533 (`7447419601`). For
these, the audit found nothing, and that is reported as such.

```bash
for n in $(seq 1523 1533); do
  gh api "repos/Quantum-L9/Cursor-Governance/issues/$n/comments?per_page=100" > "c$n.json"
done
# parse every verdict with the repository's own parser
python3 - "$PWD" <<'EOF'
import sys, json, dataclasses
sys.path.insert(0, sys.argv[1])
from ops.autonomy import audit_verdict as av
for n in range(1523, 1534):
    for x in json.load(open(f"c{n}.json")):
        if av.is_verdict_comment(x):
            r = dataclasses.asdict(av.parse_comment(x))
            print(n, x["id"], r.get("verdict") or r.get("reason"), (r.get("head_sha") or "")[:12])
EOF
```

### Step 5 — each FAIL was repaired at the root and re-audited to PASS at the merged head

`audit_verdict.verify(repo, pr, head_sha, GhRestClient())` accepts a verdict only at the PR's
live head, and only where no two verdicts at that head disagree. It returns a `VerdictRecord`
for each PR, as below.

| PR | PASS comment id | PASS head = merged head | Auditor test at that head (sha256 prefix, expected = observed) | Check runs at that head |
|---|---|---|---|---|
| #1523 | `7446399622` | `251ac7b54f5b2f454a7f1ba2e5543ee17dfe9f0b` | `b5a5fdab` = `b5a5fdab` | success 23, skipped 2, cancelled 1 |
| #1525 | `7447712828` | `e77e49ca432fa7aa2bb4fc342380e20cf9b2247b` | `0c95ba6a` = `0c95ba6a` | success 23, skipped 2, cancelled 1 |
| #1530 | `7447165878` | `2294f175be8ac484c8a0de99f3f619fb6a1486ac` | `69289752` = `69289752` | success 23, skipped 2, cancelled 1 |
| #1531 | `7447166052` | `edf20f16099b56104b4cc45256fe318e05eb9acf` | n/a | success 23, skipped 2, cancelled 1 |
| #1532 | `7447559283` | `597ebbb65bc9521cf7570a2f52db85b52110d62f` | `ca9bfe8c` = `ca9bfe8c` | success 23, skipped 2, cancelled 1 |

At #1532, a second, earlier PASS (`7447419419` at `d0ffb0cc`) is superseded by the PASS at
the later head.

In each check-run row:
- The single `cancelled` run is a duplicate `pr / body` run that was superseded by a successful
  run of the same check at the same head (shown for #1525 by check runs `145857693559`
  cancelled and `145857694557` success).
- The two `skipped` are the `issue` job.

```bash
python3 - "$PWD" <<'EOF'
import sys, dataclasses
sys.path.insert(0, sys.argv[1])
from ops.autonomy import audit_verdict as av
heads = {1523: "251ac7b54f5b2f454a7f1ba2e5543ee17dfe9f0b", 1525: "e77e49ca432fa7aa2bb4fc342380e20cf9b2247b",
         1530: "2294f175be8ac484c8a0de99f3f619fb6a1486ac", 1531: "edf20f16099b56104b4cc45256fe318e05eb9acf",
         1532: "597ebbb65bc9521cf7570a2f52db85b52110d62f"}
for pr, h in heads.items():
    r = dataclasses.asdict(av.verify("Quantum-L9/Cursor-Governance", pr, h, av.GhRestClient()))
    print(pr, r.get("verdict"), r.get("head_sha"), r.get("comment_id"))
EOF
git show 251ac7b54f5b:tests/ops/autonomy/test_auditor_mode.py | sha256sum
git show e77e49ca432f:tests/ops/scripts/test_scu_p4_census_audit.py | sha256sum
git show 2294f175be8a:tests/ops/autonomy/test_architect_mode_a2_audit.py | sha256sum
git show 597ebbb65bc9:tests/ops/autonomy/test_planner_sv_appraisal_audit.py | sha256sum
for h in 251ac7b54f5b2f454a7f1ba2e5543ee17dfe9f0b e77e49ca432fa7aa2bb4fc342380e20cf9b2247b \
         2294f175be8ac484c8a0de99f3f619fb6a1486ac edf20f16099b56104b4cc45256fe318e05eb9acf \
         597ebbb65bc9521cf7570a2f52db85b52110d62f; do
  gh api "repos/Quantum-L9/Cursor-Governance/commits/$h/check-runs?per_page=100" \
    --jq '[.check_runs[]|.conclusion]|group_by(.)|map("\(.[0])=\(length)")|join(" ")'
done
```

### Step 6 — campaign record: each merge landed after its PASS

| PR | PASS comment created | `merged_at` | Merge commit |
|---|---|---|---|
| #1523 | 2026-12-05T22:09:40Z | 2026-12-05T22:22:54Z | `e94ed3973b3f` |
| #1530 | 2026-12-05T22:55:38Z | 2026-12-05T23:07:41Z | `0df46ef6f4f6` |
| #1531 | 2026-12-05T22:55:39Z | 2026-12-05T23:11:53Z | `76fcb8c75bee` |
| #1532 | 2026-12-05T23:25:14Z | 2026-12-05T23:45:02Z | `cd430e482e82` |
| #1525 | 2026-12-05T23:37:13Z | 2026-12-05T23:52:58Z | `60ca938d3035` |

```bash
for n in 1523 1525 1530 1531 1532; do
  gh api repos/Quantum-L9/Cursor-Governance/pulls/$n --jq '"#\(.number) \(.merged_at) \(.merge_commit_sha) \(.head.sha)"'
done
```

## What this record does not claim

| Quantity | Status | Why |
|---|---|---|
| **Strategic Value** of the outcome | **UNKNOWN** | Its required inputs are not evidenced. For example, the consequence and likelihood of each defect reaching main, and the cost of the audit itself. No number in this document is a Strategic Value. The counts (7 FAIL verdicts, 5 lane defects, 5 PRs) are observations, not value. |
| **Recovered agent time** | **UNKNOWN** | Not measured. No receipt records the agent time a defect would have cost after merge. |
| **Founder attention** | **UNKNOWN** | Not measured. Comment authorship carries no identity on this surface: builder, auditor and CTO all post as the operator's account (`ops/autonomy/audit_verdict.py` module docstring; `docs/DEGRADED_MODE_CONTRACT.md`). So no receipt attributes attention to the founder. |
| **Elapsed acceleration** | **UNKNOWN** | Observed elapsed FAIL→PASS intervals are #1523 22m21s, #1530 20m25s, #1531 11m01s, #1532 30m03s (to the merged-head PASS) and #1525 63m30s. These are elapsed **durations** of remediation, not acceleration: there is no counterfactual baseline. |
| **Compounding** (e.g. later audits cheaper, or fewer defects in later lanes) | **UNRESOLVED** | Not evidenced by any receipt in #1523–#1533. |

These quantities are distinct. None is summed with, converted into, or equated with another,
and none is inferred from the defect count.

## Limits of the attribution

- **Counterfactual not evidenced.** That these defects would have merged without the audit is
  not proven. Every check run that completed was success or skipped at four of the five FAIL
  heads: `e3183167` (#1523), `9b2b3328` (#1525), `0baba23f` (#1530) and `7605d368` (#1532). CI
  had not stopped those four. At `4e2c6987` (#1531), `Analyze (central Core)` was a failure, so
  that defect was also visible to CI. The record shows the audit caught all five before merge.
  It does not show that nothing else would have.

  ```bash
  for h in e3183167affc23b8b301fa5f817628c527e74f39 9b2b3328e203318038f794c463f31562854d7f8e \
           0baba23fabbb6522433c6e7cdac6ed96368042ad 4e2c6987e12c5724d5811ba6f59e363459e4a2a2 \
           7605d368afa463f510a9af04d168bd7bebf8f057; do
    gh api "repos/Quantum-L9/Cursor-Governance/commits/$h/check-runs?per_page=100" \
      --jq '[.check_runs[]|select(.conclusion!="success" and .conclusion!="skipped")|"\(.name)=\(.conclusion)"]'
  done
  ```
- **Auditor identity is declared, not proven.** The `Auditor:` line names the session. As
  `audit_verdict.py` states, the record "cannot prove which session typed the comment".
- **Merge was not gated by the verdict mechanically.** `audit_verdict.py` is not wired into any
  merge path (its docstring defers that to D10). The PASS-before-merge ordering in step 6 is
  observed, not enforced.
