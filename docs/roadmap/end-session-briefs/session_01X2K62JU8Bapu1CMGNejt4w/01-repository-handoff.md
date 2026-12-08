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
| REL20-NOTES | PEC | **Converged in PEC but NOT published.** Run `9e62a5` completed 2/2 tasks on campaign branch `campaign/sce-rel-rel20-notes` @`164f091` (+142 lines, 2 files). It fails the spec acceptance in two places: (a) DELTA.md is a numbered list of the 36 commits with no class column; (b) RELEASE-NOTES.md cites `95015fcb` but has no ``Authority revision: `Quantum-L9/.github@…` `` line, which `tests/test_release_identity.py:37` needs for RESTAMP #149. The container-local branch is preserved in the appendix below; apply it with `git am` on compiler main `9294e4ef`, fix (a) and (b), then publish. Earlier state: running at halt. First run `f7179e` was rejected before any work: a YAML defect in the spec plus no PyYAML in the toolchain, both fixed. Status of the second run is below. | Spec at `.l9/pec-fill/specs/REL20-NOTES/CAMPAIGN_SOURCE.yaml`, under the compiler checkout's gitignored `.l9`. Writes `docs/release/v0.20.0/DELTA.md` and `docs/release/v0.20.0/RELEASE-NOTES.md`. |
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

## Appendix: preserved REL20-NOTES campaign branch (format-patch of `164f091` on compiler `9294e4ef`)

Save the fenced block to a file and run `git am` on it in the compiler repository.

````patch
From 00d3b618dfcc61e1418baed0640f5eb69b644370 Mon Sep 17 00:00:00 2001
From: L9 Program Execution <pec@quantum-l9.invalid>
Date: Tue, 8 Dec 2026 21:28:20 +0000
Subject: [PATCH 1/2] pec: DELTA output

---
 docs/release/v0.20.0/DELTA.md | 61 +++++++++++++++++++++++++++++++++++
 1 file changed, 61 insertions(+)
 create mode 100644 docs/release/v0.20.0/DELTA.md

diff --git a/docs/release/v0.20.0/DELTA.md b/docs/release/v0.20.0/DELTA.md
new file mode 100644
index 0000000..a4cf575
--- /dev/null
+++ b/docs/release/v0.20.0/DELTA.md
@@ -0,0 +1,61 @@
+# l9-semantic-compiler v0.20.0 release delta
+
+Scope: first-parent commits from `08e7f3422d4ab6a21e56cec21bea1d61cf84b325` (exclusive) to
+`9294e4ef50621e922fb3d68335c1f9d36a004a0a` (inclusive). Every fact in this document is taken
+from git output; no fact is recalled.
+
+## Tag state
+
+- Range base `08e7f3422d4ab6a21e56cec21bea1d61cf84b325`, subject from `git log -1`:
+  `Release v0.19.0: first formal compiler release (W4-REL, D12) (#109)`.
+- Range head `9294e4ef50621e922fb3d68335c1f9d36a004a0a`, subject from `git log -1`:
+  `fix(rehearsal): report pre-build product gate separately`.
+- `git rev-parse v0.19.0` resolves to `9294e4ef50621e922fb3d68335c1f9d36a004a0a` (the range head).
+- `git log -1 v0.20.0` fails with `fatal: ambiguous argument 'v0.20.0': unknown revision or path
+  not in the working tree.` — no `v0.20.0` tag exists.
+- `git describe --tags 9294e4ef50621e922fb3d68335c1f9d36a004a0a` prints `v0.19.0`.
+- `git describe --tags 08e7f3422d4ab6a21e56cec21bea1d61cf84b325` fails with
+  `fatal: No tags can describe '08e7f3422d4ab6a21e56cec21bea1d61cf84b325'.` — no tag is an
+  ancestor of the range base.
+
+## First-parent commits
+
+Each commit appears exactly once below, in first-parent order (newest first), as reported by
+`git log --first-parent`.
+
+1. `9294e4ef50621e922fb3d68335c1f9d36a004a0a` — fix(rehearsal): report pre-build product gate separately — cryptoxdog — Mon Dec 7 11:06:56 2026 +0000
+2. `5fdd66d71675faf9e006db6ac09a014b334fdcfd` — docs(scu-2026-12): CAND-EVIDENCE — candidate receipts CAND-C2 and CAND-F02 committed for independent audit (#146) — Igor Beylin — Mon Dec 7 01:15:20 2026 -0500
+3. `736e17e63f5f233a30334c030045e3131aca51fd` — W2-RG06: consume RepositorySpec projection_compilation behind a pending-admission gate; no node binding for a non-node product (#145) — Igor Beylin — Mon Dec 7 00:46:15 2026 -0500
+4. `e689e6dafd029971d477399bc37f1b2fb1f4e8c0` — feat(projection): SCU P3 — F1 successors consume reference_closure, independently checked; pinned to the v3.49.0 CANDIDATE (.github#315) (#126) — Igor Beylin — Mon Dec 7 00:37:59 2026 -0500
+5. `a343e8e8b91a848b2041f787285edc68a0692d99` — W2-3: repository_structure_realized requires realization evidence (post-build gate, ruling c2) (#144) — Igor Beylin — Mon Dec 7 00:28:49 2026 -0500
+6. `9bf65da8b44d001f8b9dc9d4e2e85983a7ced909` — docs(scu-2026-12): W2-8 — Cog W2 measurement report with pinned compiler runs (#143) — Igor Beylin — Mon Dec 7 00:06:15 2026 -0500
+7. `a162e9e8a1090c8baccef8a19a1d6d72068f68b1` — feat(scu-2026-12): W2-RG02 — dependency-package binding selection behind the pending-admission candidate route (#142) — Igor Beylin — Sun Dec 6 23:43:49 2026 -0500
+8. `9ce57a2358093005c1e7990bacf6aae9a32006ef` — fix(scu-2026-12): W2-U01 — product_ref equals the bound topology's product.id (#141) — Igor Beylin — Sun Dec 6 22:31:01 2026 -0500
+9. `c74df1943119012e952277b23846273ed878dbaf` — docs(scu-2026-12): W2-1c — label B05 and B02(d) INTERIM; record Foundation routing of UG-1..UG-4 (#140) — Igor Beylin — Sun Dec 6 22:30:45 2026 -0500
+10. `c91dc78260fe16e66481b1558109604e0d8c8ff7` — W2-RG08: declared witnesses lowered to fixture cases; local-call pytest driver (#139) — Igor Beylin — Sun Dec 6 22:21:42 2026 -0500
+11. `0217ba4d38cdeba53864335606831aaa5a6858b6` — feat(scu-2026-12): IMPL-IR-V2 — candidate l9.implementation-ir/v2 behind a pending-admission gate (bound to .github#316 @ 26b0ba5c) (#138) — Igor Beylin — Sun Dec 6 21:52:58 2026 -0500
+12. `d7252272266a22fe7141efe64d75cef543156928` — feat(scu-2026-12): W2-RG03 — generic Python distribution plan through the admitted pyproject binding (#135) — Igor Beylin — Sun Dec 6 21:52:41 2026 -0500
+13. `2b646c41df67ddb25bbe8af1cc5bb25bf31d0641` — docs(scu-2026-12): W2-1 — U-05/U-06 architecturally resolved (Foundation candidate in preparation, not admitted); ownership split and guardrails (#137) — Igor Beylin — Sun Dec 6 21:35:22 2026 -0500
+14. `5283faae8e6a8a7091c8e34df5800a8cf661a677` — W2-2: realization-hierarchy census for Cog W2 (compiler-first, D18 = B) (#133) — Igor Beylin — Sun Dec 6 21:35:04 2026 -0500
+15. `081c9739d9155c81f179b321967a392fdbe1eb51` — feat(scu-2026-12): W2-RG0405 — non-node architecture file (RG-04) and product-neutral CLAUDE.md (RG-05) (#134) — Igor Beylin — Sun Dec 6 21:11:14 2026 -0500
+16. `271b8a23c75b7abbc01b2d31297f6453d16d9667` — docs(scu-2026-12): W2-1 — mission-demand behavior-contract closure (#131) — Igor Beylin — Sun Dec 6 21:04:06 2026 -0500
+17. `ba84894fe54efe2e62f0a725f5fdac6e0249476b` — feat(scu-2026-12): D22W-MAP — typed additional_properties value descriptor in candidate-v2 (#136) — Igor Beylin — Sun Dec 6 21:03:46 2026 -0500
+18. `68315327f371d78cdc34dd5559c9aae4f7ac31ed` — docs(scu-2026-12): W2-0 — Cog W2 dependency-closure census (#132) — Igor Beylin — Sun Dec 6 21:03:43 2026 -0500
+19. `289ef2366a7401459b5bb95fea433f3991310664` — docs(scu-2026-12): W2-RESOLVE — Cog W2 unknowns record, owner decisions, named dependencies (#130) — Igor Beylin — Sun Dec 6 20:03:26 2026 -0500
+20. `2084aac547bfb3b2997e887eb54cae6e8080ade4` — fix(scu-2026-12): PHASE-F2 — receipts claim only what the producer witnessed (PHASE-AUDIT F2-1..F2-4) (#129) — Igor Beylin — Sun Dec 6 20:03:07 2026 -0500
+21. `40a60d0ebfd15b078f171bdb4befd8404aeb7082` — F04: close the realization-gap campaign with dispositions, counts and five verdicts (#125) — Igor Beylin — Sun Dec 6 19:14:02 2026 -0500
+22. `09d1c372f03850d60443cec2c6399961e904d81f` — fix(scu-2026-12): PHASE-F1-1 — Stage 8/12 gates block acceptance, not the build (#128) — Igor Beylin — Sun Dec 6 18:35:07 2026 -0500
+23. `5b59a663f6d5e726140bf2e7ce8b7d180e190ae2` — fix(scu-2026-12): PHASE-F1-2 — named gate for the pending-admission closure operation (#127) — Igor Beylin — Sun Dec 6 18:01:20 2026 -0500
+24. `fea45a69824713bb61d6c542436146b21f283752` — docs(scu-2026-12): PHASE-AUDIT — compiler checks against the lifecycle boundary (#124) — Igor Beylin — Sun Dec 6 14:29:19 2026 -0500
+25. `064cbf9e79e5fb0f6759abe520441228d7a184af` — feat(sce-gdr-01/E3): generic templated-text target and pinned opaque-asset passthrough (#123) — Igor Beylin — Sun Dec 6 10:57:40 2026 -0500
+26. `daf7ad755d717a70babe75f89ee02b2190f2cd42` — fix(sce-gdr-01/GDR-E1): a missing declaration input is a typed refusal (F2) (#122) — Igor Beylin — Sun Dec 6 10:08:52 2026 -0500
+27. `9cd1739afd0cb69e89734acaa583a2f4fb4dcd52` — docs(sce-gdr-01): W1 baseline, authority closure and W2/W3 failure map (#121) — Igor Beylin — Sat Dec 5 21:09:47 2026 -0500
+28. `094faae5bb39f28839d1c52c03d79e3135092e66` — feat(projection): SCU P2 computed membership closure as the F1 candidate reference_closure operation (#117) — Igor Beylin — Sat Dec 5 20:06:07 2026 -0500
+29. `91e1d79c75dd3eecbd70f072ce3491062e12d8f6` — feat(scu-2026-12/A4): resolve derived port obligations against existing qualified bindings (#120) — Igor Beylin — Sat Dec 5 19:44:34 2026 -0500
+30. `bdebb041aa1abfbe3db8a58e65e169d7dd502c95` — build(Repo.mk): repo-test-fast admits modules by pure line insertion (scu-2026-12/R2) (#119) — Igor Beylin — Sat Dec 5 18:02:43 2026 -0500
+31. `9208b98626e2bd79a8d4b8d4b30d575545e93916` — feat(scu-2026-12/A3): derive pending-admission port_obligation_ir from selected patterns (#118) — Igor Beylin — Sat Dec 5 17:54:30 2026 -0500
+32. `1db2ac44240a311a9ee1df7ed3a8e3b172a2f0a5` — docs(scu-2026-12): A0 pattern realization census (#112) — Igor Beylin — Sat Dec 5 17:53:56 2026 -0500
+33. `4b14517fabb2787b1f6ae45f8053614da6bc82c9` — docs(scu-2026-12): P1 selector/schema membership dependency census (#114) — Igor Beylin — Sat Dec 5 17:37:39 2026 -0500
+34. `5ad6ec6fbf5dca671a3ad5a7cdada5f9794fbaba` — build(Repo.mk): list repo-test-fast modules one per line (scu-2026-12/R1) (#116) — Igor Beylin — Sat Dec 5 17:28:20 2026 -0500
+35. `42d2f107fac8b05fdc3c8994206f4d338a62f7a1` — docs(scu-2026-12/A5): comparative witness census for pattern-to-port derivation (#113) — Igor Beylin — Sat Dec 5 17:11:32 2026 -0500
+36. `2b9ea51aa2d406d7209f5466e5cf454e13ffc130` — test(scu-p0): witness the auditor-admission membership regression (#115) — Igor Beylin — Sat Dec 5 17:10:57 2026 -0500
-- 
2.43.0


From 164f09176fd3efa1aceb06a91d9d660e07d1deca Mon Sep 17 00:00:00 2001
From: L9 Program Execution <pec@quantum-l9.invalid>
Date: Tue, 8 Dec 2026 21:30:32 +0000
Subject: [PATCH 2/2] pec: RELEASE-NOTES output

---
 docs/release/v0.20.0/RELEASE-NOTES.md | 81 +++++++++++++++++++++++++++
 1 file changed, 81 insertions(+)
 create mode 100644 docs/release/v0.20.0/RELEASE-NOTES.md

diff --git a/docs/release/v0.20.0/RELEASE-NOTES.md b/docs/release/v0.20.0/RELEASE-NOTES.md
new file mode 100644
index 0000000..fe1360f
--- /dev/null
+++ b/docs/release/v0.20.0/RELEASE-NOTES.md
@@ -0,0 +1,81 @@
+Status: DRAFT, not released
+
+# l9-semantic-compiler v0.20.0: release notes (DRAFT)
+
+This document is a draft, not authority, and not a release. It is assembled from
+`docs/release/v0.20.0/DELTA.md` and the repository at commit `00d3b618dfcc61e1418baed0640f5eb69b644370`.
+No qualification, audit, or CI result is asserted anywhere in this document. The tag, the GitHub
+release, and any package publication belong to the CTO after audit and required CI at the exact
+merged revision; none of those steps has occurred for this draft.
+
+## Scope
+
+This draft covers the first-parent commits recorded in `docs/release/v0.20.0/DELTA.md`, from
+`08e7f3422d4ab6a21e56cec21bea1d61cf84b325` (exclusive; the v0.19.0 release commit) to
+`9294e4ef50621e922fb3d68335c1f9d36a004a0a` (inclusive). Every fact in this draft is taken from
+DELTA.md or from git output; no fact is recalled.
+
+## Version and authority
+
+The version is still `0.19.0` (`pyproject.toml` and `SemanticCompiler.version`). No `v0.20.0` tag
+exists and the version has not been bumped: DELTA.md records that `git describe --tags` at the
+range head still reports `v0.19.0` and `git log -1 v0.20.0` has no such revision. The canonical
+authority revision is unchanged at
+`Quantum-L9/.github@95015fcb19fa5125073d38b1f706088676853598` (`_CANONICAL_AUTHORITY_REVISION` in
+`src/l9_semantic_compiler/product/compiler.py`). Pending-admission candidate pins referenced by the
+delta (the v3.49.0 CANDIDATE at `.github#315`, and `.github#316 @ 26b0ba5c`) are candidate pins,
+not admitted authority.
+
+## Changes by area
+
+The 36 first-parent commits in DELTA.md group into the following areas. Each entry describes what
+the commits do; none of this is a qualification, audit, or CI result.
+
+- **Projection and reference closure.** SCU P2 computes the F1 candidate `reference_closure`
+  operation as a computed membership closure (#117). SCU P3 makes F1 successors consume
+  `reference_closure` with independent checking, pinned to the v3.49.0 CANDIDATE (`.github#315`)
+  (#126).
+- **Pattern-to-port derivation.** A3 derives the pending-admission `port_obligation_ir` from
+  selected patterns (#118). A4 resolves derived port obligations against existing qualified
+  bindings (#120). A5 records a comparative witness census for pattern-to-port derivation (#113).
+- **Dependency packaging and binding selection.** W2-RG02 puts dependency-package binding selection
+  behind the pending-admission candidate route (#142). W2-RG03 plans a generic Python distribution
+  through the admitted pyproject binding (#135).
+- **RepositorySpec projection consumption.** W2-RG06 consumes the RepositorySpec
+  `projection_compilation` behind a pending-admission gate, and gives a non-node product no node
+  binding (#145).
+- **Candidate `l9.implementation-ir/v2`.** IMPL-IR-V2 adds the candidate `l9.implementation-ir/v2`
+  behind a pending-admission gate, bound to `.github#316 @ 26b0ba5c` (#138).
+- **Non-node architecture and product-neutral documentation.** W2-RG0405 adds a non-node
+  architecture file (RG-04) and a product-neutral CLAUDE.md (RG-05) (#134).
+- **Realization evidence gate.** W2-3 makes `repository_structure_realized` require realization
+  evidence (post-build gate, ruling c2) (#144).
+- **Witnesses and fixture cases.** W2-RG08 lowers declared witnesses to fixture cases with a
+  local-call pytest driver (#139).
+- **Typed additional properties.** D22W-MAP adds a typed `additional_properties` value descriptor in
+  candidate-v2 (#136).
+- **Templated text and opaque assets.** sce-gdr-01/E3 adds a generic templated-text target and a
+  pinned opaque-asset passthrough (#123). GDR-E1 makes a missing declaration input a typed refusal
+  (F2) (#122).
+- **Receipt and gate honesty.** PHASE-F2 makes receipts claim only what the producer witnessed
+  (#129). PHASE-F1-1 makes the Stage 8/12 gates block acceptance, not the build (#128). PHASE-F1-2
+  names the gate for the pending-admission closure operation (#127).
+- **Rehearsal and product identity fixes.** The rehearsal now reports the pre-build product gate
+  separately (`9294e4ef50621e922fb3d68335c1f9d36a004a0a`). W2-U01 makes `product_ref` equal the
+  bound topology's `product.id` (#141).
+- **Build and test wiring.** Repo.mk lists `repo-test-fast` modules one per line (R1, #116) and
+  admits modules by pure line insertion (R2, #119). A test witnesses the auditor-admission
+  membership regression (#115).
+- **Census, measurement, and campaign records.** The remaining commits are documentation and census
+  records for Cog W2 and sce-gdr-01 (W2-0 #132, W2-1 #131 and #137, W2-1c #140, W2-2 #133, W2-8
+  #143, W2-RESOLVE #130, PHASE-AUDIT #124, F04 #125, A0 #112, P1 #114, W1 baseline #121), and
+  candidate receipts committed for independent audit (#146). "Committed for independent audit" is
+  the intent recorded in that commit subject, not an audit result.
+
+## Artifacts
+
+UNKNOWN
+
+## Consumer pins
+
+UNKNOWN
-- 
2.43.0

````
