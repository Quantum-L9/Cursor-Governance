# Lane MEM-ON — campaign cg-consolidation-12-11

CTO: `session_017xwbxvJ7QdzetnFhzKPGCJ`. Priority: top. The CTO's lane file
(`.l9/cto-mode/lanes/MEM-ON.md`, CTO workspace) was not readable from the
builder's container, so this copy reproduces the SPEC section of the lane brief
as dispatched, followed by the builder's recorded implementation decisions.

## Spec (as dispatched)

Authority: the operator typed this in the master session on 2026-12-11 (master
directive M-DIR-CG-26, relayed verbatim, the same way MEM16 was recorded):
"change to law? the one that said memory is OFF? yeah that was temporary and
needs to be updated now that it's ON - in every place where it says off, don't
use it, disabled should be on use it enabled. you didn't instruct agents to
enable memory components and use them at all - but you should - that's why we
built it". This is the explicit authorization that MEM16 (§8.18) waited for.

- **LAW.** Append-only: one new dated section in `CANONICAL_LAW.md`, "Memory ON
  (2026-12-11)", quoting the operator and superseding:
  - §8.18 / MEM16: both switches default ON;
  - §8.9 / MEM3: SessionStart hydrates and injects a bounded resume, no longer
    health-only;
  - the §8.18 item 4 open question: the Stop-hook drain and the post-publish
    close run;
  - §8.12 item 6, per ADR-109 Option A: continuations append and never send
    `supersedes`; supersession happens by MAINTAIN only; hydrate selects the
    newest.
  §8.19 stays: the hook lane still neither distills nor phase-locks. Add a
  matching dated `AGENTS.md` amendment. Both files are append-only.
- **RULES.** In `rules/03-graphiti-memory.mdc`, `87-cursor-memory-kernel.mdc`,
  `98-graphiti-memory-gate.mdc` and `85-workflow-state-bridge.mdc`, append dated
  "Updated: 2026-12-11 (§8.20)" paragraphs following each file's convention:
  every "health-only", "off", "do not hydrate at start" and "default off"
  becomes on and required. Regenerate the projections with the repository's
  generators. Never hand-edit generated files.
- **DEFAULTS IN CODE**: each switch is ON when unset, and only an explicit `0`
  turns it off: `L9_MEMORY_SESSION_END_WRITES`, `L9_MEMORY_PR_PUBLISH_WRITES`,
  `L9_PLAN_MEMORY_PREFETCH` (and register it on Claude `UserPromptSubmit`),
  `L9_MEMORY_PE_INGEST_WRITES`.
- **SESSIONSTART INJECTION**: `memory_prefetch.py` runs a bounded hydrate across
  the session's namespaces and injects it through `additionalContext`. Widen
  the `claude-session-start` envelope to admit hydrate and search, with a
  bounded max_records (e.g. 40) and a token budget. Do the same for Cursor's
  `session_start_memory_orchestrator.sh`.
- **CONTINUATION FIX** (ADR-109 Option A): `close_session.py` stops sending
  `supersedes`; add `carrier:hosted` to `carrier_tags`.
- **KEEP**: `CLAUDE_CODE_DISABLE_AUTO_MEMORY=1`; `L9_MEMORY_WRITE_GATES` stays 0.
- **Tests** cover each switch (on by default, off with an explicit 0, its hook
  path), the envelope bounds, SessionStart injection with a fake hosted
  hydrate, and that the close sends no `supersedes`.

## Split (CTO DIRECTIVE, master M-DIR-ALL-121 + M-ANS-CG-122)

MEM-ON is published in two slices. **This PR** touches no auditor-owned file:

- the law section `MEMORY_ON_V1` (next free §8.x), the AGENTS.md amendment and
  the rules 03/85/87/98 paragraphs;
- memory ON through **configuration**: the governed Claude settings env
  (`settings.template.json` -> `.claude/settings.json` and user scope) sets
  the four switches to `1`; the hooks' code defaults are unchanged;
- the SessionStart read bound (`max_read_records` / `max_token_budget`,
  declared on `cursor-session-start`) and the injection: Cursor sessionStart
  hydrates now; Claude's `memory_prefetch.py` hydrates as soon as the
  `claude-session-start` envelope admits `hydrate`, and reports the resume as
  skipped until then;
- the continuation fix (no `supersedes` on any hook record, parked ones
  included), the `next_action` transcript filter, and the plan-prefetch
  hosted receipt id.

**Held slice** (AUD-PATCH-ROUTE, after the auditor re-authors the test
changes as its own commit): the code-default flips (`!= "0"`), the
`claude-session-start` envelope admitting `hydrate`/`search`, and the Claude
`UserPromptSubmit` registration of the planning prefetch. Each needs a change
to an auditor-owned test (`test_hook_envelope.py` MEM-G6,
`test_user_scope_settings.py`, `test_ingest_memory_candidate.py`,
`test_session_start_close_disabled_2.py`). The full MEM-ON branch
(`agent/claude-mem-on/MEM-ON`) keeps that work and the staged patch.

**Cursor configuration gap.** Cursor has no governed env that reaches its
Python hooks (`plan-memory-prefetch.py`) or a Cursor `make pr`; its only switch
loader, `graphiti_load_env` in `ops/hooks/graphiti_common.sh`, serves the shell
hooks from `~/.cursor/graphiti.env`. Cursor's switches therefore turn on with
the held code-default flip, not in this slice.

## Full publish (CTO DIRECTIVE, operator ruling 2026-12-12)

The split merged as #2033. The operator ruled: no waiting for an auditor;
publish the held slice now, apply the auditor-owned test edits, and report any
binding-gate refusal verbatim. This PR carries the held slice on current main:

- code defaults ON (`!= "0"`) for `L9_MEMORY_SESSION_END_WRITES`,
  `L9_MEMORY_PR_PUBLISH_WRITES`, `L9_PLAN_MEMORY_PREFETCH` and
  `L9_MEMORY_PE_INGEST_WRITES`, so Cursor runs them without a governed env
  (closes the Cursor configuration gap above); the settings env stays `1`;
- `claude-session-start` admits `hydrate`/`search` with the 40-record,
  2000-token read bound, so Claude SessionStart injects its resume;
- `plan_memory_prefetch_wrap.py` registered on Claude `UserPromptSubmit`.

The binding gate refused every change to the four auditor-owned tests
(`tests/ops/memory/test_hook_envelope.py`,
`ops/scripts/tests/test_user_scope_settings.py`,
`environment/agents/generated-data/tests/test_ingest_memory_candidate.py`,
`tests/ops/memory/test_session_start_close_disabled_2.py`): "is
auditor-authored; … A builder never edits, moves or deletes the auditor's
tests". Their changes are staged, rebased onto current main, in
[`MEM-ON/auditor-files.patch`](MEM-ON/auditor-files.patch)
(`git apply` from the repository root; checked clean against this head).
Until it is applied those tests pin the old OFF defaults and fail.

**HELD PR (M-DIR-ALL-159: no work sits on local commits).** `make pr` refused
the full slice ("FAIL: reader wave job pytest") on exactly those four tests,
and no skip knob is permitted, so the PR publishes the part the auditor's
tests do not pin and stages the rest as
[`MEM-ON/held-code.patch`](MEM-ON/held-code.patch). In code on this PR:
`L9_MEMORY_PR_PUBLISH_WRITES`, `L9_PLAN_MEMORY_PREFETCH` and the Claude
SessionEnd close (`session_end_close.py`) default ON. In the held patch: the
`claude-session-start` envelope admitting `hydrate`/`search`, the
`UserPromptSubmit` registration (`plan_memory_prefetch_wrap.py` and both
settings files), the PE ingest default (`ingest_memory_candidate.py`) and the
Cursor SessionEnd default (`graphiti-session-end.sh`, with its default-ON test
in `test_session_end_close.py`). Completion is one step:
`git apply MEM-ON/auditor-files.patch MEM-ON/held-code.patch` by an actor
allowed to change the auditor's tests, followed by
`python3 ops/scripts/project_llm_rules.py --root .` and
`python3 ops/scripts/generate_rules_manifest.py`.

**Law follows code (CTO REMEDIATE #2038).** On this PR the law section
`MEMORY_ON_DEFAULTS_V1`, its AGENTS.md amendment and the rule 03/87 paragraphs
claim only the applied code: the PR-publish write, the planning prefetch and
the Claude SessionEnd close default ON. The full-state text moves into
`held-code.patch` with the code it describes: the Claude SessionStart
hydrate/search envelope, the `UserPromptSubmit` prefetch registration, the PE
ingest default ON and the Cursor SessionEnd default ON.

## Builder decisions (recorded per DECISIONS)

1. **Section number: next free, cited by marker** (CTO directive, master
   M-ANS-CG-86). The law section is the next free §8.x after #2019's 3.4.8 pin
   (`MEMORY_RELEASE_348_V1`), titled "Memory ON (2026-12-11)", with HTML marker
   `MEMORY_ON_V1`. Rules, code comments and tests cite the marker, never the
   number, so a renumber on merge touches only the heading.
2. **Read bound as new envelope fields.** `max_records` counts committed
   writes, and the registry requires it to be 0 on a read-only surface. The
   read bound is therefore `max_read_records` (40) and `max_token_budget`
   (2000), enforced by `HookEnvelope.violation` before any call. Declared on
   `claude-session-start` and `cursor-session-start`; a surface that cannot
   hydrate or search may not declare one.
3. **Hosted read path is #2014's.** CG-HOOK-HOSTED-READ (#2014, merged
   35ca3476) already routes hydrate and search to the hosted store on the
   hosted carrier. MEM-ON first built its own route; after merging `origin/main`
   that duplicate was removed (rule 91: the merged code wins) and SessionStart
   uses #2014's path. A refusal is reported (`REJECTED`) and never blocks
   SessionStart.
8. **Base.** Stacked on #2019 (`agent/mem-rebind/MEM-REBIND-348-stack`) per CTO
   directive, so `MEMORY_ON_V1` lands after #2019's `MEMORY_RELEASE_348_V1`. `PR_STACK=auto` refuses
   while sibling chains are open, so the base is set explicitly with
   `PR_BASE`. `origin/main` (with #2014) is merged into the branch too, so
   until #2019 merges main this PR's diff also shows main commits #2019 lacks.
10. **Auditor-owned tests (operator-patch route, CTO ANSWER).** Two
   auditor-authored tests pin the contract before `MEMORY_ON_V1`:
   `tests/ops/memory/test_hook_envelope.py::test_mem_g6_every_other_operation_and_surface_keeps_its_main_admission`
   (claude-session-start operations) and
   `ops/scripts/tests/test_user_scope_settings.py::test_every_hook_registration_lands_in_user_scope`
   (hook inventory 26/20/24). The builder may not edit them and no auditor
   runs, so the exact change is staged as
   `docs/campaigns/cg-consolidation-12-11/lanes/MEM-ON/auditor-files.patch`
   for the operator to apply with `git apply` from the repository root. Both
   tests stay red until it is applied. The patch also carries the default-ON
   flip of the auditor-owned
   `environment/agents/generated-data/tests/test_ingest_memory_candidate.py`
   (MEM-G12 auditor commits 330ef81a, 38a7e9a4): an earlier MEM-ON commit
   edited it by mistake, and it was restored to the exact bytes of 38a7e9a4,
   so its switch tests stay red too until the patch is applied.
   `tests/ops/memory/test_session_start_close_disabled_2.py` (auditor commit
   c563582f) carries one builder edit from that same commit (f5a9bf4b) that
   the gate refuses to undo here (an exact restore of f5ff66f8 bytes was
   refused via Write and via `git checkout`). Per CTO ANSWER option (c) the
   patch carries it: its hunk for that file restores the f5ff66f8 bytes and
   applies the one MEM-ON change, so the file ends as f5ff66f8 plus
   `L9_MEMORY_SESSION_END_WRITES="0"` in
   `test_session_end_switched_off_close_still_records_skipped_disabled`.
9. **CTO items 7 and 8.** The continuation's `next_action` comes from the last
   genuine user/assistant text, never a stringified tool block. The
   plan-prefetch receipt carries the hosted hydrate receipt id when the carrier
   is hosted.
4. **`carrier:hosted`.** `_relayed` already stamps `carrier:<carrier>` for both
   remote carriers on `write`. The continuation `ingest_candidate` has no tags
   field in the memory-owned candidate schema, so no tag was added there
   (raised to the CTO as a question).
5. **Receipt status.** A SessionStart that injected a resume stamps the
   already-accepted `prefetched` status; one that injected nothing stays
   `health_only`.
6. **Claude `UserPromptSubmit`.** Registered through a thin
   `plan_memory_prefetch_wrap.py` that runs the shared hook with `--hook`, so it
   prints only `{"continue": true}`.
7. **Manus** stays health-only: it has no native memory client
   (`UPSTREAM_BLOCKED`) and is outside this lane's paths.

## Operator supersession of the auditor-pinned OFF expectations (2026-12-13)

**Decision (operator, verbatim, 2026-12-13, in the CI-lane session
`session_01FYrDGXoptdh3KPSQjvbqnS`):** "The Memory ON decision is settled.
M-DIR-CG-26 and MEMORY_ON_V1 supersede the previous default-OFF policy. I
explicitly authorize the correction of the following four auditor-authored test
files for the narrow purpose of aligning them with the approved Memory ON
behavior: `tests/ops/memory/test_hook_envelope.py`,
`ops/scripts/tests/test_user_scope_settings.py`,
`environment/agents/generated-data/tests/test_ingest_memory_candidate.py`,
`tests/ops/memory/test_session_start_close_disabled_2.py`. These are authorized
corrections to superseded acceptance expectations, not permission to weaken
unrelated auditor tests." The same directive forbids disabling G13 globally,
forging auditor provenance, modifying role records or creating a permanent file
exemption.

**Provenance kept distinct.**

- *Original auditor evidence* stays as it is: the auditor commits that authored
  these four files (`L9-Session-Role: auditor` trailers, e.g. `f094ccd10`,
  `2d31ea7d7`) remain in history and keep the files under G13 for every later
  change.
- *Operator-authorized successor expectations* are exactly
  [`MEM-ON/auditor-files.patch`](MEM-ON/auditor-files.patch), applied as one
  separate commit that carries **no** auditor trailer and names this decision
  (`L9-Operator-Amendment: MEM-ON 2026-12-13`). That commit changes only the
  default-OFF assertions MEMORY_ON_V1 superseded:
  - the `claude-session-start` envelope admits `hydrate` and `search`;
  - the user-scope hook census counts the planning prefetch observer (27/21/25);
  - PE/SGD ingest calls memory when its switch is unset;
  - session-end closes by default.
  Every explicit-OFF case stays tested: `"0"` and `" 0 "` still make no memory
  call, and the close-disabled test sets `L9_MEMORY_SESSION_END_WRITES=0`.

**Why an operator action is needed.** The repository has no route for a
builder session to commit this. The coding-agent binding gate (G13) admits a
change to these files only as the registered auditor's own verified commit
(AUD-PATCH-ROUTE) or under the global operator breakglass, and the directive
rules out both a new auditor session by default and disabling G13 globally. The
amendment is therefore the operator's own commit. Exact steps are on #2038.
