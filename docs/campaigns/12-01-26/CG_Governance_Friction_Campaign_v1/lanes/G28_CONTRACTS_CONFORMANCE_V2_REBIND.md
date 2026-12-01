# Lane G28: Re-bind `l9.projection/contracts-conformance@1` → `@2` at admission

## MANIFEST

- Campaign `CG-GOV-FRICTION-2026-12-01-v1`, lane `G28` (CONTRACTS_CONFORMANCE_V2_REBIND), priority P1-HIGH,
  design only. Dispatched only when the master relays the admitted v3.46.0 coordinates (profile digest and
  bundle commit of `l9.projection/contracts-conformance@2` and `l9.compose/contracts-conformance@2`).
- Write: `Quantum-L9/Cursor-Governance` only, the paths under WRITE PATHS, in ONE PR. Base: fetched `origin/main`.
- Read-only: everything else, including `Quantum-L9/.github`.
- Dependencies: the `.github` v3.46.0 release (XG1 lane); lands before G26 (see ORDER).

## OBJECTIVE

The `.github` v3.46.0 candidate registers successor `l9.projection/contracts-conformance@2`: the new
`l9.contract/independent-audit@1` cites L9-AUDIT-001, which breaks `@1`'s enumerated closure; `@1` stays
immutable. Every Cursor-Governance consumer of `@1` must move to `@2` in one step without leaving any mode STALE
mid-campaign.

## EVIDENCE (`git grep -n "contracts-conformance@1"` on `main` @ `a9931703`, excluding this pack: 27 files)

Hand-edited sources (edit in this lane):

| File:line | What it is | Change at admission |
|---|---|---|
| `governance/projection-bindings/contracts-conformance.yaml:27,31,33-34,59,66` | the binding (profile ref, compose ref, payload schemas, candidate refs, digests) | `@1` → `@2`, new digests; producer block `:40-50` unchanged |
| `governance/cto-mode/MODE.yaml:68-71` | CTO mode required projection | ref `@2` |
| `governance/architect-mode/MODE.yaml:70-72` | architect mode required projection | ref `@2` |
| `governance/host-bindings/cursor.yaml:63-66` | Cursor host binding (`activation: always`) | ref `@2` |
| `governance/authority-bindings/coding-agent-domain-binding.yaml:43` | digest pin for `@1` | `@2` ref and digest |
| `tools/authority/produce_projection_bundle.py:81-83` | driver table: profile → composition profile → output dir | key `@2`, `l9.compose/contracts-conformance@2`; same output dir |
| `.github/workflows/l9-projection-bundle-trusted-replay.yml:89` | trusted replay profile list | `@2` |
| `commands/lcto.md:46`, `commands/architect.md:21` | human-facing projection tables | `@2` |
| `skills/l9-strategic-plan/references/l9-consumer-binding.md:21` | migration note naming the conditional `contracts-conformance@1` of `strategic-planner@1` | leave as history (it names the `@1` predecessor binding); add one line that the current profile is `@2` |
| `governance/planner-mode/MODE.yaml:49` | comment: `contracts-conformance@1` is NOT selected by planner mode | update the id in the comment only |
| `ops/autonomy/architect_mode.py:7` | docstring names the domain without a version | no change |

GENERATED (never hand-edit; regenerate with `tools/authority/produce_projection_bundle.py` for the `@2` profile at
the admitted bundle commit, verified by `.github/workflows/l9-projection-bundle-verify.yml`):
`generated/governance/domain_contracts_conformance/{bundle.lock.json, composed.json, projections/*.projection.json,
receipts/*.receipt.json}` (19 files carry `@1` today, e.g. `bundle.lock.json:61,73`, `composed.json:5-42`).

Tests that pin the `@1` ref (update in the same PR): `tests/ops/autonomy/test_cto_mode.py:75`,
`tests/ops/autonomy/test_host_binding.py:27`, `tests/ops/autonomy/test_planner_mode.py:51` (asserts `@1` is not
selected; keep the assertion for `@2`), `tests/ops/autonomy/test_architect_mode.py:30` (domain name, unchanged).

Loaders: `ops/autonomy/projection_mode.py:649-707` reads each mode's `projections:` list and fails closed on a
missing binding or a ref mismatch (`BINDING_ABSENT`, `BINDING_REF_MISMATCH`); `:748-750` reports a session STALE
(`MODE_CONTRACT_CHANGED_SINCE_REQUEST`) when its `MODE.yaml` digest changed. `cto_mode.py` and
`coding_agent_mode.py` are thin wrappers (`coding_agent_mode.py:24-41`).

## PROPOSED FIX (one PR, atomic)

1. Regenerate `generated/governance/domain_contracts_conformance/` for `@2` with the driver at the admitted
   commit; update the binding and every hand-edited ref above; update the pinning tests.
2. All of it lands in one PR so `main` never has a mode whose `MODE.yaml` names `@2` while the binding or bundle
   still says `@1` (that state fails closed with `BINDING_REF_MISMATCH` for every CTO and architect session).
3. **Keeping /lcto ACTIVE during the switch.** A running CTO session becomes STALE only when it re-evaluates
   after `MODE.yaml` changes on its clone, and its clone changes only through `/ff` (rule 55). So: (a) the master
   merges G28 between dispatch rounds, or while the campaign is HELD (G04a/G13 once live; by protocol until then);
   (b) each CTO then runs `/ff` and `cto_mode.py refresh` (G03a; until G03a lands, `/ff` then `cto_mode.py on`),
   which re-requests against the new contract and returns ACTIVE in one step; (c) no CTO re-runs `on` against a
   half-updated clone, because the change is atomic. Coding agents are unaffected: coding-agent mode binds
   `coding-agent-execution@1`, not this profile (only `coding-agent-domain-binding.yaml:43` pins a digest, updated
   in the same PR).

## ORDER

- After the `.github` v3.46.0 release is admitted (same release as XG1).
- BEFORE G26 (auditor-mode binding): `l9.projection/auditor-execution@1` and `l9.contract/independent-audit@1`
  presuppose the `@2` closure; binding the auditor while CTO/architect modes still bind `@1` would mix
  incompatible closures in one session.
- Independent of G20/G23 (they do not load this projection).
- Wave 3, immediately after the admission relay; G26 follows it.

## WRITE PATHS

- the hand-edited files in the EVIDENCE table
- `generated/governance/domain_contracts_conformance/**` (driver output only)
- `tests/ops/autonomy/test_cto_mode.py`, `tests/ops/autonomy/test_host_binding.py`, `tests/ops/autonomy/test_planner_mode.py`

Path overlap: `governance/cto-mode/MODE.yaml` and `commands/lcto.md` are also G03a/G03b files and
`tests/ops/autonomy/test_cto_mode.py` is G03a's; G28 touches only the `projections:` entry and the `lcto.md` table
row, and is sequenced (never parallel) with G03a/G03b: whichever lands second merges `origin/main` first.

## TESTS

- `cto_mode.py on`, `architect_mode.py on`, and the Cursor host binding report ACTIVE against the `@2` bundle
- a fixture with MODE.yaml `@2` and binding `@1` fails closed (`BINDING_REF_MISMATCH`)
- `l9-projection-bundle-verify` and trusted replay green for `@2`
- `git grep "contracts-conformance@1"` afterwards finds only history (the strategic-plan migration note) and this pack

## DECISION

none (an admitted successor binding; nothing loosens).

## NON-GOALS

- No hand edit of any generated file. No change to `@1` (immutable). No semantics authored here.

## Amendment 2026-12-01 (master directive, .github D12 = A)

Recorded from the master CTO's directive and the governance CTO's verification on `main` @ `00f2d3f`. Earlier
sections stand; where this amendment adds a step or test, it applies in addition to them.

### Decision recorded

- `.github` decision D12 = A: after v3.46.0, `l9.projection/contracts-conformance@1` can no longer be produced. It
  stays admitted at the catalog revision where it was admitted. Every consumer re-binds to `@2` at admission.
- Risk: a bad cutover puts /lcto mode into BLOCKED or STALE for every CTO session.
- Verified on `00f2d3f`: `governance/cto-mode/MODE.yaml:68-71` binds `@1` as a required projection.
  `git grep -l "contracts-conformance@1"` finds 27 files outside this pack, all listed in the EVIDENCE table
  above: 14 hand-edited or test files and 13 generated files under
  `generated/governance/domain_contracts_conformance/`. The EVIDENCE table's count of 19 generated files
  differs from this count of 13.

### New step: pre-admission proof against the `.github` CANDIDATE

Runs before any admission request:

1. Use the candidate coordinates the master relays: repository, candidate commit and release candidate id.
2. In a disposable wired worktree, regenerate `generated/governance/domain_contracts_conformance/` with
   `tools/authority/produce_projection_bundle.py` against the candidate, then apply the hand-edited changes from
   the EVIDENCE table.
3. Run the pinning tests, `l9-projection-bundle-verify` and trusted replay. Confirm that `cto_mode.py on`,
   `architect_mode.py on` and the Cursor host binding each return ACTIVE.
4. Record a proof receipt in this pack's LANE_STATUS: candidate commit, tree digest and test results. Nothing
   from the disposable worktree is merged.

The master takes v3.46.0 to the operator only after this proof.

### Sessions whose clone still pins the `@1` bundle

Expected behaviour, to be confirmed by the test below:

- A session that does not run `/ff` keeps loading the `@1` bundle in its own clone.
- `MODE_CONTRACT_CHANGED_SINCE_REQUEST` (`ops/autonomy/projection_mode.py:748-750`) fires only when that clone's
  `MODE.yaml` changes, so the session stays ACTIVE on `@1`. That is drift, not a block.
- Artifacts that exist only under `@2`, such as the auditor contract, do not resolve in that session.

Requirement: before G26 is dispatched, every CTO runs `/ff` and then `cto_mode.py on`.

The test pins one deterministic state: a clone pinned to `@1`, evaluated against a `main` that binds `@2`, reports
ACTIVE on `@1` with no `MODE_CONTRACT_CHANGED_SINCE_REQUEST`. If the test shows any other state, record that state
here as a dated amendment before G26 is dispatched. Do not change the test to match the expectation.

### TESTS (added)

- `cto_mode.py on` returns ACTIVE on the re-bound tree (already listed above; kept).
- An `@1`-pinned clone evaluated against an `@2` `main` reports the deterministic state stated above.

## Amendment 2026-12-01 (master directive: released TO BUILD, scope widened)

The master has released this lane to build. It is **not** released to merge. The scope below replaces the narrower
re-bind scope of the sections above. Section paths and line numbers were checked on `main` @ `00f2d3f`.

### A. New fact: a `.github` semantics merge stales every consumer bundle

From the `.github` lane, verified read-only against this repository's verifier. As soon as Quantum-L9/.github #286
merges (it changes `semantics/invariants.yaml` and `contracts.yaml` on `.github` main), every admitted-mode gate
here goes STALE (`NOT_CURRENT_AT_AUTHORITY_MAIN` / `SOURCE_DIGEST_NOT_CURRENT`), whether or not we move our pin.
That covers CTO, architect, Cursor host and coding-agent modes and all 14 committed bundles, because every bundle
projects the invariants. Coding-agent mode goes BLOCKED. #286 is held until this lane is a ready PR; then both merge
back to back.

### B. Scope (replaces the narrower re-bind scope)

1. Re-produce all 14 committed bundles under `generated/governance/` at the `.github` merge revision. Driver output
   only, never hand-edited. Driver: `tools/authority/produce_projection_bundle.py` (profile table `:51-113`).

   | Profile | Bundle directory |
   |---|---|
   | `l9.projection/architecture-intelligence@1` | `generated/governance/architecture_intelligence/` |
   | `l9.projection/coding-agent-execution@1` | `generated/governance/coding_agent_execution/` |
   | `l9.projection/cursor-governance-operating-plane@2` | `generated/governance/operating_plane_v2/` |
   | `l9.projection/pr-audit@1` | `generated/governance/pr_audit/` |
   | `l9.projection/architecture@1` | `generated/governance/domain_architecture/` |
   | `l9.projection/governance@1` | `generated/governance/domain_governance/` |
   | `l9.projection/evidence-provenance@1` | `generated/governance/domain_evidence_provenance/` |
   | `l9.projection/contracts-conformance@1` → `@2` | `generated/governance/domain_contracts_conformance/` |
   | `l9.projection/capabilities-dependencies@1` | `generated/governance/domain_capabilities_dependencies/` |
   | `l9.projection/strategic-value@1` | `generated/governance/domain_strategic_value/` |
   | `l9.projection/technical-coordination@1` | `generated/governance/technical_coordination/` |
   | `l9.projection/identity-attribution@1` | `generated/governance/domain_identity_attribution/` |
   | `l9.projection/signals@1` | `generated/governance/domain_signals/` |
   | `l9.projection/strategic-planning-context@2` | `generated/governance/strategic_planning_context/` |

   `generated/governance/org_pr_template/` has no `bundle.lock.json` and is not one of the 14.
2. Re-bind every `contracts-conformance@1` consumer to `@2`: the 27-file inventory in the EVIDENCE table and the
   first amendment above. The driver table entry `:81-83` becomes `@2` with `l9.compose/contracts-conformance@2`.

### C. Candidate coordinates (prove against these first)

- `.github` candidate commit `d34cb7867220d203e86f90055abd1aabadd7255f` (PR #286).
- `l9.projection/auditor-execution@1` sha256:67dc9b094ae69554c40349213122739777dc9b78391a2b4708d880e52b854937
  → output `l9.projection.auditor-execution/v1`.
- `l9.projection/contracts-conformance@2` sha256:9d403d41c7dfabf9c29eb8e53a20c6056a565f54a8846c6aeef2c91b36ab38df
  → `l9.projection.domain.contracts-conformance/v2`.
- `l9.compose/contracts-conformance@2` sha256:a7f9598045a7e04e053f33bdf6f312f0ec46afe382ed5f72860cf70d588387ce
  → `l9.composed-projection.domain.contracts-conformance/v2`.
- `l9.contract/independent-audit@1` and L9-AUDIT-001 inside the subject, digest
  sha256:5a1d69099644423ea4ed2fdc39bb57bf3ecd1ab35bad7672c5a3cc1243ee2e44.
- Profile digests computed with `CanonicalAuthority.resolve_profile` at compiler `eeac5d28`; `@1` profile digests
  unchanged.
- Spec in `.github`: `docs/candidates/auditor-execution-v1/LANE_SPEC.md` and ADR-043.

The pre-admission proof step in the first amendment runs against these coordinates.

### D. Back-to-back step: final regeneration at the #286 merge commit

The #286 merge commit differs from the candidate commit, so digests bound to the authority revision may need one
final regeneration. It is one mechanical command plus one PR update:

1. With the `.github` authority checkout at the #286 merge commit `<M>`, run from this lane's worktree:

   ```bash
   for p in $(python3 -c 'import tools.authority.produce_projection_bundle as d; print(" ".join(sorted(d.BUNDLES)))'); do
     python3 tools/authority/produce_projection_bundle.py --profile "$p" \
       --authority-root "$HOME/.l9/authority/.github" --authority-revision "<M>" \
       --compiler-revision eeac5d28 || exit 1
   done
   ```

   This runs the driver once per profile in its own `BUNDLES` table, so the 14 bundles above are produced by the
   same loop and no list is maintained by hand. If the build adds a whole-table mode to the driver, that mode
   replaces the loop.
2. Commit the driver output and update this lane's PR once through `make pr`.

Expected STALE window: from the #286 merge until this PR's merge. During it every admitted-mode gate here reports
STALE and coding-agent mode reports BLOCKED. The master merges the two back to back to keep the window to the
length of that one regeneration and CI run.

### E. Tests (added)

- `cto_mode.py on` returns ACTIVE, and every mode gate (architect, Cursor host, coding-agent) is current on the
  re-bound tree.
- `l9-projection-bundle-verify` and trusted replay are green for all 14 bundles.

### F. Standing friction item

F-NEW: any .github semantics merge stales all consumer bundles. Recorded here because the pack's CAMPAIGN and
SOURCE_EVIDENCE files are outside this lane's path.

Proposed durable fix: a required "consumer re-production PR ready" step in the `.github` admission checklist, or
automation that opens the consumer re-production PR when a semantics candidate is cut. Owner: `.github` and
Cursor-Governance.

### C-1. Candidate `d34cb78` is SUPERSEDED-PENDING (2026-12-01, master directive)

- Candidate commit `d34cb7867220d203e86f90055abd1aabadd7255f` in section C is **SUPERSEDED-PENDING**. The `.github`
  lane is making one docs-only push to #286, so the candidate commit will change.
- Expected: the profile digests stay unchanged. The subject digest and the release hashes may move.
- The pre-admission proof binds to the new coordinates the master relays, not to `d34cb78`.
- Section C stays as the prior candidate record and is not edited.

## Amendment 2026-12-01T05:10Z — proven-local result and back-to-back runbook (G28 builder session_017xwbxyPNzsBzXQqzyfdBJJ)

### Result
- Mode (b): G28 can only be green after .github #286 merges. Branch `agent/g28/g28-bundle-reproduce-rebind` (base 7ae42905, unpushed) at 2ffa142c: 748b1be re-bind edits; 813bf8b test updates incl. the @1-pinned-clone test; 2ffa142c 13 regenerated bundles, compiler l9-semantic-compiler 0.10.0 at Quantum-L9/l9-semantic-compiler-engine eeac5d28f9f1a44e72287190b9087d06aeb4d574 (attached read-only, master-approved).
- Digests computed by the builder against candidate 6c12bf73aa1b1707924aa32280e5034ce5ff25e6: contracts-conformance@2 sha256:9d403d41c7dfabf9c29eb8e53a20c6056a565f54a8846c6aeef2c91b36ab38df; compose @2 sha256:a7f9598045a7e04e053f33bdf6f312f0ec46afe382ed5f72860cf70d588387ce; auditor-execution@1 sha256:67dc9b094ae69554c40349213122739777dc9b78391a2b4708d880e52b854937; subject sha256:5a1d69099644423ea4ed2fdc39bb57bf3ecd1ab35bad7672c5a3cc1243ee2e44 (via #284 admission scripts, .github cbfd998, read-only); closure RELEASED_CANDIDATE (`--admitted-base v3.45.0 --require released`). Byte replay of 13 bundles reproduces.
- Harness (disposable authority checkout, origin/main = candidate, temporary @2 records removed after): cto_mode ACTIVE 8/8, architect_mode ACTIVE 7/7, coding_agent_mode ACTIVE, Cursor host binding BOUND. Committed tree: 438 passed, 3 failed (the @2 admission-record pins; need admission records). Full suite NOT RUN (gate).
- BLOCKER (owner .github): `l9.compose/architecture-intelligence@1` fails AMBIGUOUS_SEMANTICS (gate-sdk declared in both technology_capabilities and repository_registry with different content; registry entry from .github a545115, #254, ADR-040; fails identically at .github main d0d29272). 13 of 14 bundles; acceptance of 13/14 is with the master. Deferred session debt `g28-architecture-intelligence-unproducible`.
- Depends on .github main: mode admission (AUTHORITY_REVISION_NOT_INTEGRATED, then ADMISSION_UNRESOLVED without @2 records); Test Suite (3 pin tests); trusted replay (not required; FAIL AUTHORITY_NOT_ON_PROTECTED_MAIN, and its default-branch matrix maps domain_contracts_conformance to @1 until G28 merges); bundle verify (not required; drift job STALE between #286 merge and G28 merge).

### Back-to-back runbook (run after Quantum-L9/.github #286 merges)
Preconditions: lane worktree `/root/.l9/gov-worktrees/g28__g28-bundle-reproduce-rebind` at its committed head; compiler 0.10.0 from eeac5d28f9f1a44e72287190b9087d06aeb4d574 installed in its .venv (`uv pip install --python /root/.l9/gov-worktrees/g28__g28-bundle-reproduce-rebind/.venv/bin/python /home/user/l9-semantic-compiler-engine`); owner's v3.46.0 admission exists and the master has relayed the exact `authority_ref` text.
Step 1 (~10s): `A="$HOME/.l9/authority/.github"; git -C "$A" fetch origin main && git -C "$A" merge --ff-only origin/main && M="$(git -C "$A" rev-parse HEAD)" && echo "$M"`
Step 2 (~2.5min, measured; same shell): `cd /root/.l9/gov-worktrees/g28__g28-bundle-reproduce-rebind && export PATH="$PWD/.venv/bin:$PATH" && for p in $(.venv/bin/python -c 'import tools.authority.produce_projection_bundle as d; print(" ".join(p for p in sorted(d.BUNDLES) if p!="l9.projection/architecture-intelligence@1"))'); do .venv/bin/python tools/authority/produce_projection_bundle.py --profile "$p" --authority-root "$A" --authority-revision "$M" --compiler-revision eeac5d28f9f1a44e72287190b9087d06aeb4d574 --compiler l9-semantic-compiler || exit 1; done`
Step 3 (~2min, hand edit): in `governance/projection-bindings/contracts-conformance.yaml` under `admission.decisions`, REPLACE the two @1 records (not alongside — test_architect_mode requires the decision set to equal the binding's pins) with two records: candidate_ref `l9.projection/contracts-conformance@2`, candidate_digest sha256:9d403d41c7dfabf9c29eb8e53a20c6056a565f54a8846c6aeef2c91b36ab38df; and candidate_ref `l9.compose/contracts-conformance@2`, candidate_digest sha256:a7f9598045a7e04e053f33bdf6f312f0ec46afe382ed5f72860cf70d588387ce; each with decision: admit, admitted_revision: <M>, decided_at: "<admission date>", authority_ref: <owner admission text relayed by the master>.
Step 4 (~3min): `cto_mode`, `architect_mode`, `coding_agent_mode` `on` each report ACTIVE against `$A`; `ops/autonomy/host_binding.py --host cursor` reports BOUND; targeted pytest: tests/ops/autonomy/test_cto_mode.py test_host_binding.py test_planner_mode.py test_architect_mode.py, tests/tools/authority, tests/skills/l9_global_architect, tests/skills/l9_pr_audit, tests/test_operating_plane_v2_projection.py, tests/test_extract_bundle_data.py, skills/l9-coding-agent/tests — all green.
Step 5 (~6–8min): scoped `git add -- generated/governance/{coding_agent_execution,domain_architecture,domain_capabilities_dependencies,domain_contracts_conformance,domain_evidence_provenance,domain_governance,domain_identity_attribution,domain_signals,domain_strategic_value,operating_plane_v2,pr_audit,strategic_planning_context,technical_coordination} governance/projection-bindings/contracts-conformance.yaml` and commit "chore(generated): re-produce bundles at .github <M> and record @2 admission (G28)"; then `python3 ops/autonomy/l4_local.py authorize-release` and `PR_REMEDIATE=0 make pr` as TWO separate calls.
Step 6 (~15–25min, estimate): CI. Required: Analyze (central Core), Lint and Type Check, Test Suite, Root-file append-only gate, governance-self-check, repo-hygiene. Trusted replay's @2 row passes only on the push-to-main run after merge.
Expected STALE window (#286 merge → G28 merge): ~30–45 min. Every admitted-mode gate STALE (NOT_CURRENT_AT_AUTHORITY_MAIN); a CTO clone without /ff reports BLOCKED (measured); coding-agent mode BLOCKED. Afterwards every CTO runs /ff then `cto_mode.py on` before G26 is dispatched.
Proof harness (never committed): `git init -q <new-dir>; git -C <new-dir> fetch -q "$HOME/.l9/authority/.github" <candidate>:refs/remotes/origin/main; git -C <new-dir> checkout -q --detach <candidate>; git -C <new-dir> remote add origin https://github.com/Quantum-L9/.github`; point `--authority-root` at it; candidate-scoped admission records applied temporarily and restored byte-identical.

### Correction 2026-12-01T05:41Z (CTO answer): Step 5 interpreter and G28 write paths

1. Step 5 of the runbook above must authorize the release with the locked interpreter or the make target, never
   bare `python3`:

   ```bash
   "$HOME/.cursor-governance/.venv/bin/python" ops/autonomy/l4_local.py authorize-release
   ```

   or `make l4-authorize`. `make pr` stays a separate call. The rule relied on is `AGENTS.md` §5 Interpreter
   (lines 333-335 on `main` @ `577620ea`):

   > Manual Graphiti / secrets / L4 / `authorize_merge.py` /
   > `sync_generated_artifacts.py` / `port_aws_to_infisical.py` MUST use
   > `"$HOME/.cursor-governance/.venv/bin/python"` (or a `make` target).

   Step 5 as written above is left unchanged (append-only); this correction supersedes its `python3` call.
2. G28's write paths are those listed in this lane file, plus `tests/ops/autonomy/test_architect_mode.py`, which the
   CTO approved at 2026-12-01T03:52Z because it hard-codes `@1` in four tests.
3. Master decision, recorded verbatim: "13 of 14 bundles accepted for G28 (master, 2026-12-01). `architecture-intelligence@1` is a named, pre-existing exclusion: AMBIGUOUS_SEMANTICS — `gate-sdk` declared in both `technology_capabilities` and `repository_registry` since .github a545115 / #254; it predates #286 and is not a mode gate. The .github defect is routed to the .github CTO as a separate lane after v3.46.0. G28's tests assert the other 13 are current and that this one is explicitly reported, not silently skipped."
4. Master ruling, recorded verbatim; it overrides the runbook's Step 3 wording: "No fabricated admission (master, 2026-12-01): there is no `authority_ref` yet and none may be written. The field records the OWNER's admission decision (see the @1 records at governance/projection-bindings/contracts-conformance.yaml:64-65 and :71-72). v3.46.0 is only RELEASED_CANDIDATE with ADR-043 at Candidate; writing `authority_ref` or `decision: admit` now would fabricate an admission. G28 prepares the two @2 records as PENDING (candidate_ref and candidate_digest only; no decision, no admitted_revision, no authority_ref). At admission the strings come verbatim from ADR-043 once the owner's decision is recorded there, shape: 'Quantum-L9/.github ADR-043, admitted by the repository owner on <date> in governed session <id> (Quantum-L9/.github#286, Semantic Foundation v3.46.0)' plus the binding instruction, with admitted_revision = the #286 merge commit.
   Cutover order: operator's admission decision → ADR-043 flipped to Accepted with the owner's quoted words (a .github commit on #286, changing its head but no semantics) → #286 merges → G28 fills the two strings and admitted_revision, regenerates, publishes, merges. Step 3 above is superseded by this order. A rehearsal uses placeholder values that G28's tests reject as un-admitted, so a PENDING record can never pass as admitted."

### Rehearsal 2026-12-01T05:59Z (simulated merge commit)

Facts from the G28 builder, recorded verbatim:

- Simulated M = 5b542bd656b23ba398a1ad37f41f09b12ae8bb3a: `git merge --no-ff` of candidate 6c12bf7 onto .github main d0d29272 in a throwaway checkout built from local objects; tree equals the candidate's (d0d29272 is an ancestor); nothing pushed.
- Measured: step1 0.01s; step2 103.7s (13 bundles, 101 files); step3 0.06s (scripted); step4 35.0s (modes) + 105.1s (targeted pytest, 448 passed).
- Step 4 with placeholder records (`decision: rehearsal`): cto_mode BLOCKED 7/8, architect_mode BLOCKED 6/7, coding_agent_mode ACTIVE, Cursor host binding DEGRADED; the only rejection is contracts-conformance@2 by the shared resolver `skills/l9-coding-agent/scripts/verify_canonical_binding.py` (status BUNDLE_VERIFIED, reason ADMISSION_DECISION_NOT_ADMIT) — intended.
- Runbook changes: Step 1 runs as written at the real cutover (in a rehearsal its `git fetch origin main` would reset the simulated origin/main, so only `merge --ff-only` + `rev-parse` ran). Step 2 is now ONE call using the driver's declared EXCLUDED list: `.venv/bin/python tools/authority/produce_projection_bundle.py --all --authority-root "$A" --authority-revision "$M" --compiler-revision eeac5d28f9f1a44e72287190b9087d06aeb4d574 --compiler l9-semantic-compiler` (`--all --check` reports `EXCLUDED l9.projection/architecture-intelligence@1 … AMBIGUOUS_SEMANTICS …` and `current 13 of 14 bundles; excluded 1`). Step 3 follows the cutover order already recorded (records filled verbatim from ADR-043 with `decision: admit`, `admitted_revision` = the #286 merge commit, replacing the @1 records). Step 5 uses `"$HOME/.cursor-governance/.venv/bin/python" ops/autonomy/l4_local.py authorize-release`, then `PR_REMEDIATE=0 make pr` as a separate call.
- Findings: (a) the pin tests had passed with placeholder records; fixed on G28's branch (they now count only `decision: admit`). (b) OPEN: the shared resolver admits ANY non-empty `authority_ref` with `decision: admit` (a placeholder text resolved ADMITTED_AND_CURRENT); fix owner and design are with the master. (c) PENDING records are not committed: the schema has no PENDING form (`verify_canonical_binding.py:1373` `_DECISION_FIELDS`, `:1426-1429` ADMISSION_DECISION_MALFORMED); the committed binding keeps the @1 records until admission.

## Amendment 2026-12-01: operator-prioritised order (M15)

G28 goes to the first freed coder (lane-a, after G30 merged at `51ac9cb2`). Order:
1. The .github candidate (AUD) reaches RELEASED_CANDIDATE; its CTO sends the candidate head through the master.
   Until then G28 prepares against .github #286 @ `6c12bf73` and compiler `eeac5d28`, which all 14 bundle locks pin.
2. G28 proves against the candidate head and compiler `eeac5d28`; its ready line reads HOLD-FOR-ADMISSION.
3. The operator's owner decision; the admission commit lands on the AUD PR.
4. The master merges AUD, then G28, in one window.
Start point: branch `agent/g28/g28-bundle-reproduce-rebind` @ `2ffa142c` if it still exists, else rebuild from this spec.
