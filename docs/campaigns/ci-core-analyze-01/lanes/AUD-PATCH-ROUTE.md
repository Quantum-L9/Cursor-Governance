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
- **D2 — the verified `git am` route.** Open: the trust anchor for "the registered auditor of
  this lane's CTO" is a CTO-QUESTION (below).

## Open item (CTO-QUESTION, 2026-12-08)

A builder's container holds no pool record (`$HOME/.l9/cto/pools/` is absent; `read_pool`
reads the CTO's own machine). Every session commits as `Claude <noreply@anthropic.com>`, so
the author identity does not tell the auditor from the builder. The question asks which
anchor names the registered auditor in a builder's gate:

- (a) a committed `auditors` list in the campaign grant file, which builders may not write;
- (b) provenance by an `audit/<lane>` ref;
- (c) a per-session signature.

## Acceptance tests (`tests/ops/autonomy/test_aud_patch_route.py`)

| Criterion | Test |
|---|---|
| forged trailer refused (every message route, every non-auditor role) | `test_a_non_auditor_commit_carrying_the_auditor_trailer_is_refused[*]` |
| ordinary commits unaffected; prose mention allowed | `test_an_ordinary_commit_is_not_refused_for_the_trailer[*]` |
| an unreadable message is refused | `test_an_unreadable_message_file_is_refused` |
| the auditor writes its own trailer | `test_the_auditor_writes_its_own_trailer` |
| G13 and GATE-FX suites still pass | `test_auditor_*`, `test_swarm_role_gate_*`, `test_gate_fx_*`, `test_coding_agent_binding_gate*` |
