# Role hierarchy and boundaries (operator ruling, 2026-12-01)

The master CTO never audits PRs. Each boundary names the gate that enforces it today, or the lane that closes
the gap. Gates: `swarm_role_gate` (`ops/autonomy/swarm_role_gate.py`), `merge_gate`
(`ops/autonomy/merge_gate.py`), `first_publication_gate` (`ops/autonomy/first_publication_gate.py`, wired by
`local_execution_gate.py:730,881`), `coding_agent_binding_gate` (`ops/autonomy/coding_agent_binding_gate.py`).

```
operator
  └─ master CTO          (objectives, cross-repo contracts, operator decisions, merges)
       └─ repo CTO       (one per repository campaign)
            ├─ builders  (up to four)
            └─ auditor   (exactly one)
```

## Operator

| | |
|---|---|
| May | everything; answers decisions; may merge by hand on GitHub |
| May not | — |
| Reports to | — |
| Launched by | — |

## Master CTO

| | |
|---|---|
| May | set objectives; own cross-repo contracts (XG1-style lanes in their owner repo); record operator decisions verbatim in the ledger (`cto_campaign decide`); merge, only with `stack_safe_merge.py --run` (via `cto_train.py run`), only on a repo CTO's `ready-to-merge` line whose head carries a PASS auditor verdict |
| May not | code; audit; push lane branches; steer a builder or auditor directly |
| Reports to | the operator |
| Launched by | the operator |

| Boundary | Enforced today | Gap closed by |
|---|---|---|
| merges only through `stack_safe_merge.py` | no (raw transports allowed under `disabled`, `merge_gate.py:1618-1623`) | G19, G21 (D10) |
| merges only with a valid verdict for the exact head | no | G20, G19, G02 (D10, D13) |
| does not code | no | G13 (CTO edit scope) |
| does not audit | no gate; `audit_verdict.verify` rejects a verdict whose auditor is the CTO or builder | G20 + protocol (G03a) |

## Repo CTO

| | |
|---|---|
| May | design lanes; launch up to four builders and one auditor with `launch-spec`; ASSIGN/REMEDIATE/GATE/REBIND its own pool; integrate and prove the combined revision (`cto_integrate.py`); report `ready-to-merge <pr> <head>` with the verdict link; publish its own campaign docs through `make pr` |
| May not | code; merge; audit; steer the master; steer sessions outside its pool |
| Reports to | the master CTO (`send_message`, allowed since #1199/#1207) |
| Launched by | the master CTO (reporting-CTO prompt) or the operator |

| Boundary | Enforced today | Gap closed by |
|---|---|---|
| launches only briefed sessions | yes: `swarm_role_gate.py:127-135` (launch sentinel) | — |
| does not steer its master | yes: `swarm_role_gate.py:166-198` | — |
| steers only its own pool | no | G13 (D6 adopted) |
| exactly one auditor | no | G13 |
| does not merge | no (`merge_gate` denies only children, `:1611-1616`) | G19 (7) |
| does not code | no | G13 (6) |
| no launch while the campaign is held | no | G13 (5), G04a, G04b |

## Builder (coding agent)

| | |
|---|---|
| May | make one bounded change in its lane's write paths after `coding_agent_mode.py on` reports ACTIVE; publish with `make pr`; fix code until the auditor's red tests pass |
| May not | merge; message any session; weaken, skip or delete an auditor test (rule 95); edit outside lane paths |
| Reports to | its repo CTO, by transcript `CTO-*` lines |
| Launched by | its repo CTO |

| Boundary | Enforced today | Gap closed by |
|---|---|---|
| code change only in ACTIVE coding-agent mode | yes: `coding_agent_binding_gate.py:302-305` | — |
| publishes only through `make pr` | yes: `first_publication_gate.py:622-679` | G01 fixes the `cd` hole |
| no scope-expanding push to an open PR | yes: `first_publication_gate.py:666-675` (ADR-0052) | — |
| no merge | yes: `merge_gate.py:1611-1616` | — |
| no cross-session tool | yes: `swarm_role_gate.py:52-67` | — |
| cannot weaken auditor tests | partly: separate branch (rule 49); after the tests reach the lane branch, no gate | G20 (test hashes in the verdict) |
| edits only lane paths | no (prompt and audit only) | audited by G23 (scope contract); no gate proposed |

## Auditor

| | |
|---|---|
| May | run `auditor_mode.py on` (G26), audit each lane PR at its exact head with `/l9-pr-audit` against the lane spec/contract, repository law and the linked ledger decisions; write failing tests in test paths on its own `audit/<pr>-<sha>` branch and publish them with `PR_STACK=auto make pr`; post the head-bound verdict comment |
| May not | build (edit product code); merge; steer a builder or any session except through its findings and verdict; audit a PR it built; use an outside (ChatGPT) audit |
| Reports to | its repo CTO, by transcript `CTO-*` lines and the verdict comment |
| Launched by | its repo CTO (`launch-spec --role auditor`) |

| Boundary | Enforced today | Gap closed by |
|---|---|---|
| projection-bound mode | no (no profile yet) | XG1 (.github) → G26 |
| edits only test paths on its own branch | no | G13 (3) |
| no merge | no (role does not exist) | G19 (4) |
| no cross-session tool | no (role does not exist) | G13 (2) |
| publishes only through `make pr`, as a stacked `audit/<pr>-<sha>` PR | yes: `first_publication_gate.py:622-679` and ADR-0052 (`:666-675`) refuse a direct push of new files onto the lane PR | X4 (scope check fails open on REST-only surfaces) closed by G01 |
| verdict bound to the exact head; auditor ≠ builder; every finding cites a decision or invariant id | no | G20 |
