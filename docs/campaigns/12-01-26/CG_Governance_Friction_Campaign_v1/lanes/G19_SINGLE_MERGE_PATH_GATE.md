# Lane G19: `merge_gate.py`: `stack_safe_merge.py` is the only merge path; audit verdict and per-repo merge policy enforced

## MANIFEST

- Campaign `CG-GOV-FRICTION-2026-12-01-v1`, lane `G19` (SINGLE_MERGE_PATH_GATE), priority P1-HIGH, wave 2.
- Write: `Quantum-L9/Cursor-Governance` only, only the paths under WRITE PATHS. Base: fetched `origin/main`
  (design base `9d8be07b`; recheck at bootstrap).
- Read-only: everything else, including `Quantum-L9/.github`.
- Items: operator merge-tool ruling (law-level); approved addition 1; audit verdict gate; X3; D1 message text.
- Dependencies: G20 (verdict verifier).

## OBJECTIVE

Under the shipped `enforcement: disabled`, `merge_gate` allows raw `gh pr merge`, REST `PUT …/merge` (including curl) and MCP merge tools; only the never-waive set is denied. So `stack_safe_merge.py` is the recommended tool, not the only one. No per-repository merge policy exists, no audit verdict is checked, and the gate matches merge text inside a read-only search command (X3).

Operator instruction (verbatim): "Merge tool should be safe merge Py script. Same used by all. Pr remediation calls it. Wire that as the merge tool remove whatever's there now." The master CTO's directive sets the standard: the only merge path, ever, exactly as `make pr` is the only push path.

## EVIDENCE (rev1 citations verified 2026-11-30 at `23e69af7`; rev2 citations 2026-12-01 at `9d8be07b`. Between the two only `AGENTS.md` (append), `governance/cto-mode/MODE.yaml` (#1207), `tests/ops/autonomy/test_cto_reports_to_master.py`, `environment/program-execution/scripts/run_campaign.py` and brief folders changed; recheck MODE.yaml line numbers at bootstrap)

- `ops/autonomy/merge_gate.py:1592-1684` `evaluate`: child deny `:1611-1616`, then the `disabled` short-circuit `:1618-1623` (never-waive only).
- Transport recognisers: CLI `:178,313-314,327-331`; REST and curl `:183,188,317-357,1666-1672`; MCP `:124-129,1416-1417,1679-1682`; auto-merge `:130,176,1403-1413,1654-1655,1675-1676`; the tool `:1430,1449-1497,1650-1653`.
- Push-path precedent to mirror: `ops/autonomy/first_publication_gate.py:622-679` (`_deny` at `:441`, human-only override `:79-95`), wired at `ops/autonomy/local_execution_gate.py:730,881`.
- `ops/config/merge-authority.json` is global (`ops/autonomy/merge_authority_switch.py:24-46`); no per-repo field; env override `L9_MERGE_AUTHORITY_MODE` (`:27,32-34`).
- X3: `merge_gate._is_merge_attempt` (`:1420-1433`, regex at `:1427`) matched `rg 'gh pr merge'` in a read-only search by a research subagent of this design session and denied it as a swarm-child merge (2026-12-01).
- Message string `:204-209` ("the CTO integrates and the operator approves merges").

## PROPOSED FIX (one bounded change)

(1) Before the `disabled` short-circuit, deny every merge transport (CLI, REST/curl, MCP merge, auto-merge enablement, merge-queue enqueue outside the tool) whose command is not a `stack_safe_merge.py` invocation, in both modes, with a deny text that names the tool; human-only breakglass `L9_MERGE_PATH_OVERRIDE=<reason>` mirrors `L9_PUBLISH_PATH_OVERRIDE`. (2) New `ops/config/merge-policy.json` (`l9.merge-policy.v1`) + loader `ops/autonomy/merge_policy.py`: per repository `{no_session_merge: bool, audit_required: bool}`; unknown repo ⇒ defaults; unreadable file ⇒ deny (fail closed). (3) Where `audit_required`, the `stack_safe_merge.py` invocation is allowed only with a valid G20 verdict for repo+PR+`--head-sha`. (4) Deny merges by the auditor role like a swarm child. (5) X3: judge parsed argv segments only; a merge phrase inside a quoted argument of `rg`/`grep`/`git log --grep` is not a merge. (6) Message string at `:204-209` states the D1 model. (7) Hierarchy: a session registered as a reporting (repo) CTO is denied every merge, like a child; only a master CTO (a `cto` record with no `cto_session`) or a human merges.

## WRITE PATHS

- `ops/autonomy/merge_gate.py`
- `ops/autonomy/merge_policy.py` (new)
- `ops/config/merge-policy.json` (new)
- `tests/ops/autonomy/test_merge_gate.py`
- `tests/ops/autonomy/test_merge_gate_rest_verb.py`
- `tests/ops/autonomy/test_merge_gate_swarm_child.py`
- `tests/ops/autonomy/test_merge_single_path.py` (new)
- `tests/ops/autonomy/test_merge_policy.py` (new)

## TESTS

- `gh pr merge`, REST PUT, curl PUT, MCP `merge_pull_request`, `enable_pr_auto_merge` ⇒ deny in `disabled` and `strict`
- `stack_safe_merge.py --repo … --pr … --head-sha … --run` ⇒ allow (subject to policy and verdict)
- `rg 'gh pr merge' ops/` ⇒ not a merge attempt
- policy `audit_required` + no verdict / stale verdict / FAIL ⇒ deny; valid PASS ⇒ allow
- unreadable merge-policy.json ⇒ deny
- never-waive set still denied first
- reporting CTO `stack_safe_merge.py --run` ⇒ deny; master ⇒ allow (subject to verdict)

## DECISION

D10: the law-level single path and the verdict requirement change merge authority; the operator approves the CANONICAL_LAW amendment (G21). Part (5) needs none.

## NON-GOALS

- No gate, test or merge-authority weakening. A finding that would loosen what a session may do is a
  CTO-QUESTION, not a fix.
- No edit outside WRITE PATHS. No protected root file except as listed, and then append-only.
- Never run `ops/scripts/tests` as a directory; run the named test files.

## DONE

- Targeted tests above pass; `PR_REMEDIATE=0 make pr` green; one PR; `CTO-STATUS: ready-to-merge <pr> <head>`.
