# SCE-REL handoff — CTO-COMPILER (l9-semantic-compiler-engine)

Written 2026-12-08 ~21:25Z on the master's CTO DIRECTIVE HALT (operator halt M-163). This is a
continuation of the scu-2026-12 compiler lane; the earlier record is
`docs/campaigns/12-05-26/scu-2026-12/handoff/compiler.md`, and this file covers only what changed
after it.

- CTO session: `session_01X2K62JU8Bapu1CMGNejt4w` (/lcto-pec).
- Master: `session_01X2K62Fs9h9Pq28LecUkEFs`.
- Exclusive mutation owner: `Quantum-L9/l9-semantic-compiler-engine`, main `9294e4ef`.

## State at halt

| Item | State | Where |
|---|---|---|
| Compiler main | `9294e4ef50621e922fb3d68335c1f9d36a004a0a` | tag `v0.19.0` resolves here (lightweight) |
| v0.19.0 pack | cut from `08e7f34` (#109); digests in `docs/release/v0.19.0/release-build.json` | GitHub Release published 2026-12-07T11:38Z with **no wheel/sdist assets** |
| .github authority | main `575ed15`; v3.48.0 admitted (ADR-045); v3.49.0 CANDIDATE | all 11 compiler-pinned files byte-identical to the `95015fcb` (v3.47.0) pin: no pin refresh needed |

## Lanes (SCE-REL)

| Lane | Kind | State at halt | Artifacts |
|---|---|---|---|
| REL20-NOTES | PEC | **Converged in PEC but NOT published.** Run `9e62a5` completed 2/2 tasks on campaign branch `campaign/sce-rel-rel20-notes` @`164f091` (+142 lines, 2 files). It fails the spec acceptance in two places: (a) DELTA.md is a numbered list of the 36 commits with no class column; (b) RELEASE-NOTES.md cites `95015fcb` but has no ``Authority revision: `Quantum-L9/.github@…` `` line, which `tests/test_release_identity.py:37` needs for RESTAMP #149. The container-local branch is preserved as `rel20-notes-campaign-164f091.patch` beside this file; apply it with `git am` on compiler main `9294e4ef`, fix (a) and (b), then publish. Earlier state: running at halt. First run `f7179e` was rejected before any work: a YAML defect in the spec plus no PyYAML in the toolchain, both fixed. Status of the second run is below. | Spec at `.l9/pec-fill/specs/REL20-NOTES/CAMPAIGN_SOURCE.yaml`, under the compiler checkout's gitignored `.l9`. Writes `docs/release/v0.20.0/DELTA.md` and `docs/release/v0.20.0/RELEASE-NOTES.md`. |
| DEPLOCK | PEC | **NOT_CONVERGED, nothing written.** Run `6ba220` stopped at the campaign stack-proof step with "FAIL: Context7 miss and no validated official docs for install" (the `uv pip compile` install path), before any worker ran. Not relaunched because of the halt. Next run: give the spec the Context7 library (uv / pip-tools) or an official-docs reference for the resolver command. Earlier state: running at halt. FIX-FIRST fix for the pip-audit failure "no uv.lock, requirements.txt or requirements/*.lock" on #110/#111 (run 48161836807, job 147816134444). | Spec at `.l9/pec-fill/specs/DEPLOCK/CAMPAIGN_SOURCE.yaml`. Writes `requirements/runtime.lock` (uv pip compile, hash-pinned) and `docs/campaigns/sce-rel/DEPLOCK/REPORT.md`. |
| REL20-RESTAMP | Claude (master-launched) | Published as compiler PR #149, branch `claude/rel20-restamp`, head `0cbcb496` at halt. Needs NOTES' RELEASE-NOTES.md to stack on. | Session `session_01X2K62GurhTsBsvE431z6ZN`. Spec at `docs/campaigns/scu-2026-12/specs/REL20-RESTAMP.md`. Changes: version 0.19.0→0.20.0 in pyproject, `engine/compiler.py`, CHANGELOG, specimen manifest and pinned test digests. CLAUDE.md and AGENTS.md change through self-host. |
| REL20-BUILD | Claude | Not launched (halt: no new work). | Gate: NOTES and RESTAMP both merged with audit PASS and green CI. Then `tools/release_build.py`, an annotated v0.20.0 tag, and wheel and sdist attached through the existing mechanism. |

**Stacking plan.** RESTAMP stacks on the REL20-NOTES PR. `tests/test_release_identity.py:111` needs
`docs/release/v0.20.0/RELEASE-NOTES.md` to contain exactly one line matching
``^Authority revision: `Quantum-L9/.github@95015fcb19fa5125073d38b1f706088676853598`$``. The NOTES
spec names the revision but not that exact line form, so check it before relaying the NOTES head.

**PEC plumbing.**
- Scratch config: `/root/.l9/sce-rel/config/pec-container.yaml`. It is a copy of the governance
  config plus a `Quantum-L9/l9-semantic-compiler-engine` target (PyYAML 6.0.3, jsonschema 4.26.0,
  `pythonpath: [src]`, validation `make test-fast`) and `L9_ARCHITECTURE_EXTRACTOR` in
  `proxy.env_names`.
- Run with `CONFIG=` and `L9_ARCHITECTURE_EXTRACTOR=deterministic` exported.
- Queue: `<compiler checkout>/.l9/pec-fill/queue.json`.
- Known scratch-target defect: the baseline `make test-fast` ran 2104 passed and 1 failed. The
  failure is `tests/test_sce_gdr_e1_missing_input.py::test_product_build_from_a_directory_without_declarations_refuses`,
  where a subprocess reports "No module named l9_semantic_compiler": a relative `src` PYTHONPATH
  does not survive a changed cwd. Fix: install the package (`pip install -e .`, i.e. installable)
  or use an absolute import root. This is environment-only; the test passes in the repository's
  own CI.
- These files are local to this container. A successor CTO rebuilds them from this description.
- Proposed follow-up: add the compiler target to the governance `pec-container.yaml` through a
  governance lane.

## Open PRs (compiler) at halt

The master ran update-branch on #110, #111, #63 and #64 on 2026-12-08.

| PR | Head | Disposition |
|---|---|---|
| #149 REL20-RESTAMP (`claude/rel20-restamp`) | `0cbcb496` | Ours, via the master's Claude lane. Audit by AUD-PAIR via the master. Stacks on the NOTES PR. |
| #148 ENGINE-F04-1 (ci-core-pec) | `1340707c` | Not ours; owned by the ci-core-pec CTO. Only SonarCloud is red. |
| #111 wheel 0.46.2 (dependabot) | `27594a82` | pip-audit FAIL; the fix is DEPLOCK. Analyze still running. Note: a build-backend bump changes the release-build digests, so land it before or after REL20-BUILD deliberately. |
| #110 setuptools 84.1.0 (dependabot) | `5f521107` | Same as #111. |
| #64 governance-issue.yml pin (dependabot) | `29422cfc` | Required `Analyze (central Core)` still running at halt. Disposition on its result. |
| #63 governance-pr.yml pin (dependabot) | `e45dbd41` | Same as #64. |
| #62 DevPack docs (cryptoxdog) | `020c6304` | Only SonarCloud is red. |

## Decisions (this session)

- **REL-D1:** the v0.19.0 tag is not moved; it is a published tag. The next release is v0.20.0, and
  its notes record the tag/pack discrepancy. The master accepted this.
- **REL-D2:** SemVer for the next release is a pre-1.0 minor, 0.20.0. The delta since the pack is
  additive and candidate-gated, plus receipt-semantics changes (F11/F2).
- **REL-D3:** the release golden restamp and the build/tag are byte-exact work, so they are
  Claude lanes, not PEC.
- **REL-D4:** a PR's pip-audit failure for a missing locked set is a real repo defect, so DEPLOCK is
  a lane; it is not staleness.

## Blockers

- **SonarCloud:** fails on every commit in the compiler, Meta and Topology repos because of the org
  quota ("maximum allowed lines limit of 50000. Current LOC usage is: 189515+"). It is not fixable
  in-repo and is not a required check. It is routed once to the shared CI owner as
  Quantum-L9/l9-ci-core#472. Do not change the compiler's scanning config.
- **9294e4e:** a direct-to-main commit with no PR that sits inside the next release. Its post-hoc
  audit is pending at AUD-PAIR (`session_01X2K62GKdAPoELy353ptQVk`), with the verdict to be posted
  as a commit comment.

## Foundation-gated and external items (unchanged; see the scu-2026-12 handoff)

**Waiting on v3.49.0 admission.** D65 requires a real compiler rehearsal before promotion. Gates
still closed:
- `passes/pattern_port_obligations.py:56` (F5 `port_obligation_ir`)
- `passes/projection.py:389` (F1 / .github#315)
- `passes/implementation.py:56`, `passes/declared_selection.py`, `passes/distribution_plan.py:78`
  (.github#316)
- `passes/repository_projection.py:33` (`l9.repository-projection/v1`, no PR)
- `passes/binding_selection.py:30` (.github#305)

**Other open items.**
- CANDA: FAILs on the auditor-execution@2 D7 route; unresolved with the Foundation CTO.
- CANDB: re-run under the gate, pending.
- Cog W2 re-measure: needs ImplementationIR v2 admitted (#143: not realized).

**F04:** 6 blocked items, all owned outside the compiler (.github Q1/Q3–Q5/Q7, l9-state
Q2/Q6/Q8/Q9, l9-conformance, operator Q10), and zero compiler defects. Q11 is the master's.

## Next actions (successor)

1. Read `queue.json` lane states and the run receipts under
   `/root/.l9/pec-container/runs/`. Publish NOTES and DEPLOCK campaign branches that converged
   (`PR_REMEDIATE=0 make pr` per lane; the spec goes in the PR) and relay their heads to the
   master for AUD-PAIR.
2. Fix the Authority-revision line form on NOTES if needed. Then RESTAMP stacks on NOTES, then
   REL20-BUILD.
3. Disposition #63/#64 on the Analyze result. Re-run #110/#111 CI after DEPLOCK merges.
4. On v3.49.0 admission: reconcile pins and open the gated lanes in the same turn.
