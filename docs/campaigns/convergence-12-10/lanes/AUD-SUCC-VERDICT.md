# Lane AUD-SUCC-VERDICT — Auditor successor: verdict and merge policy consume the verified skill verdict

Repository: Quantum-L9/Cursor-Governance. Brief-Kind: builder. Date: 2026-12-10.

The lane's authority is the master CTO relay "FOUNDATION ADMISSION COMPLETE: REACTIVATION" (operator, 2026-12-10). It runs after lane AUD-SUCC-SKILL (#1911) and is stacked on it, because #1911 defines the skill evidence this lane consumes. The architecture is frozen except this successor work. No PEC; the legacy auditor stays suspended.

The lane works from these inputs:
- the file map [`../../12-10-26/successor-prep/auditor-file-map.md`](../../12-10-26/successor-prep/auditor-file-map.md) §2, the rows for `audit_verdict.py`, `audit_verdict.schema.json` and `merge_policy.py`;
- the scope document [`../../12-10-26/auditor-skill/01-bound-auditor-realization-and-legacy-cto-audit-retirement.md`](../../12-10-26/auditor-skill/01-bound-auditor-realization-and-legacy-cto-audit-retirement.md), cited as `AUD:<line>`;
- #1911's `SKILL.md`, `swarm-auditor-profile.md` and `swarm-audit.schema.json` (`l9.pr-audit.swarm-audit/v2`).

The lane was governed by `l9.projection/coding-agent-execution@1`, ADMITTED_AND_CURRENT at bundle `acbd296b0714`. The authority checkout was `Quantum-L9/.github` at `f45e1d3`, a deep checkout equal to its `origin/main`.

## Spec

| # | Requirement | Source |
|---|---|---|
| 1 | `audit_verdict.py` consumes the verified skill verdict and evidence from the #1911 lifecycle. The `l9.audit-verdict/v1` grammar stays here. No new verifier is added. | AUD:384, AUD:494 |
| 2 | `audit_verdict.schema.json` is extended only as far as the verification-PR and evidence lines require. Any version change is explicit and justified. | AUD:379-382 |
| 3 | `merge_policy.py` requires verified bound-skill evidence, no Unknown obligations, no weakened criteria and no subject mismatch. Every existing check is kept, and it fails closed. | AUD:390-406, AUD:495 |
| 4 | New tests fail on main for each new requirement. The existing verdict and merge-policy tests pass unmodified. | brief |
| 5 | The lane touches none of `session_role.py`, `cto_mode.py`, the MODE files, the #1911 skill files or the `auditor_mode` binding. | brief |

## Grammar added (optional lines; a verdict without them is unchanged)

```
Verification PR: <owner>/<repo>#<n>
Audit evidence: <owner>/<repo>:<path>/swarm-audit.json@<40-hex commit> sha256:<64-hex digest>
```

- **Verification PR** is the Auditor's own PR. It may not be the audited PR, and a verdict may carry only one such line.
- **Audit evidence** names the `swarm-audit.json` of a skill bundle published at a commit, plus that bundle's `evidence_binding.digest`. A verdict may carry only one such line.

## What `verify` checks (`audit_verdict.verify_skill_evidence`)

1. It reads `swarm-audit.json` at the cited commit, then every file named in its `evidence_binding.files`, into a scratch directory.
2. It re-verifies them with the skill's own `swarm_audit.verify` (#1911). That re-derives the census, the probes, the judgment, the conclusion and the binding. No second verifier is written.
3. It checks three things against the verdict:
   - the cited digest equals the bundle's own digest;
   - the bundle audits the same repository, PR and head;
   - the conclusion fits the verdict: a PASS needs `NO_FINDINGS`, and a FAIL may not rest on `NO_FINDINGS`.

| Refusal | When |
|---|---|
| `AUDIT_EVIDENCE_UNREADABLE` | a bundle file is absent at the commit, or the origin read fails |
| `AUDIT_EVIDENCE_UNVERIFIED` | the bundle is not JSON, binds another digest, names unsafe paths, or fails `swarm_audit.verify` |
| `AUDIT_EVIDENCE_SUBJECT_MISMATCH` | the bundle audits another repository, PR or head (AUD:405) |
| `AUDIT_EVIDENCE_UNRESOLVED` | a PASS over a bundle that still holds blockers, including `bind:F-AUD-DCB` (AUD:403) |
| `AUDIT_EVIDENCE_CONTRADICTED` | a PASS over `FINDINGS`, or a FAIL over `NO_FINDINGS` |
| `VERIFICATION_PR_MALFORMED`, `AUDIT_EVIDENCE_MALFORMED` | a line that does not match its form, or is repeated |

## What `merge_policy.evaluate` adds

| Finding | When |
|---|---|
| `SKILL_EVIDENCE_UNVERIFIED`, `SKILL_EVIDENCE_UNRESOLVED`, `SKILL_EVIDENCE_SUBJECT_MISMATCH` | `verify` refused the cited bundle (mapped from the refusals above) |
| `SKILL_EVIDENCE_MISSING` | `require_skill_evidence=True` and the PASS cites no bundle (AUD:402) |
| `CRITERION_DROPPED` | a criterion that a FAIL on this PR established (an `expect:fail` audit test or a closure witness test) is absent from the PASS's `Audit tests:` (AUD:404) |
| `CRITERION_CHANGED` | the PASS names that criterion with other bytes than the latest FAIL that witnessed it (AUD:332, AUD:404) |
| `CRITERIA_UNREADABLE` | the earlier verdicts cannot be read, so a dropped criterion cannot be ruled out |

Every existing check is kept: live required checks, the audit tests re-read at the live head, the supersede refusal and pure-merge carry.

## Decisions (lane-local)

- **The schema stays `l9.audit-verdict/v1`.** `verification_pr` and `audit_evidence` are optional properties, added in place exactly as lane A4 added `closures`, `audit_tests` and `obligations`. Every v1 record validates unchanged, so a breaking version is not warranted. The existing exact-record test (`test_a_pass_line_parses_into_a_schema_valid_record`) still passes unmodified.
- **`VERDICT_GRAMMAR` is unchanged.** It lists the lines verdicts most often get wrong, and `test_audit_friction_verdict.py` (outside this lane) pins it in the module docstring. The two new lines are documented in their own docstring block.
- **`SKILL_EVIDENCE_MISSING` is behind `require_skill_evidence` (default `False`).** An unconditional requirement reaches `cto_campaign.ready_check` and test files outside this lane, and it would make every ready-to-merge wait on evidence that cannot conclude `NO_FINDINGS` while F-AUD-DCB is pending. **CTO ANSWER (#1920, 2026-12-11): keep option (b).** The legacy auditor is suspended and no successor auditor is commissioned yet, so turning the requirement on would refuse every merge. It is switched on in a later lane, when the successor auditor is commissioned. A verdict that does cite evidence is enforced in full today.
- **Criteria checks apply to every PASS, with or without evidence.** A criterion a FAIL established may not be dropped or rewritten silently. A refresh is accepted only through a new FAIL that witnesses the new bytes. Adding this changed no existing test outcome: 871 coupled tests passed before the tests were added.
- **Pure-merge carry-forward is unchanged.** AUD:406 forbids carry-forward unless admitted independent-audit law permits it. The same CTO ANSWER (#1920, 2026-12-11) keeps B2's `pure_merge_carry` unchanged.
- **`GhRestTree` reuses `audit_verdict.GhRestFiles`.** One REST file reader now serves both audit tests and skill evidence, so the two cannot drift. Its behavior is unchanged, and `test_rest_tree_client` passes unmodified.
- **The scratch directory is not a write to the subject.** `verify_skill_evidence` writes the fetched bundle only into a `tempfile` directory, because `swarm_audit.verify` reads from a directory. Nothing is written to any repository.

## Verification

| Check | Result |
|---|---|
| `tests/ops/autonomy/test_audit_verdict.py` | 89 passed (17 new test functions, 23 new cases) |
| `tests/ops/autonomy/test_merge_policy.py` | 50 passed (12 new) |
| New tests against the stack base (`git archive fc634688`) | 31 fail, as required. The 2 positive controls pass on both. |
| Coupled suites (all `test_audit_verdict*`, `test_merge_policy*`, `test_require_audit`, the readiness, supersede, CTO and stack-safe-merge suites) plus `tests/skills/l9_pr_audit/`, with the new tests | 1060 passed |
| `ruff check`, `ruff format --check` on the changed Python | clean |
| Full suite | NOT RUN (gate); CI owns it |

## Residual

- **NO_FINDINGS is unreachable** until F-AUD-DCB is admitted and bound (#1911). Until then, a PASS that cites evidence is refused `AUDIT_EVIDENCE_UNRESOLVED`, which is correct per AUD:146-148.
- **`require_skill_evidence` defaults to `False`** by CTO ANSWER. It is switched on in the lane that commissions the successor auditor.
- **Pure-merge carry-forward (AUD:406)** is unchanged by CTO ANSWER, pending admitted independent-audit law.
