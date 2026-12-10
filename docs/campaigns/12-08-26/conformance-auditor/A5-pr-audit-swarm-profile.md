# A5: PR Audit skill reused by the single swarm auditor

Campaign `conformance-auditor-2026-12-08`, lane A5, repository `Quantum-L9/Cursor-Governance`.

## Objective

Give the single swarm auditor the deterministic, read-only machinery of `skills/l9-pr-audit`
as a declared `swarm-auditor` profile. It runs in one session with no subagents. It covers:

- the change census (`scripts/build_change_ledger.py`);
- the deterministic closure (`scripts/deterministic_closure.py`);
- the mutation probe (`scripts/execute_mutation_probe.py`);
- the five beyond-CI probes of `references/semantic-lane.md`: adversarial input, base
  discrimination, merged tree, CI causality and ingress reachability.

Resolve conflicts A–D of the source analysis in the skill's own contract. The full multi-agent
workflow stays unchanged as the `deep-audit` profile.

Source (advisory, not law): `docs/campaigns/12-07-26/conformance-auditor/PR Audit skill ->
auditor 1.md` at `3ac557e` (PR #1608, operator-owned), §5.

## Write paths

- `skills/l9-pr-audit/` (SKILL.md, references/, scripts/, schemas/)
- `tests/skills/l9_pr_audit/`
- this file

## Non-goals

- No change to the auditor launch (A1), to `audit_verdict.py` / merge policy (A4), or to
  publication gates (A3).
- No new audit schema duplicating `audit-output.schema.json`. The swarm output is a separate
  evidence artifact, not an audit.
- No hand-edited generated registries.

## Acceptance criteria

1. A documented, tested entrypoint runs census, deterministic closure and the applicable probes
   for one PR head in a single process. It writes nothing outside its output directory and makes
   no git or GitHub mutation. A test asserts no mutation.
2. Its output marks the topology single-auditor, and the skill's validator rejects a
   swarm-profile bundle that claims independent-verifier evidence (negative test).
3. SKILL.md states how conflicts A–D are resolved. The deep-audit workflow's behavior is
   unchanged: the existing `tests/skills/l9_pr_audit` tests pass unchanged.
4. (CTO directive M-A5-2.) For a repository with admitted subjects, the profile emits and
   evaluates composition obligations using existing verifier mechanisms only (no new engine).
   An obligation is `UNKNOWN` when its mechanism's output is absent, never PASS. The
   obligations are:
   - (a) previously admitted subjects stay verifiable;
   - (b) new records carry owner authority;
   - (c) predecessor identities keep their meaning;
   - (d) the candidate/admitted classification is preserved;
   - (e) the native compiler/consumer resolves the change, and registration passing is not
     enough;
   - (f) the exact integrated subject is reviewed, consumed from the CTO combined proof
     (Conflict C).
   Witness: Quantum-L9/.github#331 had green CI and an individual delta PASS, yet broke the
   approved v3.48 subject that #324 edited in place.
5. Negative tests for item 4: registration passes but the consumer rejects, so the obligation
   is not closed; absent scanner output is not treated as fixed. Also tested: a mechanism
   that is not on the list, evidence bound to another revision, a `FAIL` line hidden behind
   passing checks, and an edited obligation caught by `verify`.

## Conflict resolutions (as implemented)

| Conflict | Resolution | Enforced by |
|---|---|---|
| A delegation | No semantic lane and no verifier. The output pins `topology: single-auditor`, `semantic_lanes: 0` and `independent_verification: NOT_PERFORMED`. | `schemas/swarm-audit.schema.json` constants. `swarm_audit.py verify` rejects lane, verifier, judgment and receipt files, `verifier_lane` / `verifications` keys and `provenance: independent-verifier`. `assemble_audit.py` refuses a swarm bundle. |
| B mutation | The audit phase is read-only. Test realization is the auditor role's separate phase. | No git or gh call. Executions run in a disposable copy under `--out/scratch` with `TMPDIR` confined there. A test with `git` and `gh` shims plus before/after digests proves both. |
| C integration | Merged-tree claims consume the CTO `cto_integrate.py` receipt. Without it they are `UNKNOWN`. | `probe_merged_tree` validates with `cto_integrate.validate_receipt` and requires the repository, a non-diagnosis purpose and every related frozen head. |
| M-A5-2 composition | The obligations close only on the recorded output of an allow-listed existing mechanism (`MECHANISMS`: `.github` validators in the `registration` role, Cursor-Governance projection and binding verifiers in the `native_consumer` role) bound to the head. (f) closes from the CTO receipt. | `evaluate_composition`. `verify` re-derives it from the bundled evidence. |
| D activation | Used by an auditor session started by the `/auditor` launch (A1), never ad hoc. | Documented contract. Auditor mode already sets `skill_presence_alone_activates: false`, and the skill stays `disable-model-invocation: true`. The script holds no activation authority to check. |

## Deliverables

- `skills/l9-pr-audit/scripts/swarm_audit.py` (`run`, `verify`)
- `skills/l9-pr-audit/schemas/swarm-audit.schema.json`
- `skills/l9-pr-audit/schemas/composition-evidence.schema.json` (M-A5-2)
- `skills/l9-pr-audit/references/swarm-auditor-profile.md`
- `skills/l9-pr-audit/SKILL.md`: the Profiles section and the load-map entry
- `skills/l9-pr-audit/scripts/assemble_audit.py`: refuses a swarm bundle
- `tests/skills/l9_pr_audit/test_swarm_auditor_profile.py`
