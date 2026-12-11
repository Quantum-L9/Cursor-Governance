# Lane AUD-SUCC-BIND-PRESTAGE: Auditor Workstream A rebind to `auditor-execution@2`, pre-staged as a patch

**Status:** pre-staged, not applied. The committed tree still binds the admitted
`l9.projection/auditor-execution@1` (ADR-043, `acbd296b`). The whole F-AUD-EXEC rebind is
[`AUD-SUCC-BIND-PRESTAGE/rebind.patch`](AUD-SUCC-BIND-PRESTAGE/rebind.patch). Apply it only at
the triggers in §4. This lane authors no admission decision (L9-PROMOTION-001;
`authority_model.yaml` `admission_rules.self_admission_without_target_class_authority_forbidden`).
The patch carries the successor's decision record as a commented template, the pattern lane
AUTO-REBIND-PRESTAGE set ([`AUTO-REBIND-PRESTAGE.md`](AUTO-REBIND-PRESTAGE.md) D2, #1913).

**REBIND (CTO, 2026-12-11 02:33Z):** B12 r2 merged as
`Quantum-L9/l9-semantic-compiler-engine#176`, merge commit
`5226b027546ae3b4693d594421e7fb53ed506583` on compiler main. The patch now also carries the
`generated/governance/auditor_execution/` bundle, regenerated through the producer with that
compiler at `.github` `88f6f96c` and verified (§3). The binding stays on HOLD: qualification
waits on Foundation's PASS for the `.github#360` downstream rung (trigger (a)), and on the R3
question in §3.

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

`rebind.patch`: base Cursor-Governance `ff91fa7d18ac`, 13 files, +354/−149, sha256
`b8bac1f6f955f0d3d4fe7c484c848cda20e7263d503e5cc5966d2f1bf460ac42`. `git apply --check`
passes on this branch. The seven bundle files are the regeneration of §3. The six code and config
hunks are those of the first version (`3d6d1740…`, before REBIND), with one change: the commented
`@2` decision template carries the admitting record Foundation confirmed (CTO ANSWER,
02:50Z). That record is `authority_ref = Quantum-L9/.github ADR-046 @88f6f96c, admitting session
session_0144YsS2u9QRagLBMTLstqma`, with `admitted_revision` `88f6f96c`. Only `decided_at` remains to
fill, at trigger (a).

**Dependency:** the binding is refused `ADMISSION_AUTHORITY_NOT_ACCEPTED` until the CG verifier
accepts the canonical ADR form (lane pending). ADR-046's Status line uses the canonical
"Accepted for semantic-foundation v3.55.0 … confirmed admission … ADMIT-SUBJECT …" form, which
never contains "admitted". G29 rule R3 (`skills/l9-coding-agent/scripts/verify_canonical_binding.py:1977`)
requires "admitted". The CTO has raised the fix with the master as a separate lane. This lane does
not change the verifier.

**Status (CTO ANSWER, 03:20Z):**
- ADM-CANONICAL-FORM (#1959), the CG verifier fix for the canonical form, is ready and in the
  master's merge path.
- Foundation's `.github#360` rung is PASS for `auditor-execution@2`.
- The final DOWNSTREAM_USABLE verdict at `.github` `8dfbd788` is pending. The binding stays on
  HOLD until that verdict.
- Currency at `8dfbd788` (checked 03:25Z, throwaway clone with all three patches and the record
  uncommented): `.github` gained 1007 `semantics/` lines since `88f6f96c`, which add the
  technical-coordination@2 / operating-plane@3 successors. The classifier still passes
  `verify_bundle` and `material_change` for `auditor-execution@2`, and stops only at
  `ADMISSION_AUTHORITY_NOT_ACCEPTED`. The staged bundle needs no regeneration.

**Publication:** PR #1945 (head `e20b282d`) carries the spec, `rebind.patch` and the bundle. The
two pin patches and Foundation's re-pin values are published as its stacked child PR (CTO ANSWER
03:20Z, option b), because ADR-0052's footprint check admits no new file on an open PR without a
grant. The child carries the patches whose sha256s are listed in §2.

| F-AUD-EXEC row | File | Change |
|---|---|---|
| `auditor_mode.py` | `ops/autonomy/auditor_mode.py` | Docstrings name `@2` and ADR-046. **No code change.** `held_to_its_profile` (the G1 `VERIFIER_JUDGED_ANOTHER_BINDING` protection, AUD:97, AUD:104) compares against the binding's own `upstream.profile_ref`, so it follows the rebind unchanged. A verdict for `@1`, the coding agent's profile or any other ref stays BLOCKED (§3, "patch only"). |
| MODE.yaml | `governance/auditor-mode/MODE.yaml` | `selection.projections[0].ref` and `basis` move to `@2` / ADR-046; governing-law comment; version 1.1.0. `pr-audit@1` unchanged. |
| `/auditor` | `commands/auditor.md` | Table ref and prose move to `@2`; version 1.1.0. |
| authority binding | `governance/authority-bindings/auditor-execution.yaml` | `profile_ref` `@2`, `profile_digest` `aae9b046…`, `admitted_revision` `88f6f96c`, `PRE-ADMISSION PIN` comment, version `2.0.0-candidate`. The `@1` decision record stays as history. The `@2` decision record is a commented template (D2). `profile_class`, `profile_consumer` and `source_classes` are unchanged: `@2` declares the same three classes in the same order. |
| producer registry | `tools/authority/produce_projection_bundle.py:71` | `BUNDLES` key `auditor-execution@1` → `@2`, same output directory. |
| trusted replay | `.github/workflows/l9-projection-bundle-trusted-replay.yml:84-85` | Matrix profile `@2` for bundle `auditor_execution`. |
| bundle | `generated/governance/auditor_execution/` (lock, 3 projections, 3 receipts) | Regenerated through the existing producer, not by hand (AUD:95, AUD:488, AUD:500): `auditor-execution@2`, authority `88f6f96c`, compiler `5226b027` (0.20.0). §3 gives the command, the `--check` result and the verifier result. |

Unchanged on purpose:
- **F-AUD-DCB rows.** `skills/l9-pr-audit/integrations/CANONICAL_AUTHORITY_BINDING.yaml`,
  `generated/governance/pr_audit/` and `verify_canonical_authority.py` keep `pr-audit@1`. That
  binding is an FND-L4 candidate.
- **Skill dependency and skill integration.** `depends_on_skill: false` and "invokes no skill"
  stay as they are (AUD:47-48, AUD:96, AUD:489-490). The file map gates MODE.yaml's skill
  dependency on F-AUD-DCB as well. The skill's Bind step is pending F-AUD-DCB in lane
  AUD-SUCC-SKILL. This lane changes coordinates only.

### Test pins: one staged patch per auditor-authored file (CTO ANSWER (1), CNV-25 precedent)

The binding gate classifies `tests/ops/autonomy/test_auditor_mode.py` and
`tests/ops/autonomy/test_g28_contracts_conformance_v2_rebind.py` as auditor-authored. A builder
never edits them (G13 role gates; `governance/cto-mode/MODE.yaml` `invariants.one_pr_per_lane`),
and nobody routes around the byte-identity gate. `rebind.patch` therefore carries no test hunk.
The pin moves are staged as one patch per file, which the CTO escalates to the master for the
founder to apply at the `#360` PASS re-pin. Each move keeps its assertion's strength, and none is
removed.

| Patch | Target | sha256 | Turns green (exact test ids) |
|---|---|---|---|
| [`test_auditor_mode.pins.patch`](AUD-SUCC-BIND-PRESTAGE/test_auditor_mode.pins.patch) | `tests/ops/autonomy/test_auditor_mode.py` | `e4eab6483cdeab6c424f88f48c968771833196a97812e30e85ce0a2b13ec6301` | `test_contract_is_opt_in_session_bound_and_skill_free`; `test_committed_contract_loads_with_its_auditor_binding`; `test_auditor_binding_has_the_sibling_shape_and_pins_the_committed_bundle`; `test_removed_or_malformed_binding_is_rejected_with_a_named_reason[<committed binding re-pointed at another profile>-BINDING_REF_MISMATCH: governance/authority-bindings/auditor-execution.yaml]`; `test_verify_points_the_shared_classifier_at_the_auditor_binding`; `test_a_wrong_auditor_digest_is_never_admitted`; `test_active_report_cites_each_bundle_digest`; `test_audit_schema_invalid_binding_is_rejected_as_malformed[no-profile-digest]` |
| [`test_g28_contracts_conformance_v2_rebind.pins.patch`](AUD-SUCC-BIND-PRESTAGE/test_g28_contracts_conformance_v2_rebind.pins.patch) | `tests/ops/autonomy/test_g28_contracts_conformance_v2_rebind.py` | `dfae8be2a621f394d100757adbd08135b4e13480b73e67ee528d30e24789ba86` | `test_all_fifteen_bundles_are_produced_none_excluded`; `test_each_produced_lock_pins_the_admitted_head_and_compiler[l9.projection/auditor-execution@2]` |

Both apply cleanly with `git apply --check` on this branch (base `ff91fa7d`). The attribution was
proven in a throwaway clone (§5): with `rebind.patch` and the filled binding record, the 10 ids
fail; `test_auditor_mode.pins.patch` alone turns exactly its 8 green; the G28 patch alone turns
exactly its 2 green; together, the §5 targeted suites give 329 passed, 0 failed.

With Foundation's confirmation, `test_auditor_mode.pins.patch` carries the final values: the
`:233` prefix `Quantum-L9/.github ADR-046` and `ADMITTED_AT` `88f6f96c…` (`:201`). Neither patch
holds a placeholder. The G28 patch's `SUCCESSORS` carries `88f6f96c…` / `5226b027…` / `0.20.0`,
and moves to the v0.21.0 commit / `0.21.0` at trigger (c).

What each patch changes, line by line. `test_auditor_mode.py`:

| Line | From | To |
|---|---|---|
| 57 | `"l9.projection/auditor-execution@1",` | `"l9.projection/auditor-execution@2",` |
| 198 | `AUDITOR_REF = "l9.projection/auditor-execution@1"` | `AUDITOR_REF = "l9.projection/auditor-execution@2"` |
| 201 | `ADMITTED_AT = "acbd296b0714d83000e4262c737e4aa34ace32d3"` | `ADMITTED_AT = "88f6f96c2c1d7b61d7be3ede05df603f2174110b"` |
| 233 | `.startswith("Quantum-L9/.github ADR-043")` | `.startswith("Quantum-L9/.github ADR-046")` (Foundation-confirmed admitting record) |
| 228 | `(decision,) = binding["admission"]["decisions"]` | `(decision,) = [d for d in binding["admission"]["decisions"] if d["candidate_ref"] == AUDITOR_REF]`. Once trigger (a) uncomments the `@2` record, the binding holds two records, the retained `@1` history and `@2`, so the unpack must select by ref. The assertions at `:229-233` are unchanged. |
| 365 | `.replace("sha256:67dc9b", "sha256:00009b")` | `.replace("sha256:aae9b0", "sha256:0000b0")` |
| 375-376 | comment: `… at acbd296:` / `auditor-execution@1 {…}` | `… at 88f6f96c (:3606-3608):` / `auditor-execution@2 {…}` |
| 450-451 | `"  profile_digest: sha256:67dc9b094ae69554c40349213122739777dc9b783"` `"91a2b4708d880e52b854937\n"` | `"  profile_digest: sha256:aae9b046fe7d9f7cb2338e8c4d20db72c94895423"` `"35ce8807e573c0886f70ded\n"` |

`tests/ops/autonomy/test_g28_contracts_conformance_v2_rebind.py` (the patch's content):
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
  the global pins. For `auditor-execution@2`: `88f6f96c2c1d7b61d7be3ede05df603f2174110b`,
  `governance/authority-bindings/auditor-execution.yaml`,
  `5226b027546ae3b4693d594421e7fb53ed506583`, `0.20.0` (the patch's bundle). At v0.21.0 these
  become the tag's commit and `0.21.0`. Every other bundle keeps the global pins.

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
| B12 branch head (before merge): `claude/sce-repin-v3-55-r2` | `78fb032987a19e3e4a42e79f10e7c00f5e5dad73` | 0.20.0 | exit 0, bundle written | exit 0, bundle written |
| **B12 merged**: #176 merge on compiler main | `5226b027546ae3b4693d594421e7fb53ed506583` | 0.20.0 | not run (see D7) | exit 0, bundle written; `--check` exit 0 |

- **First pass (02:10Z): B12 had not merged.** Compiler main was `00310d56`. The branch-head
  row was a rehearsal, never a pin. Trusted replay accepts only a compiler pin that is an
  ancestor of compiler `origin/main`
  (`.github/workflows/l9-projection-bundle-trusted-replay.yml:207-211`).
- **After REBIND (02:35Z): B12 merged.** Compiler `origin/main` is `5226b027`, and
  `git merge-base --is-ancestor 5226b027… origin/main` holds. The newest tag is still `v0.20.0`,
  and the compiler reports version `0.20.0`. The bundle it produced is byte-identical to the
  branch-head rehearsal except `producer.revision`.

Command that produced the patch's bundle (from a clone of this branch with the patch's code
hunks applied, so `--profile` accepts `@2`; `venv-b12merge` is an isolated venv with
`pip install "pyyaml>=6.0,<7" ./comp-b12merge` at `5226b027`):

```bash
PATH=venv-b12merge/bin:$PATH venv-b12merge/bin/python tools/authority/produce_projection_bundle.py \
  --profile l9.projection/auditor-execution@2 --authority-root auth \
  --authority-revision 88f6f96c2c1d7b61d7be3ede05df603f2174110b \
  --compiler-revision 5226b027546ae3b4693d594421e7fb53ed506583 \
  --compiler l9-semantic-compiler --output generated/governance/auditor_execution
# wrote generated/governance/auditor_execution            (exit 0)
# same command + --check:
# projection bundle l9.projection/auditor-execution@2 is current at 88f6f96c2c1d7b61d7be3ede05df603f2174110b   (exit 0)
```

Verification with the existing verifier: the binding's declared verifier is the shared
`verify_profile_bundle`, run by auditor mode under the auditor's own profile spec
(`auditor_mode.verify`, the G1 path). `auditor_execution` has no row in the
`l9-projection-bundle-verify.yml` matrix (`:94-97`) today, so auditor mode is where it runs:

```bash
.venv/bin/python ops/autonomy/auditor_mode.py on --workspace <ws> \
  --authority-root "$HOME/.l9/authority/.github" --session-id <s>
# l9.projection/auditor-execution@2: UNVERIFIED
#   "no admission decision for ['l9.projection/auditor-execution@2'] in the binding"
# l9.projection/pr-audit@1: ADMITTED_AND_CURRENT
```

`UNVERIFIED` with that reason is reached only after the bundle passes. The classifier
(`ops/scripts/coding_projection_status.py:213-247`) first runs `verify_bundle`, which checks the
lock, pin, profile class and digest, declared sources in order, producer role, component bytes,
envelope, provenance and receipts. It then runs `material_change`, which shows the bundle is
current at authority main `e2e0bab9`. Only then does it resolve admission, which is the held
decision record. That is the expected HOLD state.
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

This branch plus the patch, the B12 branch-head bundle at `88f6f96c` (whose projections and
receipts are byte-identical to the merged-compiler bundle) and the decision template filled in
(scratch clone only): `auditor_mode.py on --authority-root $HOME/.l9/authority/.github` returns
`BLOCKED`, with
`l9.projection/auditor-execution@2 is not admitted: ADMISSION_AUTHORITY_NOT_ACCEPTED`. The
bundle itself verifies. The refusal comes from G29 rule R3 of the shared consumer verifier
(`skills/l9-coding-agent/scripts/verify_canonical_binding.py:1977`), which requires the cited
ADR's `**Status:**` line to start with `Accepted` and contain `admitted`. ADR-046's Status line
says "confirmed admission" and never "admitted" (ADR-043 and ADR-044 do say it). The
grandfather list (`:1855`) is shrink-only, so it is not a route.

**Resolved by CTO ANSWER (2), 02:47Z, and its follow-up at 02:50Z.** `_admission_authority`
reads the ADR from the `Quantum-L9/.github` authority tree (`PinnedTree(root, at)` with
`at = record["admitted_revision"]`), not from Cursor-Governance. The Status line is Foundation's
record, so Cursor-Governance cannot fix it and must not. Foundation confirmed the admitting record
is ADR-046 at `88f6f96c`, admitting session `session_0144YsS2u9QRagLBMTLstqma`, and that its
canonical Status form cannot change. The refusal is therefore a CG verifier defect at `:1977`. A
separate lane, pending with the master, owns the fix. `admitted_revision` stays `88f6f96c`, so no
other coordinate moves.

Rehearsal with these values (throwaway clone: all three patches, the `@2` record uncommented,
`decided_at` set): 329 targeted tests passed. `auditor_mode.py on` returns `BLOCKED` with
`l9.projection/auditor-execution@2 is not admitted: ADMISSION_AUTHORITY_NOT_ACCEPTED` and no
`ADMISSION_AUTHORITY_MISMATCH`: the cited session is on ADR-046's Status line (`:3`). That is
exactly the pending dependency.

First version of the patch (code only, before REBIND, bundle not regenerated): `BLOCKED`,
`PROFILE_REF_MISMATCH: the bundle lock pins l9.projection/auditor-execution@1, not this binding's
l9.projection/auditor-execution@2`. This is fail-closed as intended; the current patch carries
the bundle. `pr-audit@1` stays ADMITTED_AND_CURRENT. `ROLE_UNKNOWN: auditor`
(org-policy role) also appears on unpatched main, where the mode is ACTIVE.

## 4. Steps per trigger

Run each step only after its trigger. Every regeneration goes through the producer.

**(a) Foundation relays PASS for the `.github#360` downstream reference_closure rung (`6c3b93ce`).**
1. On a branch off current `origin/main`:
   `git apply docs/campaigns/convergence-12-10/lanes/AUD-SUCC-BIND-PRESTAGE/rebind.patch`. If a
   target file moved since `ff91fa7d`, use `git apply -3` and keep each hunk's meaning.
2. Re-pin: **`authority_ref = Quantum-L9/.github ADR-046 @88f6f96c, admitting session
   session_0144YsS2u9QRagLBMTLstqma`**. The staged template already carries it. In
   `governance/authority-bindings/auditor-execution.yaml`, uncomment the `@2` record under
   `admission.decisions`. Set `decided_at` (the PASS relay date). Drop the `PRE-ADMISSION`
   comments and `-candidate`. `admitted_revision` stays `88f6f96c2c1d7b61d7be3ede05df603f2174110b`,
   so the bundle and both pin patches stay as staged.
3. **Dependency:** the binding stays refused `ADMISSION_AUTHORITY_NOT_ACCEPTED` until the CG
   verifier accepts the canonical ADR form (lane pending). Do not switch `/auditor` on before
   that lane merges; then re-run `auditor_mode.py on` and expect `ADMITTED_AND_CURRENT`.
4. The founder applies the two pin patches (CTO ANSWER (1)): `git apply` each one, then continue
   with (b)-4.

**(b) B12 merges on `l9-semantic-compiler-engine` main as `<B12>`. DONE:
`<B12>` = `5226b027546ae3b4693d594421e7fb53ed506583`, `<VER>` = `0.20.0`.** Steps 1 and 2 are
done and their result is in the patch. Steps 3 and 4 run at trigger (a).
1. Confirm `git merge-base --is-ancestor <B12> origin/main` in the compiler and the version it
   reports (`<VER>`).
2. Regenerate through the producer, with authority at the admitted revision. Before applying
   the patch, re-run this with `--check` against the current authority main; exit 0 means the
   patch's bundle is still current:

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
3. The founder applies the two staged pin patches (§2; escalated by the CTO to the master). The
   G28 patch already carries `<B12>` / `<VER>` in `SUCCESSORS`.
4. Run the §5 targeted tests, then `l4_local.py authorize-release` and `PR_REMEDIATE=0 make pr`
   as two calls. CI's bundle verify and trusted replay run against `88f6f96c` and `<B12>`.

**(c) v0.21.0 is released (`<V21>` = the tag's commit).**
1. Re-pin to compiler v0.21.0 at release (CTO REBIND): run the (b)-2 command with
   `--compiler-revision <V21>` from a venv installed at `<V21>`. Projection and receipt bytes are
   expected to be identical. Only `producer.revision` and `producer.version` in
   `bundle.lock.json` should change, as they did between `78fb0329` and `5226b027`. Any other
   byte that changes is a finding to record, not to accept silently. Check with `--check`.
2. Update `SUCCESSORS` to `<V21>` / `0.21.0`. If the G28 pin patch has not been applied yet,
   change it in the staged patch and record its new sha256; otherwise stage a one-line follow-up
   patch the same way. The founder applies it; a builder does not edit the auditor-authored file.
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
- **Current patch (code and the `5226b027` bundle) applied on `ff91fa7d`:** 319 passed,
  10 failed. The first, code-only patch gave the same 10, as did that patch with the branch-head
  bundle and the filled decision record. None of them is caused by the patch's own code. Each is
  a pin inside an auditor-authored test (§2). Where the table below says "(b)-2", the bundle
  half is now in the patch, and only the pin move remains.
- **`rebind.patch` with the `@2` record uncommented (Foundation-confirmed values, `decided_at`
  set) and both pin patches applied, in a throwaway clone:** 329 passed, 0 failed. Applying each
  pin patch alone turns exactly its own ids green (§2). The real verifier still refuses with
  `ADMISSION_AUTHORITY_NOT_ACCEPTED` until the CG verifier lane lands (§2 dependency, §3).

Failures with `rebind.patch` alone:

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
- **D2 — no authored admission.** The `@2` record is a commented template. It transcribes the
  admitting record Foundation confirmed (ADR-046 @`88f6f96c`, session
  `session_0144YsS2u9QRagLBMTLstqma`). It is uncommented only at trigger (a) (CTO ANSWER (2) and its
  follow-up).
- **D3 — admitted revision `88f6f96c`.** It is the ADR-046 merge. The bundle produced there
  equals the `6c3b93ce` and `e2e0bab9` bundles in every projection (§3), and it is the
  revision the decision record names.
- **D4 — coordinates only.** Skill dependency and integration (MODE.yaml `depends_on_skill`,
  `/auditor` "invokes no skill") wait on F-AUD-DCB and lane AUD-SUCC-SKILL.
- **D5 — test pins as staged per-file patches, not a hunk in `rebind.patch`.** The two affected
  tests are auditor-authored (§2). The founder applies them (CTO ANSWER (1), CNV-25 precedent).
  The patches were written as patch text under the lane directory, never by editing the files;
  only a throwaway clone applied them, to prove which ids each turns green.
- **D6 — B12 tried as an unmerged branch first.** The brief asks for the B12 SHA "if merged".
  At the first pass it had not merged, so the branch head was tried as a rehearsal only. After
  REBIND, the merged `5226b027` is the patch's pin.
- **D7 — regenerated at `88f6f96c`, not `6c3b93ce`.** The CTO's REBIND allows either. The
  binding's `admitted_revision` and the decision record name the ADR-046 merge `88f6f96c`. The
  G28 successor check and the sibling-shape test require the lock's `authority.revision` to
  equal it. `git diff 88f6f96c 6c3b93ce -- semantics/` is empty: #360 changed the `.github`
  admission verifier, its tests and the FND-L4 lane record, so no selected source, profile or
  schema differs. The first pass's bundles at the two revisions differed only in
  `authority.revision` (§3). `6c3b93ce` is therefore not
  required, and pinning it would split the lock from the admission record. `--check` at
  `88f6f96c` passes, and the verifier finds the bundle current at main `e2e0bab9`.
- **D8 — the bundle in the patch, the binding on HOLD.** Per the REBIND, the patch carries
  the regenerated bundle. Nothing is applied to the committed tree until trigger (a).
