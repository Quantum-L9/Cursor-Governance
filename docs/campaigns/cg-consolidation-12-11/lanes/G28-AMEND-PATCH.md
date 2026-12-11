# Lane G28-AMEND-PATCH — campaign cg-consolidation-12-11

Copy of the CTO lane brief (CTO session `session_017xwbxvJ7QdzetnFhzKPGCJ`; original at
`.l9/cto-mode/lanes/G28-AMEND-PATCH.md` in the CTO workspace). Brief-Kind: builder.
Carried in PR #2011 (`claude/dcc-receipt-regen`).

## Spec

- Produce a `git apply`-able plain unified diff to
  `tests/ops/autonomy/test_g28_contracts_conformance_v2_rebind.py`. It accepts
  `l9.projection/contracts-conformance@1` ONLY as the value of `successor_of.predecessor` in JSON
  files under `generated/governance/domain_contracts_conformance/receipts/`, and it keeps failing
  every other @1, including any other @1 inside those receipts. Change nothing else, and forge no
  auditor trailer.
- In a scratch copy of #2011's head with the patch applied, the whole g28 test file passes.
- Negative control: in that scratch copy, a stray @1 in one tracked non-receipt file, and in one
  non-predecessor field of a receipt, each make the test fail. Record both runs in this doc.
- The live test file on the branch stays byte-identical. The patch is only staged.

Context: #2011 regenerates the six receipts with the pinned compiler (authority `acbd296b`,
compiler `eeac5d28`), and the producer writes the `successor_of` lineage field. The master decided
(M-ANS-CG-02) that the operator applies a narrow g28 amendment, because the file is auditor-owned.

## Deliverable

- Patch: [`G28-AMEND-PATCH/g28-successor-lineage.patch`](G28-AMEND-PATCH/g28-successor-lineage.patch).
  It is a plain `git diff` against blob `9b20ae9ec` of the test file, and it touches only that file.
- sha256: `80acd065dc1124554d946abc942f9c3dd3257b969c190d4c65b689e3ff70fe3c`
- Operator apply, run from the repository root on this branch:
  `git apply docs/campaigns/cg-consolidation-12-11/lanes/G28-AMEND-PATCH/g28-successor-lineage.patch`
- Mechanism: check 1 drops a receipt from `leftover` only when it is a `.json` under
  `generated/governance/domain_contracts_conformance/receipts/` and, with every
  `successor_of.predecessor == @1` entry removed, its re-serialised JSON contains no @1 at all.
  A key, any other field, a list element, or a substring that names @1 still fails it, and so does
  every path outside that directory.
- Stored patches are excluded from the whitespace hooks (`.pre-commit-config.yaml`, #1077), so the
  committed bytes stay apply-able.

## Evidence

All runs used a scratch `git clone --shared` of #2011's head `660ffe69731d525f76e2a1af34143c26e59fc520`,
with `pytest -q tests/ops/autonomy/test_g28_contracts_conformance_v2_rebind.py`.

| Run | State | Result |
|---|---|---|
| Baseline | #2011 head, patch not applied | `1 failed, 48 passed`. Check 1 lists the 6 receipts. |
| Positive | patch applied | `49 passed` |
| Negative 1 | patch applied, plus `# NEGATIVE-CONTROL l9.projection/contracts-conformance@1` appended to `governance/host-bindings/cursor.yaml` | `1 failed, 48 passed`. `AssertionError: ['governance/host-bindings/cursor.yaml']` |
| Negative 2 | patch applied, plus `contracts.receipt.json` `successor_of.removed_selections` set to `["l9.projection/contracts-conformance@1"]` | `1 failed, 48 passed`. `AssertionError: ['generated/governance/domain_contracts_conformance/receipts/contracts.receipt.json']` |
| Positive, re-run after reverting both controls | patch applied | `49 passed` |

`git apply --check` of the patch succeeds on this branch. The live test file on the branch is not
modified.
