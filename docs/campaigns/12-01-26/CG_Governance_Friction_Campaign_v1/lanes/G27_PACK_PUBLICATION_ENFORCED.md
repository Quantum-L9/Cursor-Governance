# Lane G27: Campaign pack publication enforced: no lane, launch, verdict or close without a published pack spec

## MANIFEST

- Campaign `CG-GOV-FRICTION-2026-12-01-v1`, lane `G27` (PACK_PUBLICATION_ENFORCED), priority P1-HIGH, wave 4.
- Write: `Quantum-L9/Cursor-Governance` only, only the paths under WRITE PATHS. Base: fetched `origin/main`
  (design base `9d8be07b`; recheck at bootstrap).
- Read-only: everything else, including `Quantum-L9/.github`.
- Items: operator ruling 2026-12-01 (pack publication).
- Dependencies: sequenced after G04a, G03a, G03b and G20 for their files (one writer at a time); its new module can land first.

## OBJECTIVE

A campaign's lane briefs, decisions and proofs can live only in a transcript, a scratchpad or a `.l9/` working file, where nothing can audit or validate against them (the gov-cto-01 lanes in `LANE_STATUS.md` were dispatched from relayed text, not a pack).

Operator instruction (verbatim): "CTO's must publish their campaign pack so its formalized and retained and can be audited and validated against. Nothing remains only in the scratch pad. That's the equivalent of a black hole. And it violates many org laws."

## EVIDENCE (rev1 citations verified 2026-11-30 at `23e69af7`; rev2 citations 2026-12-01 at `9d8be07b`. Between the two only `AGENTS.md` (append), `governance/cto-mode/MODE.yaml` (#1207), `tests/ops/autonomy/test_cto_reports_to_master.py`, `environment/program-execution/scripts/run_campaign.py` and brief folders changed; recheck MODE.yaml line numbers at bootstrap)

- Basis in existing law (no new law): `Quantum-L9/.github` `semantics/invariants.yaml` L9-PROV-001 (`:107-110`, provenance must resolve authoritative inputs), L9-COORD-001 (`:114-116`, a result is valid only against its declared coordinates), L9-UNKNOWN-001 (`:84-86`, unproven inputs stay explicit), L9-EVIDENCE-001 (`:68-70`) @ `d0d2927`; `ORG_INVARIANTS.yaml` L9-ORG-004 (`:564-565`, one canonical source) and L9-ORG-009 (`:827-828`, enforcement claims must be evidence-backed); `CANONICAL_LAW.md` §5 GitHub SSOT (`:162`) and §6.2.9 receipts bind to artifacts (`:1071`).
- Campaign state is local and unpublished today: `ops/autonomy/cto_campaign.py:11-14,61` (`.l9/cto-mode/`), `.gitignore:119`; `cto_campaign.py:742-801` registers lanes and pool entries with no spec path or commit; `ops/autonomy/projection_mode.py:447-475` `build_launch_spec` carries no spec reference.

## PROPOSED FIX (one bounded change)

New `ops/autonomy/campaign_pack.py`: `resolve(spec_path)` returns the spec's repository, path and the commit at which it is pushed (present on `origin`), or UNPUBLISHED. Then, at call sites owned by other lanes and edited here only after they merge: `cto_campaign lane add/dispatch` refuses a lane without a pack spec at a pushed commit (after G04a); `cto_mode.py launch-spec` for a builder or auditor embeds that spec path and commit in the prompt (after G03a); the G20 verdict record cites it and `verify` fails when it is absent (after G20); `cto_campaign close` fails while pack content is unpublished (after G04a); `MODE.yaml` and `lcto.md` state "nothing a decision or proof depends on may live only in a transcript, scratchpad or `.l9/` working file" (after G03b).

## SCOPE OF THIS PR (CTO ASSIGN, master ruling 2026-12-02 14:16Z)

One PR carrying this amended spec and the code (decisions AUDIT-FLOW, SPEC-IN-PR); the auditor then
adds failing tests to the same PR. No merge wiring: `stack_safe_merge.py` and `merge_gate.py` are
not touched.

1. **`ops/autonomy/campaign_pack.py` (new).** `resolve(spec_path, ...)` returns the spec's
   repository, path and the commit at which it exists on origin (`PUBLISHED`), or `UNPUBLISHED`
   with a reason. Published means: the file is tracked and unmodified in the local checkout (no
   uncommitted or untracked content), the last commit that touched it is the cited commit, and
   GitHub has that commit and the path at it (so it was pushed, to any branch: under SPEC-IN-PR
   the spec travels in the lane's own PR). `check(repo, path, commit)` verifies a cited
   `path@commit` the same way without a local checkout. The local git runner and the REST
   client are injectable, so tests need no network; the default REST client is `gh api` (no
   GraphQL).
2. **`ops/autonomy/cto_campaign.py`, call sites only.** Registering a lane (`pool set --lane`) or
   launching it (`pool set --state assigned|working`) with a spec path that does not resolve to a
   published `path@commit` is refused.
3. **`ops/autonomy/audit_verdict.py`, spec field only.** A verdict body carries
   `Lane spec: <owner>/<repo>:<path>@<40-hex commit>`; the record carries it as `lane_spec`, and
   `verify` refuses a verdict whose line is missing, malformed or does not resolve to a published
   `path@commit`.

**Deferred, with the reason:**

- `ops/autonomy/projection_mode.py` launch-spec field: after G03a, which owns that file and is not
  done (one writer per file).
- The `governance/cto-mode/MODE.yaml` / `commands/lcto.md` sentence ("nothing a decision or proof
  depends on may live only in a transcript, scratchpad or `.l9/` working file"): after G03b, which
  owns those files and is not done.
- `cto_campaign close` refusing unpublished pack content: not in this PR's ASSIGN scope (it names
  lane and launch registration only); the CTO assigns it.

## WRITE PATHS

- `ops/autonomy/campaign_pack.py` (new)
- `tests/ops/autonomy/test_campaign_pack.py` (new)
- `ops/autonomy/cto_campaign.py` (call sites only, after G04a)
- `ops/autonomy/projection_mode.py` (launch-spec field only, after G03a)
- `ops/autonomy/audit_verdict.py` (spec field only, after G20)
- `governance/cto-mode/MODE.yaml and commands/lcto.md` (one sentence, after G03b)
- `governance/cto-mode/schemas/campaign.schema.json` (CTO ANSWER G27-B): an optional `spec`
  (repo, path, commit) on a pool entry. The schema forbids unknown fields, so without it
  `pool set` could not record which published spec a lane was registered against.
- `governance/cto-mode/schemas/audit_verdict.schema.json` (CTO ANSWER G27-B): the record's
  `lane_spec` field, for the same reason.
- Fixtures only, in `tests/ops/autonomy/test_cto_campaign.py`, `tests/ops/autonomy/test_lane_graph.py`
  and `tests/ops/autonomy/test_audit_verdict.py` (CTO ANSWER G27-A; see FIXTURE UPDATES).

## TESTS

- spec path not on origin (unpushed commit, untracked, locally modified, missing) ⇒ `UNPUBLISHED`;
  pushed and clean ⇒ `PUBLISHED` with repo, path, commit
- lane registration or launch with an unpublished spec ⇒ refused; with a published one ⇒ the
  pool entry records it
- verdict without a `Lane spec:` line, with a malformed one, or citing an unpublished
  `path@commit` ⇒ refused
- deferred (not in this PR): launch-spec output carries path@commit; close with unpublished pack
  content ⇒ refused

## FIXTURE UPDATES (CTO ANSWER G27-A)

Each entry is a fixture updated for G27 (spec reference now required). The published spec comes
from a synthesised committed spec and a fake origin client; no assertion was removed or loosened.

- `tests/ops/autonomy/test_cto_campaign.py`: the `ws` fixture (now a checkout holding a published
  spec, with the origin client faked), helpers `_publish_lane_spec`, `_head`, `_PublishedOrigin`
  (new) and `_tracked`; `test_pool_set_upserts_and_lane_set_updates` (passes `--spec`; its exact
  pool-entry expectation now also names the recorded `spec`, which tightens it),
  `test_tick_unchanged_state_prints_nothing`, `test_emitted_checkin_line_runs_through_the_real_parser`,
  `test_lane_record_carries_decision_ids_and_brief_follows_the_lane`,
  `test_campaign_schema_accepts_entries_without_decision_ids`,
  `test_decide_brief_trailer_names_the_lane_decisions` (each passes `--spec`). Every other test
  that uses the `ws` fixture runs unchanged on the new fixture.
- `tests/ops/autonomy/test_lane_graph.py`: the `ws` fixture (publishes a spec and passes
  `--spec`), with the same helpers.
- `tests/ops/autonomy/test_audit_verdict.py`: `_verdict()` (every body now carries a `Lane spec:`
  line), `FakeClient` (also answers as the origin holding that spec), and
  `test_a_pass_line_parses_into_a_schema_valid_record` (its exact record expectation now also
  names `lane_spec`, which tightens it).
- Auditor-authored tests: none of the above. The G20 auditor's tests
  (`test_audit_verdict_malformed_fail_audit.py`, `test_audit_verdict_head_named_line_audit.py`)
  and the lane-graph auditor's `test_lane_graph_r13_sequencing.py` are untouched and pass.

## DECISION

none (narrows; law basis cited).

## NON-GOALS

- No gate, test or merge-authority weakening. A finding that would loosen what a session may do is a
  CTO-QUESTION, not a fix.
- No edit outside WRITE PATHS. No protected root file except as listed, and then append-only.
- Never run `ops/scripts/tests` as a directory; run the named test files.

## DONE

- Targeted tests above pass; `PR_REMEDIATE=0 make pr` green; one PR; `CTO-STATUS: ready-to-merge <pr> <head>`.
