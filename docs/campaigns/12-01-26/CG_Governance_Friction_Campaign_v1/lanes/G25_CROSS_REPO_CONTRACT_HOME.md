# Lane G25: Durable, versioned home for cross-repository contracts (consumer side)

## MANIFEST

- Campaign `CG-GOV-FRICTION-2026-12-01-v1`, lane `G25` (CROSS_REPO_CONTRACT_HOME), priority P3-LOW, wave 3.
- Write: `Quantum-L9/Cursor-Governance` only, only the paths under WRITE PATHS. Base: fetched `origin/main`
  (design base `9d8be07b`; recheck at bootstrap).
- Read-only: everything else, including `Quantum-L9/.github`.
- Items: approved addition 4.
- Dependencies: none.

## OBJECTIVE

A frozen contract that several repositories build to has no stated home or owner rule, so it lives in chat or in one consumer's tree.

## EVIDENCE (rev1 citations verified 2026-11-30 at `23e69af7`; rev2 citations 2026-12-01 at `9d8be07b`. Between the two only `AGENTS.md` (append), `governance/cto-mode/MODE.yaml` (#1207), `tests/ops/autonomy/test_cto_reports_to_master.py`, `environment/program-execution/scripts/run_campaign.py` and brief folders changed; recheck MODE.yaml line numbers at bootstrap)

- Canonical owner: `Quantum-L9/.github` `semantics/contracts.yaml` (`l9.contracts/global@1`, scope `l9_global_cross_boundary_contracts`; authority checkout @ `d0d2927`, lines 1-29).
- L9-OWNER-001 (`semantics/invariants.yaml:25-32` there): one owner per concept; projection does not transfer ownership.
- Consumed here via `generated/governance/domain_contracts_conformance/` and bound by `governance/authority-bindings/` (rule 64); local schemas `contracts/schemas/canonical.schema.*_contract.v1.yaml`.

## PROPOSED FIX (one bounded change)

The contract text itself lives in `Quantum-L9/.github` (one file per contract id and version, frozen once published; a change is a new version; owner = the repository that owns the semantics) and is projected here. This lane writes the consumer side only: `docs/CROSS_REPO_CONTRACTS.md` stating that rule, how to cite `<contract-id>@<version>` in a lane brief, and that a CTO never freezes a contract inside a consumer tree.

## WRITE PATHS

- `docs/CROSS_REPO_CONTRACTS.md` (new)

## TESTS

- doc link check run by `make pr`

## DECISION

none here; the `.github` side is owned there (CAMPAIGN.md §D).

## NON-GOALS

- No gate, test or merge-authority weakening. A finding that would loosen what a session may do is a
  CTO-QUESTION, not a fix.
- No edit outside WRITE PATHS. No protected root file except as listed, and then append-only.
- Never run `ops/scripts/tests` as a directory; run the named test files.

## DONE

- Targeted tests above pass; `PR_REMEDIATE=0 make pr` green; one PR; `CTO-STATUS: ready-to-merge <pr> <head>`.
