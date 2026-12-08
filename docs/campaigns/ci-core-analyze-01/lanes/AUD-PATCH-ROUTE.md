# AUD-PATCH-ROUTE — a sanctioned route for an auditor's commit onto an unpublished lane (P2)

Campaign `ci-core-analyze-01`. Builder lane, one PR in Quantum-L9/Cursor-Governance.
Coordinator: CTO session `session_01X2K62HQm161oxvQHXctmSb`. Auditor: auditor-2.

## Defect

The G13 auditor lock in `ops/autonomy/coding_agent_binding_gate.py` lets a builder write an
auditor-authored test only byte-identical to the newest auditor commit reachable from HEAD
(`session_role.auditor_bytes`). `make pr` does not open a PR while those tests fail. So
when a lane's correct fix changes an auditor test, the auditor has nowhere to commit on an
unpublished lane, and the lane deadlocks (CG#1643, MEM-G6). The workaround is for the auditor
to write a format-patch and the builder to apply it with `git am`, with the blob checked at
audit. This lane makes that route first-class.

A second defect sits in the same baseline. `session_role.auditor_commits` counts any commit
carrying `L9-Session-Role: auditor` as an auditor commit. A builder who writes that trailer
moves the baseline itself.

## Spec (CTO brief, binding)

1. The gate accepts an auditor-signed commit on an unpublished lane when the builder applies
   it with `git am`. It verifies the commit's author identity and its auditor trailer
   (`L9-Session-Role: auditor` plus a `Claude-Session:` line naming the registered auditor
   of this lane's CTO). Once accepted, that commit is the new baseline: "byte-identical to
   the newest auditor commit reachable from HEAD" resolves to it.
2. "Only the auditor changes its tests" is not weakened. The gate refuses:
   - a builder-authored commit touching auditor tests;
   - a forged trailer;
   - an auditor session not registered to this CTO;
   - a commit whose author and trailer disagree.
3. Every GATE-FX behaviour is kept: effect-based classification, read-only git, and the
   protected assignment store.
4. The route is documented in the CTO protocol. `MODE.yaml` has one writer at a time, so its
   hunk is a CTO-QUESTION. The text lands here and in `commands/lcto.md` first.
5. Fence: no change to `cto_mode.py`, `session_role.py`, `first_publication_gate.py`,
   `ops/memory/**` or the memory hooks.

## Lane decisions

- **D1 — the trailer is the auditor's alone.** `auditor_trailer_forge_decision` runs on every
  non-auditor Bash command, after the CTO write-effect rule and before the G13 file rule. It
  covers every commit-creating git form whose message the command shows:
  - `commit` and `commit-tree`, with `-m`/`--message` in any spelling (including a short
    cluster such as `-am`);
  - `-F`/`--file` (a file, or a heredoc on `-`);
  - `--trailer`;
  - `-C`/`-c`/`--reuse-message`/`--reedit-message`, and `--amend` without a new message
    (the reused commit's message is read).

  The message is judged with `session_role._carries_auditor_trailer`, the same final-block
  parse the baseline uses. The trailer quoted in prose does not count. A commit whose message
  the gate cannot read (an unreadable `-F` file or an unknown revision) is refused. So is
  `git fast-import` whose stream is unseen or names the trailer. `session_role.py` is
  unchanged: with forging refused at creation, a trailered commit reachable from HEAD is
  either the auditor's own or one that came in through the verified route (D2).
- **D2 — the verified `git am` route.** `auditor_patch_route_decision` runs after D1, for
  every non-auditor Bash command. It reads the commits a `git am` brings (each
  `From <sha>` mail of the mbox, from a file or a heredoc) or a `git cherry-pick` applies
  (`rev-list` of its revisions). A commit carrying the auditor trailer is accepted only when
  `verify_auditor_commit` passes:
  1. the trailer is in the final trailer block (`session_role._carries_auditor_trailer`);
  2. exactly one `Claude-Session` trailer, whose session id (the last URL segment) is an
     auditor in the registry of the builder's CTO (`registered_auditors`);
  3. the commit's author equals that auditor's registered `author` (otherwise author and
     trailer disagree);
  4. every path it changes is a test path.

  The test paths of an accepted commit are exempt from the G13 byte-identity rule in that
  `git am`/`cherry-pick` segment only. After the apply, `session_role.auditor_bytes`
  resolves the baseline to that commit, because it is the newest trailered commit
  reachable from HEAD. A signed commit that fails verification is refused, including one
  that only adds a new test. A commit or patch the gate cannot read is refused. A
  cherry-picked commit without the trailer that changes an auditor-authored test is refused.
  So is a `git am` without the trailer that changes one: the existing byte-identity rule
  covers it.
- **D3 — the trust anchor (provisional, pending CTO ANSWER).** The registry is a committed
  file, `docs/campaigns/<campaign>/cto-auditors.json`:

  ```json
  {"schema": "l9.cto-auditors/v1", "cto_session": "<cto session>",
   "auditors": [{"session": "<auditor session>", "author": "Name <email>"}]}
  ```

  - It is read only as committed at `GRANTS_REF` (`origin/main`), like the grant file, so an
    entry on a lane branch does not count.
  - Every campaign's registry that names the builder's CTO counts.
  - The builder's CTO comes from its own role record (`session_role.child_record()`'s
    `cto_session`).
  - A builder's container holds no pool record, so the pool cannot serve as the anchor.
  - A separate file keeps the closed `l9.cto-grants/v1` schema unchanged.
  - Limit: every session commits under the same host identity, and a `Claude-Session` line
    is text. So the route proves that the trailer names a registered auditor. It does not
    prove that this auditor wrote the patch. The byte-identity check at audit stays the
    backstop.
- **D4 — replaying the baseline stays allowed.** A signed `git am` commit that fails
  verification is still allowed when every file it changes ends byte-identical to the
  current auditor baseline. That is re-applying the auditor's own commit, which G13 already
  allowed (auditor control
  `test_the_auditors_own_format_patch_applied_unchanged_is_allowed`).
- **D5 — published lanes.** The route is not restricted to unpublished lanes. A verified
  auditor commit is equally the auditor's on a published lane, and that is where the
  auditor normally commits directly.

## Open items

- CTO-QUESTION (2026-12-08): confirm the trust anchor in D3, and who writes `cto-auditors.json`
  (the CTO through a PR to `main`). Until a registry is committed for a CTO, the route
  accepts nothing for that CTO's builders (fail closed).
- The `MODE.yaml` hunk for the CTO protocol (one writer at a time) is a CTO-QUESTION. The
  text is in `commands/lcto.md` (the `one_pr_per_lane` sentence).

## Acceptance tests (`tests/ops/autonomy/test_aud_patch_route.py`)

| Criterion | Test |
|---|---|
| forged trailer refused (every message route, every non-auditor role) | `test_a_non_auditor_commit_carrying_the_auditor_trailer_is_refused[*]` |
| ordinary commits unaffected; prose mention allowed | `test_an_ordinary_commit_is_not_refused_for_the_trailer[*]` |
| an unreadable message is refused | `test_an_unreadable_message_file_is_refused` |
| the auditor writes its own trailer | `test_the_auditor_writes_its_own_trailer` |
| a registered auditor's `git am` commit is accepted | `test_a_registered_auditor_commit_applied_with_git_am_is_accepted[*]` |
| it becomes the new baseline | `test_the_accepted_commit_becomes_the_new_baseline` |
| builder edit, forged trailer, unregistered auditor, author/trailer mismatch refused | `test_an_unverified_commit_onto_auditor_tests_is_refused[*]` |
| signed commit changing code, forged new test, lane-only or other-CTO registry, unreadable patch refused | `test_a_signed_commit_that_changes_code_is_refused`, `test_a_forged_signed_commit_adding_a_new_test_is_refused`, `test_a_registry_only_on_the_lane_branch_does_not_count`, `test_a_registry_of_another_cto_does_not_count`, `test_an_unreadable_patch_is_refused` |
| cherry-pick: verified accepted, builder commit refused | `test_a_verified_auditor_commit_can_be_cherry_picked`, `test_a_builder_commit_on_auditor_tests_cannot_be_cherry_picked` |
| G13 and GATE-FX suites still pass | `test_auditor_*`, `test_swarm_role_gate_*`, `test_gate_fx_*`, `test_coding_agent_binding_gate*` |
