# PRA-1 — l9-pr-audit skill defects (D1–D3)

Operator directive, relayed by the master CTO (2026-12-06). Builder lane, one PR in
`Quantum-L9/Cursor-Governance`. Write paths: `skills/l9-pr-audit/**` and this spec.

## Step 0: verification (EST)

Checked at `origin/main` `48a5438` on 2026-12-06 at about 19:15 EST. No open PR touches
`skills/l9-pr-audit/` (every open PR's file list was read over REST). All three defects are
present and in scope.

| Item | State on main | Reproduced |
|---|---|---|
| D1 | `deterministic_closure.py` `dependency_delta_lines()` builds `stable_id("DEP", pr, path, raw[0], text)` from the line text alone | Yes. A synthetic `package-lock.json` patch that repeats `"dev": true` and `"license": "MIT"` yields duplicate `CLOSE-*` ids. The original l9-meta-injector #173/#174 evidence was not read; it is not in this session's scope. |
| D2 | `build_audit_bundle.py` `mirrored_claim_status()` maps an `AUDIT_DOMAIN` PASS to SUPPORTED unconditionally. `assemble_audit.py` stamps CHANGE_DISCIPLINE probes SURVIVED only when the verification-run receipt is complete. | Yes. With the receipt absent and zero findings, `run_audit.py finalize` fails at "validate audit.json": `material SUPPORTED claim … requires all applicable falsification probes to SURVIVE`. |
| D3 | `semantic-lane.md` never mentions `required_workflows`. It states the COMPLETENESS/SCOPE rule but not how to satisfy it when the root cause is another class. | Not applicable (documentation) |

## Changes

- **D1** ([`deterministic_closure.py`](../../../../skills/l9-pr-audit/scripts/deterministic_closure.py)):
  the DEP id is unique per occurrence. The first occurrence of a `(direction, text)` keeps the
  text-only id, and each repeat adds its ordinal. Ids are deterministic across runs, and unchanged
  wherever nothing repeats.
- **D2** ([`build_audit_bundle.py`](../../../../skills/l9-pr-audit/scripts/build_audit_bundle.py)):
  a material `AUDIT_DOMAIN` claim whose domain is PASS mirrors SUPPORTED only when it has probes
  and all of them SURVIVED; otherwise it mirrors UNKNOWN. Non-PASS mappings and non-material claims
  are unchanged. The validator is not relaxed: a claim stays SUPPORTED only with every probe
  SURVIVED.
- **D3** ([`references/semantic-lane.md`](../../../../skills/l9-pr-audit/references/semantic-lane.md)):
  - The lane brief and the `readiness` row state that `merge_rules.required_workflows` conclusions
    gate readiness exactly like `required_status_checks`. This matches `assemble_audit.py`
    `workflows_green`.
  - A new section states the COMPLETENESS/SCOPE linkage rule for PARTIAL/NOT_MET, even when the
    root cause is a CORRECTNESS, CONTRACT or CROSS_PR finding. It also says how to link the two:
    list both ids in the requirement's `finding_ids`, and have the gap finding cite the
    root-cause id in `observed` with the same evidence. The assembler is not relaxed (CTO ruling).

## Acceptance criteria

- `self_test.py` `check_dependency_delta_ids_unique` covers repeated identical `+` lockfile lines.
  The DEPENDENCY_CAUSALITY closure ids are unique and identical across two runs, and the first
  occurrence's id is unchanged. It fails on `origin/main` with duplicate `CLOSE-*` ids and passes
  on the PR.
- `self_test.py` `check_finalize_without_receipt` builds a real single-PR run directory with the
  receipt absent and zero change-discipline findings. `run_audit.py finalize` must PASS with
  convergence NOT_CONVERGED, and no SUPPORTED domain claim may have an unsurvived probe. It fails
  on `origin/main` with the reported validator errors and passes on the PR.
- `semantic-lane.md` states that `required_workflows` gate readiness like
  `required_status_checks`, and states the COMPLETENESS/SCOPE linkage rule for PARTIAL/NOT_MET.
- `python3 skills/l9-pr-audit/scripts/self_test.py` passes in full. No existing test is skipped,
  weakened or deleted. `tests/skills/l9_pr_audit/` stays green: 80 passed.
