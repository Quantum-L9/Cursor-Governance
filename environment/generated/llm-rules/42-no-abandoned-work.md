---
description: Committed work must be pushed, an identified bug must be fixed, and a pre-existing error is in scope the moment it is identified; recorded with ops/autonomy/session_debt.py (CLI; not installed as a Claude Stop --class gate).
---

# No abandoned work

Three operator rules (2026-08-27). Each was already true in spirit and each
failed in practice, because narrating a blocker in chat *feels* like
discharging it.

1. **If you commit, you must push.** A local commit is not a deliverable.
2. **If a bug exists, you must fix it.** Reporting it and asking is not fixing.
3. **A pre-existing error is in scope the moment it is identified.** "Not mine",
   "pre-existing on main", and "out of scope for this branch" are not exits.

## Mechanism

`ops/autonomy/session_debt.py` remains the ledger and CLI (`check` exits 2
when anything is open). It is not installed as a Claude `Stop` `--class gate`.
Invoke it manually; a session can end while foreign unpushed work remains.

| Debt | Source | Cleared by |
|---|---|---|
| `publish` | detected from git, never declared | pushing |
| `finding` | declared by whoever observed it | `close --evidence`, or `defer --reason` |

```bash
python3 ops/autonomy/session_debt.py status          # what is open
python3 ops/autonomy/session_debt.py check           # exit 2 when anything is
python3 ops/autonomy/session_debt.py record <id> --detail "..."
python3 ops/autonomy/session_debt.py close  <id> --evidence "..."
python3 ops/autonomy/session_debt.py defer  <id> --reason "..."
python3 ops/autonomy/session_debt.py friction <id> --detail "..." [--workaround "..."]
python3 ops/autonomy/session_debt.py handoff --pr <n> --objective "..." --status "..." [--next "..."]
```

`handoff` generates both post-publish handoffs the Stop hook asks for, so
neither is written by hand: `.l9/memory/handoff.json` carries only what is
still to be done (unpushed branches and open findings as `not_completed`,
deferrals as `blocked` and `human_actions`, `--next` steps), and
`.l9/memory/governance-handoff.json` carries only environment friction and its
workarounds. `handoff` reads the workspace it is named with (`--workspace`),
whatever its origin, so a consumer repository's unpushed branches and open
findings reach `handoff.json` (G08, #1211); other non-governance repositories
are not read, and environment friction is read only from Cursor-Governance
workspaces and the governance friction root. Finished, pushed or uncommitted
state is omitted. Each file passes its own contract before it is written.
`friction` records something in the environment that got in the way: it lands
in a Cursor-Governance ledger whatever repository the session worked in, never
blocks a turn, and is cleared by `close` once governance fixes it.

`defer` is deliberately weaker than `close`. It records that the thing is *not*
fixed and keeps it open, so the next session inherits it instead of
rediscovering it. That is what stops rule 3 from decaying back into "someone
else's problem".

**A deferral discharges the TURN; only a human closes the ITEM.** The two are
different questions and were once conflated: `deferred` counted as blocking, so
a session that had pushed everything and reasoned every finding still could not
end, and no action available to an agent could change that — the exact
unclearable gate the Satisfiability section below calls worse than none. The
item stays on the ledger and is reported on every `check` and `status` until a
human closes it; what it stops doing is blocking. `open` is the only blocking
state, deliberately: were `record` alone enough to end a turn, declaring a
finding would become the abandonment this rule exists to prevent.

## MUST

- Push a feature branch you committed on, via `PR_REMEDIATE=0 l9 pr`, before
  the turn ends.
- Record a defect you identify — yours or inherited — the moment you identify
  it, then fix it or defer it with a reason that survives you.
- Treat a failing validator as a finding, including one that fails identically
  on `main`.

- A master CTO (one that launched other CTOs) authors no commits of its own.
  Anything it must keep goes through its own `PR_REMEDIATE=0 make pr`, like
  every other session's work; it never hand-commits onto a lane branch.

## MUST NOT

- End a turn with committed, unpushed work and an explanation instead.
- Ask permission to fix a bug that is already in the tree you are working.
- Close a finding without evidence, or use `defer` to mean "done".
- Weaken a gate to clear debt. Publication still runs the sanctioned path
  (`48-make-pr-remediation`), merge authority is untouched
  (`88-l4-local-autonomy`), and destruction still answers
  `54-context-sensitive-git-guardrails`.

## Not a licence

This rule creates an obligation to finish, never new authority. It does not
authorize merge, force-push, admin-merge, or a publish route other than
`make pr` / `l9 pr`. When finishing requires authority the session does not
have, `defer` with the blocker named is the correct discharge — the item stays
open and visible rather than dissolving into chat.

## Satisfiability

A gate that cannot be cleared is worse than no gate: it teaches bypassing. The
publish check therefore consults the remote when local refs cannot prove
publication — a cloud clone's single-branch refspec means
`refs/remotes/origin/<feature>` never exists however many times the branch is
pushed. An unreachable remote leaves the debt standing but marks it unverified:
fail closed on the decision, honest about the evidence.

The same principle governs deferral. A turn carrying only deferred items is
dischargeable, because a gate an agent cannot clear by any correct action
teaches bypassing rather than finishing. Deferred items are still printed at
every check, so the cost of leaving one is visibility, not silence.

Suite: `tests/ops/autonomy/test_session_debt.py`.

<!-- generated-from: rules/42-no-abandoned-work.mdc; do-not-edit -->
