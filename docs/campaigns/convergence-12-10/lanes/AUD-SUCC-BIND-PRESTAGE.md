# Lane AUD-SUCC-BIND-PRESTAGE: Auditor Workstream A rebind to `auditor-execution@2`, pre-staged as a patch

**Status:** pre-staged, not applied. The committed tree still binds the admitted
`l9.projection/auditor-execution@1` (ADR-043, `acbd296b`). The whole F-AUD-EXEC rebind is
[`AUD-SUCC-BIND-PRESTAGE/rebind.patch`](AUD-SUCC-BIND-PRESTAGE/rebind.patch). Apply it only at
the triggers in §4. This lane authors no admission decision (L9-PROMOTION-001;
`authority_model.yaml` `admission_rules.self_admission_without_target_class_authority_forbidden`).
The patch carries the successor's decision record as a commented template, the pattern lane
AUTO-REBIND-PRESTAGE set ([`AUTO-REBIND-PRESTAGE.md`](AUTO-REBIND-PRESTAGE.md) D2, #1913).

**Authority:** master CTO overnight sprint (2026-12-11 02:03Z) lane brief AUD-SUCC-BIND-PRESTAGE,
after `.github#360` merged (`6c3b93ce`). The legacy auditor stays suspended. The architecture is
frozen except for this successor work. No PEC; `.github` is read-only.

**Governing projection:** coding-agent mode ACTIVE, `l9.projection/coding-agent-execution@1`,
ADMITTED_AND_CURRENT, bundle `@acbd296b0714`. Source classes: `l9.source/invariants@1`,
`l9.source/contracts@1`, `l9.source/authority-model@1`. Authority checkout:
`$HOME/.l9/authority/.github`, non-shallow, HEAD equal to origin/main `e2e0bab9fbc3`, which
contains `6c3b93ce`.

**Inputs:**
- [file map §1](../../12-10-26/successor-prep/auditor-file-map.md#1-mode-binding-and-projection-consumption-workstream-a)
  (F-AUD-EXEC rows);
- [scope document](../../12-10-26/auditor-skill/01-bound-auditor-realization-and-legacy-cto-audit-retirement.md)
  `AUD:47-48`, `AUD:94-100`, `AUD:104`, `AUD:488-490`, `AUD:500`.

No stand-down record of the earlier AUD-SUCC-BIND attempt exists in this directory. The blocker
it reported is the brief's text: INVALID_PROFILE with compiler `eeac5d28`,
UNKNOWN_SEMANTIC_OPERATOR with `c45df60`. §3 reproduces both.

## 1. Successor coordinates (read-only, `.github` main)

| Coordinate | Value | Source |
|---|---|---|
| Profile | `l9.projection/auditor-execution@2`, `class: runtime`, `consumer: Cursor-Governance`, `successor_of: @1` | `semantics/projection_profiles.yaml:3606-3657` |
| Payload schema | `l9.projection.auditor-execution/v2` | `:3648`; `semantics/auditor_execution_projection_v2.schema.yaml` |
| Profile digest | `sha256:aae9b046fe7d9f7cb2338e8c4d20db72c9489542335ce8807e573c0886f70ded` | producer `_canonical_digest` of the entry |
| Admission | ADR-046, Semantic Foundation v3.55.0, finalized and merged by #349 | `docs/adr/ADR-046-…md:3,30` |
| Admitted revision | `88f6f96c2c1d7b61d7be3ede05df603f2174110b` (#349 merge) | `git log` |

Digest method: the canonical-JSON digest of the catalog entry, which is
`tools/authority/produce_projection_bundle.py::_canonical_digest`. That method reproduces the
admitted `@1` digest `sha256:67dc9b09…4937` exactly, at `acbd296b`, `88f6f96c`, `6c3b93ce` and
`e2e0bab9`. The `@2` digest is identical at `88f6f96c`, `6c3b93ce` and `e2e0bab9`. The producer
wrote the same `@2` digest into its rehearsal lock (§3).

## 2. What the patch changes

`rebind.patch`: base Cursor-Governance `ff91fa7d18ac`, 6 files, +56/−29, sha256
`3d6d1740f87e8738321a12284cad41d80e1fee01e90b6b06acbe97b33708fa51`. `git apply --check`
passes on this branch.

| F-AUD-EXEC row | File | Change |
|---|---|---|
| `auditor_mode.py` | `ops/autonomy/auditor_mode.py` | Docstrings name `@2` and ADR-046. **No code change.** `held_to_its_profile` (the G1 `VERIFIER_JUDGED_ANOTHER_BINDING` protection, AUD:97, AUD:104) compares against the binding's own `upstream.profile_ref`, so it follows the rebind unchanged. A verdict for `@1`, the coding agent's profile or any other ref stays BLOCKED (§3, "patch only"). |
| MODE.yaml | `governance/auditor-mode/MODE.yaml` | `selection.projections[0].ref` and `basis` move to `@2` / ADR-046; governing-law comment; version 1.1.0. `pr-audit@1` unchanged. |
| `/auditor` | `commands/auditor.md` | Table ref and prose move to `@2`; version 1.1.0. |
| authority binding | `governance/authority-bindings/auditor-execution.yaml` | `profile_ref` `@2`, `profile_digest` `aae9b046…`, `admitted_revision` `88f6f96c`, `PRE-ADMISSION PIN` comment, version `2.0.0-candidate`. The `@1` decision record stays as history. The `@2` decision record is a commented template (D2). `profile_class`, `profile_consumer` and `source_classes` are unchanged: `@2` declares the same three classes in the same order. |
| producer registry | `tools/authority/produce_projection_bundle.py:71` | `BUNDLES` key `auditor-execution@1` → `@2`, same output directory. |
| trusted replay | `.github/workflows/l9-projection-bundle-trusted-replay.yml:84-85` | Matrix profile `@2` for bundle `auditor_execution`. |
| bundle | `generated/governance/auditor_execution/` | **Not in the patch.** It is regenerated through the producer at trigger (b) (AUD:95, AUD:488, AUD:500). |

Unchanged on purpose:
- **F-AUD-DCB rows.** `skills/l9-pr-audit/integrations/CANONICAL_AUTHORITY_BINDING.yaml`,
  `generated/governance/pr_audit/` and `verify_canonical_authority.py` keep `pr-audit@1`. That
  binding is an FND-L4 candidate.
- **Skill dependency and skill integration.** `depends_on_skill: false` and "invokes no skill"
  stay as they are (AUD:47-48, AUD:96, AUD:489-490). The file map gates MODE.yaml's skill
  dependency on F-AUD-DCB as well. The skill's Bind step is pending F-AUD-DCB in lane
  AUD-SUCC-SKILL. This lane changes coordinates only.

### Test pins: not in the patch (auditor-authored)

The binding gate classifies `tests/ops/autonomy/test_auditor_mode.py` and
`tests/ops/autonomy/test_g28_contracts_conformance_v2_rebind.py` as auditor-authored. A builder
never edits them (G13 role gates; `governance/cto-mode/MODE.yaml` `invariants.one_pr_per_lane`).
The patch therefore carries no test hunk. These are the exact pin moves the auditor or the CTO
applies at trigger (b). Each keeps its assertion's strength, and none is removed.

`tests/ops/autonomy/test_auditor_mode.py`:

| Line | From | To |
|---|---|---|
| 57 | `"l9.projection/auditor-execution@1",` | `"l9.projection/auditor-execution@2",` |
| 198 | `AUDITOR_REF = "l9.projection/auditor-execution@1"` | `AUDITOR_REF = "l9.projection/auditor-execution@2"` |
| 201 | `ADMITTED_AT = "acbd296b0714d83000e4262c737e4aa34ace32d3"` | `ADMITTED_AT = "88f6f96c2c1d7b61d7be3ede05df603f2174110b"` |
| 233 | `.startswith("Quantum-L9/.github ADR-043")` | `.startswith("Quantum-L9/.github ADR-046")` |
| 228 | `(decision,) = binding["admission"]["decisions"]` | `(decision,) = [d for d in binding["admission"]["decisions"] if d["candidate_ref"] == AUDITOR_REF]`. Once trigger (a) uncomments the `@2` record, the binding holds two records, the retained `@1` history and `@2`, so the unpack must select by ref. The assertions at `:229-233` are unchanged. |
| 365 | `.replace("sha256:67dc9b", "sha256:00009b")` | `.replace("sha256:aae9b0", "sha256:0000b0")` |
| 375-376 | comment: `… at acbd296:` / `auditor-execution@1 {…}` | `… at 88f6f96c (:3606-3608):` / `auditor-execution@2 {…}` |
| 450-451 | `"  profile_digest: sha256:67dc9b094ae69554c40349213122739777dc9b783"` `"91a2b4708d880e52b854937\n"` | `"  profile_digest: sha256:aae9b046fe7d9f7cb2338e8c4d20db72c9489542335"` `"ce8807e573c0886f70ded\n"` |

`tests/ops/autonomy/test_g28_contracts_conformance_v2_rebind.py`:
- `:233` `assert "l9.projection/auditor-execution@1" in produced` becomes
  `assert "l9.projection/auditor-execution@2" in produced` plus
  `assert "l9.projection/auditor-execution@1" not in produced`. The count of 15 is unchanged.
- `test_each_produced_lock_pins_the_admitted_head_and_compiler` (`:269-291`) pins one compiler,
  `COMPILER_REVISION = eeac5d28` / `0.10.0` (`:49-50`), and the admitted head of every bundle
  outside `REPINNED`. `@2` cannot be produced by `eeac5d28` (§3), and its admission revision is
  `88f6f96c`. Add a `SUCCESSORS` map beside `REPINNED`: `profile → (admitted revision, binding,
  compiler revision, compiler version)`. For a successor, the test asserts that its binding holds
  one `admit` record for the lock's exact digest at that revision. It then compares the lock's
  `authority.revision`, `producer.revision` and `producer.version` with the entry, in place of
  the global pins. For `auditor-execution@2`: `88f6f96c…`,
  `governance/authority-bindings/auditor-execution.yaml`, the B12 (or v0.21.0) commit, and the
  version that commit reports. Every other bundle keeps the global pins.

## 3. Producibility (exact commands and results)

Setup (scratch only, nothing committed):
- authority: a `git clone --no-hardlinks` of `$HOME/.l9/authority/.github` at `e2e0bab9`, so
  the producer's temporary worktree never touches the managed checkout;
- compiler `Quantum-L9/l9-semantic-compiler-engine`, read-only clone, one isolated venv per
  revision (`python3 -m venv venv-<n>`; `pip install "pyyaml>=6.0,<7" ./comp-<n>`);
- producer: this branch's `tools/authority/produce_projection_bundle.py` with the patch's
  registry entry (so `--profile` accepts `@2`).

Command, for each compiler `<n>` and each authority revision `<rev>`:

```bash
PATH=venv-<n>/bin:$PATH venv-<n>/bin/python tools/authority/produce_projection_bundle.py \
  --profile l9.projection/auditor-execution@2 --authority-root auth \
  --authority-revision <rev> --compiler-revision <compiler sha> \
  --compiler l9-semantic-compiler --output out-<n>-<rev8>
```

| Compiler | Commit | Version | `<rev>` `6c3b93ce` (#360) | `<rev>` `88f6f96c` (ADR-046) |
|---|---|---|---|---|
| pinned (every bundle lock today) | `eeac5d28f9f1a44e72287190b9087d06aeb4d574` | 0.10.0 | exit 3, `typed_failure: l9.semantic-compiler.error/INVALID_PROFILE` | exit 3, same |
| `c45df60` | `c45df60d65e647424a8e17a04a0c981df3264cdf` | 0.20.0 | exit 3, `typed_failure: l9.semantic-compiler.error/UNKNOWN_SEMANTIC_OPERATOR` | exit 3, same |
| main (v0.20.0 + #170) | `00310d56b1c53825fa1f7ecc06286d592c43d1aa` | 0.20.0 | exit 3, `UNKNOWN_SEMANTIC_OPERATOR` | exit 3, same |
| B12, **not merged**: branch `claude/sce-repin-v3-55-r2` | `78fb032987a19e3e4a42e79f10e7c00f5e5dad73` | 0.20.0 | exit 0, bundle written | exit 0, bundle written |

- **B12 has not merged.** Compiler main is `00310d56`. The newest tag is `v0.20.0`, and no
  `v0.21.0` exists. The B12 row is a rehearsal of the in-flight branch, not a pin: trusted
  replay accepts only a compiler pin that is an ancestor of compiler `origin/main`
  (`.github/workflows/l9-projection-bundle-trusted-replay.yml:207-211`).
- **No pending-admission flag.** Every run passed only the flags shown. The producer was not
  changed. The compiler's `--pending-admission-gate` option belongs to the implementation-IR
  `ib` subcommand, which the producer does not call.
- **B12 output.** The lock pins `projection_profile` `{ref: l9.projection/auditor-execution@2,
  digest: sha256:aae9b046…0ded}`, with components `invariants`, `contracts` and
  `authority_model` in the profile's order. The invariants projection carries 23 records,
  including `L9-AUDIT-001`; ADR-046:52 gives the same reference-closure count of 23. The
  contracts projection carries the 14 selected contracts, including
  `l9.contract/independent-audit@1`.
- **Revision sensitivity.** The bundles produced at `88f6f96c` and `6c3b93ce` differ only in
  `authority.revision`. At `e2e0bab9` (#358), the receipts' catalog digests also differ. No
  projection differs.

### Rehearsal of the qualified state

This branch plus the patch, the B12 bundle at `88f6f96c` and the decision template filled in
(scratch clone only): `auditor_mode.py on --authority-root $HOME/.l9/authority/.github` returns
`BLOCKED`, with
`l9.projection/auditor-execution@2 is not admitted: ADMISSION_AUTHORITY_NOT_ACCEPTED`. The
bundle itself verifies. The refusal comes from G29 rule R3 of the shared consumer verifier
(`skills/l9-coding-agent/scripts/verify_canonical_binding.py:1977`), which requires the cited
ADR's `**Status:**` line to start with `Accepted` and contain `admitted`. ADR-046's Status line
says "confirmed admission" and never "admitted" (ADR-043 and ADR-044 do say it). The
grandfather list (`:1855`) is shrink-only, so it is not a route. **Open CTO question:** a
Foundation-side Status record, or an R3 change in the shared verifier (another lane). Until it
is answered, trigger (a) cannot make `/auditor` ACTIVE. This is independent of B12.

Patch only (bundle not regenerated): `BLOCKED`, `PROFILE_REF_MISMATCH: the bundle lock pins
l9.projection/auditor-execution@1, not this binding's l9.projection/auditor-execution@2`. This
is fail-closed as intended. `pr-audit@1` stays ADMITTED_AND_CURRENT. `ROLE_UNKNOWN: auditor`
(org-policy role) also appears on unpatched main, where the mode is ACTIVE.

## 4. Steps per trigger

Run each step only after its trigger. Every regeneration goes through the producer.

**(a) Foundation relays PASS for the `.github#360` downstream reference_closure rung (`6c3b93ce`).**
1. On a branch off current `origin/main`:
   `git apply docs/campaigns/convergence-12-10/lanes/AUD-SUCC-BIND-PRESTAGE/rebind.patch`. If a
   target file moved since `ff91fa7d`, use `git apply -3` and keep each hunk's meaning.
2. In `governance/authority-bindings/auditor-execution.yaml`, uncomment the `@2` template under
   `admission.decisions`, set `decided_at` and the PASS date, and drop the `PRE-ADMISSION`
   comments and `-candidate`. Prerequisite: the R3 question in §3 is resolved. Otherwise the
   record is refused `ADMISSION_AUTHORITY_NOT_ACCEPTED`.
3. The binding is now admitted-in-record but still `PROFILE_REF_MISMATCH` until (b) or (c).
   Do not publish a half state: hold the branch until (b) or (c) is also met, then continue
   there.

**(b) B12 merges on `l9-semantic-compiler-engine` main as `<B12>`.**
1. Confirm `git merge-base --is-ancestor <B12> origin/main` in the compiler and the version it
   reports (`<VER>`).
2. Regenerate through the producer, with authority at the admitted revision:

   ```bash
   python tools/authority/produce_projection_bundle.py \
     --profile l9.projection/auditor-execution@2 \
     --authority-root "$HOME/.l9/authority/.github" \
     --authority-revision 88f6f96c2c1d7b61d7be3ede05df603f2174110b \
     --compiler-revision <B12> --compiler l9-semantic-compiler \
     --output generated/governance/auditor_execution
   ```

   Run with `l9-semantic-compiler` from an isolated venv installed at `<B12>`. Then re-run the
   same command with `--check` (exit 0, no drift).
3. The auditor or CTO applies the §2 test-pin moves, with `<B12>` / `<VER>` in `SUCCESSORS`.
4. Run the §5 targeted tests, then `l4_local.py authorize-release` and `PR_REMEDIATE=0 make pr`
   as two calls. CI's bundle verify and trusted replay run against `88f6f96c` and `<B12>`.

**(c) v0.21.0 is released (`<V21>` = the tag's commit).**
1. Re-pin: run the (b)-2 command with `--compiler-revision <V21>` from a venv installed at
   `<V21>`. Only `producer.revision` / `producer.version` change, plus any projection bytes the
   release changes. Check with `--check`.
2. Update `SUCCESSORS` to `<V21>` / `0.21.0`. If (b) was skipped, also do (b)-3.
3. Run the §5 targeted tests, then `make pr` as in (b)-4.

## 5. Targeted tests

Command: `.venv/bin/pytest -q -p no:cacheprovider tests/ops/autonomy/test_auditor_mode.py
tests/ops/autonomy/test_g28_contracts_conformance_v2_rebind.py
tests/ops/autonomy/test_architect_mode.py tests/ops/autonomy/test_planner_mode.py
tests/ops/autonomy/test_merge_authority_scoped.py tests/ops/scripts/test_projection_reuse_probe.py
tests/ops/test_authority_drift_detection.py
tests/skills/l9_global_architect/test_architecture_intelligence_binding.py
tests/skills/l9_pr_audit/test_canonical_authority_binding.py tests/test_coding_projection.py
tests/test_extract_bundle_data.py`. These are the suites that reference the auditor binding, the
auditor bundle, `BUNDLES` or the replay matrix. Full suite NOT RUN (gate; CI owns it).

- **This branch** (patch not applied): 329 passed, 0 failed.
- **Patch applied on `ff91fa7d`:** 319 passed, 10 failed. The same 10 fail with the B12 bundle
  and the filled decision record added. None of them is caused by the patch's own code. Each is
  a pin inside an auditor-authored test (§2) or the bundle regeneration:

| Test | Cause | Clears at |
|---|---|---|
| `test_auditor_mode.py::test_contract_is_opt_in_session_bound_and_skill_free` | pins `@1` in the selection (`:57`) | (b)-3 pin move |
| `test_auditor_mode.py::test_committed_contract_loads_with_its_auditor_binding` | `AUDITOR_REF` `@1` (`:198`) | (b)-3 |
| `test_auditor_mode.py::test_auditor_binding_has_the_sibling_shape_and_pins_the_committed_bundle` | `AUDITOR_REF`, `ADMITTED_AT`, ADR-043 prefix; lock still `@1` | (b)-2 and (b)-3 |
| `test_auditor_mode.py::test_removed_or_malformed_binding_is_rejected_with_a_named_reason[…BINDING_REF_MISMATCH…]` | its `.replace(f"profile_ref: {AUDITOR_REF}")` finds no `@1` | (b)-3 |
| `test_auditor_mode.py::test_verify_points_the_shared_classifier_at_the_auditor_binding` | stub classifier reports `@1`; G1 blocks it against `@2` (protection working) | (b)-3 |
| `test_auditor_mode.py::test_a_wrong_auditor_digest_is_never_admitted` | `.replace("sha256:67dc9b")` is a no-op on `@2`, so the verdict is the patch-only BLOCKED, not STALE | (b)-2 and (b)-3 |
| `test_auditor_mode.py::test_active_report_cites_each_bundle_digest` | `digests["…@1"]` KeyError | (b)-3 |
| `test_auditor_mode.py::test_audit_schema_invalid_binding_is_rejected_as_malformed[no-profile-digest]` | `@1` digest line it drops is absent | (b)-3 |
| `test_g28_…::test_all_fifteen_bundles_are_produced_none_excluded` | asserts `@1` in `BUNDLES` (`:233`) | (b)-3 |
| `test_g28_…::test_each_produced_lock_pins_the_admitted_head_and_compiler[l9.projection/auditor-execution@2]` | lock is `@1` at `acbd296b` / `eeac5d28`; one global compiler pin | (b)-2 and (b)-3 `SUCCESSORS` |

The G1 regression test `test_a_coding_verdict_is_never_lent_to_the_auditor_binding` passes with
the patch applied.

## 6. Decisions (lane-local)

- **D1 — no code change in `auditor_mode.py`.** The G1 protection reads the expected ref from
  the binding, so the rebind needs no code. Hard-coding `@2` would add a second pin that can
  drift.
- **D2 — no authored admission.** The `@2` record is a commented template that transcribes
  ADR-046. It is filled at trigger (a) only.
- **D3 — admitted revision `88f6f96c`.** It is the ADR-046 merge. The bundle produced there
  equals the `6c3b93ce` and `e2e0bab9` bundles in every projection (§3), and it is the
  revision the decision record names.
- **D4 — coordinates only.** Skill dependency and integration (MODE.yaml `depends_on_skill`,
  `/auditor` "invokes no skill") wait on F-AUD-DCB and lane AUD-SUCC-SKILL.
- **D5 — test pins as a spec, not a hunk.** The two affected tests are auditor-authored (§2).
- **D6 — B12 tried as an unmerged branch.** The brief asks for the B12 SHA "if merged". It has
  not merged, so the branch head was tried as a rehearsal only and is recorded as such. It pins
  nothing.
