# Session brief: CG-GOV-FRICTION-2026-12-03-v2

CTO session `session_01FYrDGWToMSJedoXF1PvsGW` (Claude Code cloud), 2026-12-03 04:10Z to 15:00Z, repository
`Quantum-L9/Cursor-Governance`. Consolidated from the CTO's record and the six pool agents' end-session briefs
(collected from their transcripts at stand-down, 14:46Z). The operator handed remediation and merge to Cursor at
close; nothing below was merged by this campaign except #1402, which the operator's merge queue landed.

State checked on GitHub at 14:55Z: `main` = `5387a909` (#1402 merged). Read each PR's live head before acting.

## Outcome

1. **CTO mode unblocked.** `/lcto` was BLOCKED and SessionStart printed `default projection binding: NOT BOUND`
   because `.github` v3.46.0 (ADR-043, merged as `acbd296`) added `l9.contract/independent-audit@1` and
   `L9-AUDIT-001`, making `contracts-conformance@1` non-producible and `operating_plane_v2` STALE. #1402 (v1 lane G28)
   re-bound the projection to `@2` (digests match ADR-043) and re-produced every producible bundle at `acbd296` with
   compiler `eeac5d28`. **Merged** as `5387a909`.
2. **Campaign pack** (#1403) chose six lanes from the v1 halt handoff, the master CTO records of 12-01/12-02 and the
   C9 and Memory Layer 3 friction briefs. Each lane was checked against `main` before selection.
3. **Swarm:** five builders and one auditor (owner decisions POOL-CAP, MODELS: `claude-opus-5-5`, medium). Every
   agent reported coding-agent mode ACTIVE before code. Five of six lanes reached audit PASS with required CI green
   at the same head. The auditor failed three lanes on real defects first; all three were fixed and re-audited.

## Pull requests (all open unless stated)

| PR | Lane | Head | Audit | State / next step |
|---|---|---|---|---|
| #1402 | v1 G28: contracts-conformance `@2`, bundle refresh | `9d41527e` | n/a (CTO) | **Merged** `5387a909` |
| #1403 | Campaign pack (docs) | `25cd9b54` | n/a | Cursor remediated 4 review findings in `25cd9b544` (see below); awaits merge |
| #1407 | GV2-05 registry mirror create + CTO adoption | `f9c1f555` | PASS @ `f9c1f55` | **Re-check against the amended spec**: #1403 now requires the old owner's remote `handoff_to`, not a local `adopted_from`; #1407 implements the latter |
| #1406 | GV2-04 isolation gate scratch exemption | `424773e9` | PASS @ `424773e` (after FAIL @ `a6e908c`) | **Re-check against the amended spec**: #1403 narrows the exemption to a marked session scratch root; #1406 exempts everything under `gettempdir()` |
| #1404 | GV2-03 overlap gate honours base-declared `merge=l9-generated` | `6956e070` | PASS @ `6956e07` (after FAIL @ `3dd6ec2`) | merge |
| #1405 | GV2-02 refusals print gate-accepted commands | `9954370f` | PASS @ `9954370` (after FAIL @ `3b02c1b`; shared-file byte identity, CTO ruling) | merge before #1409 |
| #1409 | GV2-06 `make pr` writes both post-publish handoffs | `8c09e375` | PASS @ `8c09e37` (5/5 checks that ran) | stacked on #1405; after #1405 merges, retarget to `main` and confirm **Analyze (central Core)/CodeQL**, which never ran on the stacked base |
| #1408 | GV2-01 auditor mode (incomplete) | `501ec90f` | none (never complete) | blocked; steps below |
| #1325 | v1 G28 acceptance tests (lane-h) | `997fd498` | — | stays open: still asserts `architecture_intelligence` at `acbd296` and the coding-agent pin at `@2`, both upstream-blocked; generated receipts legitimately name the `@1` predecessor, so its "no `@1` reference" test needs the auditor's amendment |

Audit verdict comments (all `l9.audit-verdict/v1`, parsed by `audit_verdict.parse_comment`): #1404
issuecomment-7368953643 (FAIL), -7369389023 (PASS); #1405 -7368953999 (FAIL), -7369456666 (PASS); #1406
-7368997210 (FAIL), -7369323955 (PASS); #1407 -7369026003 (PASS); #1409 -7370079929 (PASS).

Auditor test commits (appended to the builder's file, trailer `L9-Session-Role: auditor`): #1404 `5d35ff0d`
(`ops/scripts/tests/test_pr_overlap_declared_generated.py`, sha256 `cad1bc49…cee9fb`); #1405 `048b791c`
(`tests/ops/scripts/test_refusal_commands_runnable.py`, auditor section sha256 `3bd5806a…db6b1`); #1406 `a5a934a1`
(`tests/ops/autonomy/test_worktree_isolation_scope.py`, sha256 `e8da437a…056167`). Re-check these if a head moves.

### Spec amendments landed by Cursor on #1403 after implementation

Cursor's review of the pack (`25cd9b544`, 4 threads resolved) tightened two specs the builders had already
implemented to the original wording. The audits judged the original wording, so the PASS verdicts on #1406 and #1407
do not cover the amended text:
- GV2-05: adoption requires the old owner's owner-gated remote `handoff_to`, or a handoff already on the fetched
  base; a gitignored `campaign.json` `adopted_from` is not a grant (the original spec made a local file an authority).
- GV2-04: the exemption is a marked session scratch root (env-named, strict child of the temp directory, marker
  session id matching the caller); the temp directory itself is not exempt.
- Briefs: unstacked lanes start from and publish to `origin/campaign/CG-GOV-FRICTION-2026-12-03-v2`; only GV2-01
  stacks on #1402.

## Open items and exact next steps

1. **GV2-01 (#1408)**, branch `agent/gv2-b1/GV2-01`:
   1. Produce `generated/governance/auditor_execution/**` (compiler `l9-semantic-compiler-engine` 0.10.0) with
      `tools/authority/produce_projection_bundle.py --profile l9.projection/auditor-execution@1 --authority-root
      <Quantum-L9/.github checkout> --authority-revision acbd296b0714d83000e4262c737e4aa34ace32d3
      --compiler-revision eeac5d28f9f1a44e72287190b9087d06aeb4d574`, then re-run the same command with `--check`.
   2. Write `governance/authority-bindings/auditor-execution.yaml` (profile digest from the compiler; ADR-043
      admission at `acbd296`).
   3. Stop the coding-agent verdict leaking into a second runtime binding: `ops/scripts/coding_projection_status.py:62`
      `BINDING_PATH` and `tools/authority/verify_coding_projection.py:32` `BUNDLE_PATH` are hard-coded;
      `projection_mode.run_verifier` should pass `--binding`; add an `auditor_execution` row to
      `.github/workflows/l9-projection-bundle-verify.yml`.
   4. Tests: `on` ACTIVE with both projections ADMITTED_AND_CURRENT; digest mismatch fails closed; an auditor binding
      never returns the coding-agent verdict. Until 1–2 land, `auditor_mode.py on` reports `REJECTED (BINDING_ABSENT)`.
2. **#1407 / #1406**: implement the amended specs above, or record why the merged behaviour is acceptable.
3. **#1409**: CodeQL on `main` after retarget; re-audit or carry the verdict if the new head is a pure base merge.
4. **`architecture_intelligence`** is STALE and unproducible at `acbd296` (`AMBIGUOUS_SEMANTICS`: id `gate-sdk`
   asserted by `technology_capabilities $.technologies[4]` and `repository_registry $.repositories[38]`, the latter
   from `.github` #254). Needs an admitted `.github` fix (spec PR `.github` #288). Its non-required
   `verify (architecture_intelligence)` check stays red on `main` and every PR until then.
5. **`governance/authority-bindings/coding-agent-domain-binding.yaml`** stays on `contracts-conformance@1`: upstream
   `l9.domain-consumer-binding/coding-agent@1` and `gar@1` still require `@1`. Moves when `.github` publishes successors.
6. **Combined proof** (`cto_integrate.py`) at campaign close: NOT RUN. Owed on the merged train.

## Operator decisions owed

- Permission for child sessions (and the CTO) to install the pinned compiler into a scratchpad venv, or a provisioned
  compiler venv. Blocks GV2-01 and any future bundle-producing lane.
- `.github` admission of the `gate-sdk` fix.
- Codex review usage limit: "You have reached your Codex usage limits" on every lane PR (account setting).

## Local state at stand-down

No agent holds unpushed work to keep. Discardable: the auditor's two superseded local commits (`eb64c79`, `98db7dd`)
and ten clean audit worktrees; each builder's lane worktree under `/root/.l9/gov-worktrees/` (all equal to their PR
heads); the CTO's worktrees `claude-code__refresh-projection-bundles` (#1402, merged) and
`claude-code__cg-friction-v2-pack` (#1403). Session debt recorded by the CTO:
`architecture-intelligence-ambiguous-gate-sdk` (deferred, upstream), `binding-gate-sed-devnull-false-positive`,
`first-publication-gate-no-auditor-exemption` (both open; carried into the friction brief).

## Pool record

| Agent | Session | Lane(s) | PR(s) |
|---|---|---|---|
| gv2-b1 | `session_01FYrDGYJpATooyXZHK4YT9V` | GV2-01 | #1408 |
| gv2-b2 | `session_01FYrDGZku5pMfF7hxFXFnxx` | GV2-02 | #1405 |
| gv2-b3 | `session_01FYrDGXUFQnWQ19CcM9qE1N` | GV2-03 | #1404 |
| gv2-b4 | `session_01FYrDGZQheGxuH2SsErX3y4` | GV2-04 | #1406 |
| gv2-b5 | `session_01FYrDGWEGkVdPcgSt9ru9ja` | GV2-05, then GV2-06 | #1407, #1409 |
| gv2-auditor | `session_01FYrDGXDfpj6nSWv51QAbPh` | AUDITOR | verdicts above |

All six reported `CTO-STATUS: stood-down` at 14:46Z. None was archived by this CTO; archive each once its PR merges.
