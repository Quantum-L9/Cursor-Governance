# Validation recheck

Rechecked on 2026-12-12 against live SSOT `~/.cursor-governance` at
`7234be3168b9a90fb1c2ad332b20ca6fd43f21c6`.

## Source binding

- Skill version remains `5.12.0`.
- `skills/l9-pr-remediation` and `ops/autonomy/pr_fleet.py` are unchanged
  between `11c9b6a2cc6515ad3c5cb0db0313e6ba55abeb9a` and `7234be316`.
- The workspace `SKILL.md` differs from SSOT in the Diagnose failure line for
  a missing PR number.
- Unpublished `feat/nonblocking-agent-execution` carries skill version
  `5.13.0`. That version is not the live source for this pack.

## Native recheck

| ID    | Observed                                                                                                                     |
| ----- | ---------------------------------------------------------------------------------------------------------------------------- |
| F-002 | In-progress check with null conclusion becomes a finding whose message is the check name. State `pending` becomes a finding. |
| F-003 | Two findings on `x.py` line 1 collapse to one.                                                                               |
| F-004 | The same inline comment at indexes 1 and 2 becomes `inline-1` and `inline-2`.                                                |
| F-005 | A Sonar snapshot bound to pull request 7 is accepted for pull request 7 with no head SHA.                                    |
| F-007 | Schema check accepts any version that starts with `l9.pr-audit.remediation-handoff`.                                         |
| F-010 | Gate D accepts a declared `Passed` result with command `make precommit-repo` and exit code 0.                                |
| F-011 | Zero threads with `threads_replied` 0 fail equality because `0 or -1` is `-1`, and `batch_summary_posted` must be true.      |
| F-014 | The same PR number and head produce the same fingerprint when the base branch differs.                                       |
| F-017 | A missing or empty path returns `CODEBASE`.                                                                                  |

F-001, F-006, F-008, F-009, F-012, F-013, F-015, F-016, F-018, and F-019
were confirmed by reading the live functions and instructions named in
`Agent Instructions.md`.

## Advisory candidate

`PLAN_DOCUMENT.json` remains an advisory candidate. Its convergence status is
`blocked`. `planning-checks.txt` records native plan admission as not run.
This recheck does not admit that candidate and does not qualify a repaired
skill, because the repair has not been implemented.

## Pack status

The eleven probe behaviors are mapped in `Agent Instructions.md`. The original
probe source is not in this folder. Native tests must supply that coverage.
