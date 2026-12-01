# Lane G26: Auditor mode (consumer side): bind the `.github` auditor projection like coding-agent and architect modes

## MANIFEST

- Campaign `CG-GOV-FRICTION-2026-12-01-v1`, lane `G26` (AUDITOR_MODE_CONSUMER), priority P1-HIGH, wave 3.
- Write: `Quantum-L9/Cursor-Governance` only, only the paths under WRITE PATHS. Base: fetched `origin/main`
  (design base `9d8be07b`; recheck at bootstrap).
- Read-only: everything else, including `Quantum-L9/.github`.
- Items: operator ruling 2026-12-01: auditor is a first-class agent with its own projection profile.
- Dependencies: XG1 admitted and released.

## OBJECTIVE

The auditor needs its own projection profile; none of the existing ones fits (architect is closest). The semantics must originate in `Quantum-L9/.github`; Cursor-Governance only binds and verifies them. This lane is designed now and BLOCKED until lane XG1 (owned by `Quantum-L9/.github`) is admitted and released.

## EVIDENCE (rev1 citations verified 2026-11-30 at `23e69af7`; rev2 citations 2026-12-01 at `9d8be07b`. Between the two only `AGENTS.md` (append), `governance/cto-mode/MODE.yaml` (#1207), `tests/ops/autonomy/test_cto_reports_to_master.py`, `environment/program-execution/scripts/run_campaign.py` and brief folders changed; recheck MODE.yaml line numbers at bootstrap)

- Existing modes: `governance/architect-mode/MODE.yaml:12-40` (`l9.cursor-governance.architect-mode/v1`, entrypoint `commands/architect.md`, control `ops/autonomy/architect_mode.py`, implementation `ops/autonomy/projection_mode.py`, state `<workspace>/.l9/architect-mode/session.json`), `governance/coding-agent-mode/MODE.yaml:59-64` (projection `l9.projection/coding-agent-execution@1` bound through `governance/authority-bindings/coding-agent-execution.yaml`), `governance/planner-mode/`, `governance/cto-mode/`.
- Thin control wrapper: `ops/autonomy/coding_agent_mode.py:24-41` (`MODE = ProjectionMode("coding-agent")`).
- Shared implementation: `ops/autonomy/projection_mode.py:649-707` (`ProjectionMode`: contract `governance/<name>-mode/MODE.yaml`, schema `l9.cursor-governance.<name>-mode/v1`, binding presence, ref match and declared verifier, fail closed), `:136-160` (coding-projection binding shape, `binding_profile`, `binding_views`), `:344-345` (roles `coding-agent`, `cto`), `:447-475` (`build_launch_spec` role switch), `:587-600` (`run_verifier`, admitted mode).
- Projection bindings: `governance/projection-bindings/*.yaml` (e.g. `architecture.yaml:12-30`, input `projection_profile_ref: l9.projection/architecture@1` with digest and class); runtime-class bindings in `governance/authority-bindings/coding-agent-execution.yaml`.
- Commands: `commands/architect.md`, `commands/coding-agent.md`, `commands/planner.md`, `commands/lcto.md`.
- Upstream shape: `Quantum-L9/.github` `semantics/projection_profiles.yaml:1454-1479` (`l9.projection/coding-agent-execution@1`, class runtime, consumer Cursor-Governance, selectors by exact id), `semantics/coding_agent_execution_projection.schema.yaml`, `semantics/domain_consumer_bindings.yaml:199-209` (`l9.domain-consumer-binding/coding-agent@1`), admission skill `.claude/skills/l9-projection-admission/` (`AGENTS.md:164`), publication `docs/PROJECTION_PUBLICATION.md` (authority checkout @ `d0d2927`).

## PROPOSED FIX (one bounded change)

Coordinates approved by the operator for the `.github` side (2026-12-01): law `L9-AUDIT-001`, contract `l9.contract/independent-audit@1`, runtime profile `l9.projection/auditor-execution@1` (consumer Cursor-Governance), Semantic Foundation release `v3.46.0`; `l9.projection/pr-audit@1` unchanged and bound alongside (today bound through `skills/l9-pr-audit/integrations/CANONICAL_AUTHORITY_BINDING.yaml`, bundle `generated/governance/pr_audit/bundle.lock.json:133,145`). The one remaining input is the admitted bundle commit; until it exists this lane stays BLOCKED. Then: (1) `governance/auditor-mode/MODE.yaml` (`l9.cursor-governance.auditor-mode/v1`), `projections:` with `l9.projection/auditor-execution@1` (required, runtime binding) and `l9.projection/pr-audit@1` (required, existing bundle), `organization_policy` naming `L9-AUDIT-001` and `l9.contract/independent-audit@1` as the governing law and contract; (2) `ops/autonomy/auditor_mode.py` (`ProjectionMode("auditor")`, same shape as `coding_agent_mode.py`); (3) `commands/auditor.md` (activation, `on` before any audit, read every `load[].views` file); (4) the binding at `governance/authority-bindings/auditor-execution.yaml` (runtime class, like coding-agent-execution) and a `governance/projection-bindings/` entry if XG1 also ships a domain profile; (5) the projected views under `generated/governance/auditor_execution/` produced by the canonical compiler at the admitted bundle commit (never hand-written); the binding pins profile ref, digest, release `v3.46.0` and that commit. `cto_mode.py launch-spec --role auditor` (G03a) makes `auditor_mode.py on` the auditor's first action. Until XG1 exists every file here is designed only; no local semantics are invented.

## WRITE PATHS

- `governance/auditor-mode/MODE.yaml` (new)
- `ops/autonomy/auditor_mode.py` (new)
- `commands/auditor.md` (new)
- `governance/authority-bindings/auditor-execution.yaml` (new)
- `generated/governance/auditor_execution/**` (compiler output only)
- `tests/ops/autonomy/test_auditor_mode.py` (new)

## TESTS

- `auditor_mode.py on` reports ACTIVE against an admitted bundle and BLOCKED/STALE otherwise (same cases as the coding-agent mode tests)
- binding ref and digest match the released profile; a mismatch fails closed

## DECISION

none locally (D15 answered: the operator approved the .github design); BLOCKED on the admitted bundle commit of v3.46.0.

## NON-GOALS

- No gate, test or merge-authority weakening. A finding that would loosen what a session may do is a
  CTO-QUESTION, not a fix.
- No edit outside WRITE PATHS. No protected root file except as listed, and then append-only.
- Never run `ops/scripts/tests` as a directory; run the named test files.

## DONE

- Targeted tests above pass; `PR_REMEDIATE=0 make pr` green; one PR; `CTO-STATUS: ready-to-merge <pr> <head>`.

## Amendment 2026-12-01: write list and order (M15)

After G28 and its admission, one writer. The write list adds: the `BUNDLES` entry in
`tools/authority/produce_projection_bundle.py`; `.github/workflows/l9-projection-bundle-trusted-replay.yml`;
`.github/workflows/l9-projection-bundle-verify.yml`; a parameterised status reader in
`ops/scripts/coding_projection_status.py:62` and `tools/authority/verify_coding_projection.py:32`, with a test that an
auditor binding can never return the coding-agent verdict. The .github CTO supplies the G26 ids, digests and bundles.
Operator (verbatim): "i want the auditor agent bound to its projection just like coding agents and cto's are to their
respective projection views".
