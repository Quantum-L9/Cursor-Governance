# Lane G13: Role gates: auditor role, pool membership, campaign HOLD

## MANIFEST

- Campaign `CG-GOV-FRICTION-2026-12-01-v1`, lane `G13` (ROLE_GATES_AUDITOR_POOL_HOLD), priority P1-HIGH, wave 2.
- Write: `Quantum-L9/Cursor-Governance` only, only the paths under WRITE PATHS. Base: fetched `origin/main`
  (design base `9d8be07b`; recheck at bootstrap).
- Read-only: everything else, including `Quantum-L9/.github`.
- Items: audit agent role; T9 (D6 adopted); approved addition 2 (HOLD); hierarchy gaps (master/repo-CTO do not code; one auditor per pool).
- Dependencies: G04b (registry hold and decisions mirror).

## OBJECTIVE

Only `swarm_child` and `cto` roles exist; "only your own pool" is a prompt rule; nothing stops a launch or dispatch while the operator wants a campaign held.

## EVIDENCE (rev1 citations verified 2026-11-30 at `23e69af7`; rev2 citations 2026-12-01 at `9d8be07b`. Between the two only `AGENTS.md` (append), `governance/cto-mode/MODE.yaml` (#1207), `tests/ops/autonomy/test_cto_reports_to_master.py`, `environment/program-execution/scripts/run_campaign.py` and brief folders changed; recheck MODE.yaml line numbers at bootstrap)

- `ops/autonomy/session_role.py:44-52` (two roles), `:67-71,149-171` (record), `:15-19` (self-registered, narrows only).
- `ops/autonomy/swarm_role_gate.py:52-67` (child deny-all), `:127-135` (launch sentinel), `:166-198,205-217` (reporting-CTO rules); no target-membership check.
- `ops/autonomy/coding_agent_binding_gate.py:302-305` (child file-tool gate).
- No hold/pause/GO anywhere in `cto_campaign.py`, `cto_mode.py`, `swarm_role_gate.py`, `MODE.yaml`.

## PROPOSED FIX (one bounded change)

(1) `ROLE_AUDITOR` and `register-auditor --cto-session` in `session_role.py`. (2) `swarm_role_gate`: auditor denied every cross-session tool like a child; a launch whose prompt carries the AUDITOR sentinel is allowed for a CTO. (3) `coding_agent_binding_gate`: an auditor may edit only test paths (`tests/**`, `**/tests/**`, `**/test_*.py`) and only in a worktree whose branch is `audit/<pr>-<sha>`. (4) Pool record: a PostToolUse hook on `create_session` appends the session id to `~/.l9/cto/pools/<cto_session>.json`; steering calls to a target outside pool ∪ {master} are denied when a pool record exists (D6 adopted). (5) HOLD: `create_session` and a `send_message` carrying `CTO ASSIGN` are denied while the campaign hold record (registry, G04b) says held; a hold is released only by an answered operator decision id recorded in the ledger. A hold record that cannot be read while a campaign record exists ⇒ deny. (6) Hierarchy gaps: a session registered as `cto` (master or repo CTO) may edit only `.l9/**` and the campaign's declared `cto_paths` (`coding_agent_binding_gate`); a pool may hold exactly one live auditor (pool record).

## WRITE PATHS

- `ops/autonomy/session_role.py`
- `ops/autonomy/swarm_role_gate.py`
- `ops/autonomy/coding_agent_binding_gate.py`
- `environment/agents/adapters/claude-code/hooks/` (new PostToolUse pool hook file)
- `environment/agents/adapters/claude-code/settings.template.json` (hook registration only)
- `tests/ops/autonomy/test_session_role.py`
- `tests/ops/autonomy/test_swarm_role_gate_pool.py` (new)
- `tests/ops/autonomy/test_swarm_role_gate_hold.py` (new)
- `tests/ops/autonomy/test_coding_agent_binding_gate_swarm_child.py`

## TESTS

- auditor `send_message` ⇒ deny; auditor Edit of `ops/x.py` ⇒ deny; of `tests/ops/test_x.py` on `audit/…` ⇒ allow
- steer a non-pool session with a pool record ⇒ deny; pool member or master ⇒ allow; no record ⇒ unchanged
- held campaign ⇒ `create_session` and `CTO ASSIGN` denied; after a recorded GO ⇒ allowed; unreadable hold ⇒ deny
- CTO Edit of `ops/x.py` ⇒ deny; of `.l9/cto-mode/x.json` or a declared cto path ⇒ allow
- second auditor launch in one pool ⇒ deny

## DECISION

none (D6 adopted; all narrowing). D2 and D9 would land here only if approved.

## NON-GOALS

- No gate, test or merge-authority weakening. A finding that would loosen what a session may do is a
  CTO-QUESTION, not a fix.
- No edit outside WRITE PATHS. No protected root file except as listed, and then append-only.
- Never run `ops/scripts/tests` as a directory; run the named test files.

## DONE

- Targeted tests above pass; `PR_REMEDIATE=0 make pr` green; one PR; `CTO-STATUS: ready-to-merge <pr> <head>`.

## AMENDMENT 2026-12-02 (master ruling 14:17Z; CTO ASSIGN G13 ROLE GATES)

One PR. This amended spec is its first commit; the builder codes first and the auditor adds failing tests after (AUDIT-FLOW, SPEC-IN-PR). Base: fetched `origin/main` `3b01d0c9`.

### Priority: a builder cannot edit an auditor-authored test file (a gate, not a hand check)

Today the CTO proves byte-identity of auditor tests by comparing blob SHAs by hand (MODE.yaml `invariants.one_pr_per_lane`). This lane makes it mechanical.

1. **What makes a file auditor-authored.** GitHub authorship is the operator for every session, so the gate uses two facts it can check:
   - (a) **Commit trailer.** The file's path, followed through `git log` from `HEAD` in its repository, is touched by a commit whose message carries the trailer `L9-Session-Role: auditor`. `session_role.py trailer` prints that line only for a session registered with `register-auditor`, and the auditor's launch prompt has it appended to every test commit beside its `Claude-Session:` trailer. History cannot be rewritten (no force-push, no rebase), so once a path is in such a commit it stays protected on every branch that carries it.
   - (b) **Header marker.** The file's first 10 lines contain `l9-auditor-authored`.

   Either one is enough. Both only narrow what a session may do: a builder that adds the trailer or the marker protects the file against itself and gains nothing (L9-MONOTONIC-001). Only test-shaped paths are checked: `tests/**`, `**/tests/**` and `**/test_*.py`, which is the auditor's whole write scope (item 3 below).
2. **What is refused.** Every session that is not registered as `auditor` is refused a write to an auditor-authored path. That covers a builder (`swarm_child`), a `cto`, an unregistered solo session and a session whose role cannot be read. Refused writes are:
   - `Write`, `Edit`, `MultiEdit` and `NotebookEdit`;
   - a `Bash` command that names the path in a segment which is not a read. The read allowlist is `cat`, `head`, `tail`, `less`, `wc`, `grep`, `rg`, `diff`, `cmp`, `sha256sum`, `ls`, `stat`, `pytest`, `python -m pytest`, and the `git` reads `diff`, `log`, `show`, `status`, `blame`, `ls-files`, `cat-file` and `rev-parse`. A segment containing an output redirection `>` is never a read.
3. **The one exception: a byte-identical apply.** A `Write` whose content, or an `Edit` whose result, equals the path's bytes at the newest commit carrying the trailer is allowed. A `git merge`, `git fetch` or `git cherry-pick` that brings auditor commits in does not name the path and is not refused.
4. **Fail closed.**
   - If the role record exists but is unreadable or malformed, the role is unknown and the session is treated as not-auditor.
   - If the path's auditor status cannot be determined, because git fails inside a repository, a non-auditor write is refused.
   - Operator breakglass is the existing `L9_CODING_BINDING_AUTHORIZED=<reason>`, never a bare flag.
5. **Limit (stated, not hidden).** The Bash check reads the command text. A write that names the file indirectly, for example through a glob, a variable or a script file, is not seen. The CTO's byte-identity proof at audit stays the backstop; this gate removes the routine hand check.

### Changes to the items above

- **Item (3).** An auditor may edit only test-shaped paths. The `audit/<pr>-<sha>` branch condition is dropped, because AUDIT-FLOW and SPEC-IN-PR have the auditor commit its tests onto the lane's own PR branch. This narrows nothing that exists today: there was no auditor role to narrow.
- **Item (2).** An auditor launch is recognised by `register-auditor` in its `append_system_prompt`. A CTO, including a reporting CTO, may launch it when the prompt also carries the child REPORTING rule and no `register-cto`. A second auditor launch is refused while the pool records a live auditor (item 6).
- **Item (4).**
  - The pool record is `~/.l9/cto/pools/<CTO session id>.json` (`l9.cto-pool/v1`).
  - A PostToolUse observer hook, `environment/agents/adapters/claude-code/hooks/swarm_pool_posttool.py`, adds the created session with its role (`auditor`, `cto` or `swarm_child`) after a `create_session`, and removes a member after an `archive_session`.
  - Steering is `send_message`, `interrupt_session`, `archive_session`, `unarchive_session`, `set_session_title` and `set_session_tags`. When a pool record exists, steering a target outside the pool and the CTO's master is refused. An unreadable pool record also refuses steering.
- **Item (5).** HOLD is read through `cto_campaign.load_campaign` and `cto_claims.read_records` (G04b registry).
  - Applies only when `.l9/cto-mode/campaign.json` exists in the session's workspace.
  - A held campaign refuses `create_session` and any `send_message` carrying `CTO ASSIGN`.
  - Any repository whose record is not `ok` refuses those calls too.
- **Item (6).** A registered `cto` may edit only `.l9/**` and the campaign's `cto_paths`, read from `campaign.json` when present.

### Write paths (unchanged; the new hook file is named)

- `ops/autonomy/session_role.py`
- `ops/autonomy/swarm_role_gate.py`
- `ops/autonomy/coding_agent_binding_gate.py`
- `environment/agents/adapters/claude-code/hooks/swarm_pool_posttool.py` (new)
- `environment/agents/adapters/claude-code/settings.template.json` (hook registration only: the PostToolUse pool observer, and `Bash` added to the binding gate's PreToolUse registration)
- the test files listed under WRITE PATHS above, plus `tests/ops/autonomy/test_auditor_authored_gate.py` (new)

Not touched: `local_execution_gate.py` and `command_parse.py` (b1), `stack_safe_merge.py` (b2), `audit_verdict.py` and `cto_campaign.py` (b5). They are read and imported only.

### Tests (added to TESTS)

- a builder `Edit`/`Write` of an auditor-trailer test file ⇒ deny; a byte-identical `Write` ⇒ allow
- a builder `Bash` `sed -i …`, `cp x <path>` or `echo > <path>` ⇒ deny; `pytest <path>` and `cat <path>` ⇒ allow
- the header marker alone ⇒ protected
- the registered auditor edits the same file ⇒ allow; an auditor `Edit` of `ops/x.py` ⇒ deny
- an unreadable role record ⇒ treated as not-auditor ⇒ deny
- git failing inside a repository ⇒ deny
- a non-test path ⇒ unchanged
