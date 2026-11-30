# Lane matrix, noncollision and merge order

Pool: **five coding agents**, reused. Fifteen lanes, all in `Quantum-L9/Cursor-Governance`, one writer per
lane, disjoint write paths. A slot that finishes takes the next ready lane by `CTO ASSIGN`.

| Lane | Priority | Wave | Change | Items | Exclusive write paths | Decision | Depends on |
|---|---|---|---|---|---|---|---|
| G01 | P1-HIGH | 1 | First-publication gate judges the `cd` target, not the session cwd | T7 | `ops/autonomy/first_publication_gate.py`<br>`tests/ops/autonomy/test_publish_path_gate.py` | none (tightens) | none |
| G02 | P1-HIGH | 1 | `stack_safe_merge.py` honours a declared stack parent | T18 | `ops/autonomy/stack_safe_merge.py`<br>`tests/ops/autonomy/test_stack_safe_merge.py` | none (strengthen-only; touches merge tooling, not merge authority) | none |
| G03 | P1-HIGH | 2 | One merge model and the missing protocol clauses in MODE.yaml and lcto.md | T1 (D1), T8, F5, T2 (status vocabulary), T3 (doc option), T15 (open PRs before answering), S13, S32, S46, S54, S56, S57 | `governance/cto-mode/MODE.yaml`<br>`commands/lcto.md`<br>`governance/cto-mode/ownership.yaml`<br>`ops/autonomy/merge_gate.py`<br>`tests/ops/autonomy/test_cto_mode.py`<br>`tests/ops/autonomy/test_swarm_role_gate_launch.py` | D1 (merge model) blocks part (a) only; parts (b)-(h) need none | after in-flight lane H (T17, edits MODE.yaml) and after G04, G05 merge (documents their commands) |
| G04 | P2-MEDIUM | 1 | `cto_campaign.py close`, notices in `tick`, open PRs on the base, transcript digest | F6, S41, F7, T15 (open PRs, close-out), S39, T3 (digest), S43, S38 (D3) | `ops/autonomy/cto_campaign.py`<br>`ops/autonomy/cto_claims.py`<br>`governance/cto-mode/schemas/campaign.schema.json`<br>`tests/ops/autonomy/test_cto_campaign.py`<br>`tests/ops/autonomy/test_cto_claims.py` | D3 for the `design_first` field only | none |
| G05 | P2-MEDIUM | 1 | Integration covers every open PR on the base; the train proves byte identity | S40, T15 (integration), S33 | `ops/autonomy/cto_integrate.py`<br>`ops/autonomy/cto_train.py`<br>`tests/ops/autonomy/test_cto_integrate.py`<br>`tests/ops/autonomy/test_cto_train.py` | none | none |
| G06 | P2-MEDIUM | 1 | Overlap gate reports dormant and behind owners (report-only) | T4, S4 | `ops/scripts/pr_overlap_check.py`<br>`ops/scripts/tests/test_pr_overlap_check.py`<br>`tests/ops/scripts/test_pr_gate_overlap_routing.py` | none (report-only) | none |
| G07 | P2-MEDIUM | 1 | Foreground venv repair and Python-minor guard in `session_deps_cloud.sh` | B1, B6 (venv), T10, B3 (warning) | `environment/agents/adapters/claude-code/hooks/session_deps_cloud.sh`<br>`tests/environment/adapters/test_session_deps_cloud.py` | none | none |
| G08 | P2-MEDIUM | 1 | `session_debt.py handoff` reads the named consumer workspace | C9 | `ops/autonomy/session_debt.py`<br>`tests/ops/autonomy/test_session_debt.py` | none (widens a report, not a permission) | none |
| G09 | P2-MEDIUM | 1 | Facade guard compares with Core; `ops/scripts/tests` joins the fast list | F1 (guard), F3 | `tests/ops/scripts/test_makefile_capability_graph.py`<br>`Repo.mk` | none | none |
| G10 | P3-LOW | 2 | Dated degraded-mode rows for host and environment friction | B1, B2, B6, C5, T2, T10, T12, S16, S25, S34, S36, S59 | `docs/DEGRADED_MODE_CONTRACT.md` | none for the rows | after G07 (names its command) |
| G11 | P3-LOW | 2 | Rule lines for separate release and publish calls, full-suite NOT RUN, consumer handoff | T5/C3, T11, C9 (doc), S6 | `rules/88-l4-local-autonomy.mdc`<br>`rules/48-make-pr-remediation.mdc`<br>`rules/42-no-abandoned-work.mdc`<br>`environment/generated/llm-rules/**`<br>`RULES-MANIFEST.*` | none | after G08 |
| G12 | P3-LOW | 1 | Route Core-owned Semgrep findings upstream in `ci_triage.py` | T14 (CG side), S11 | `ops/autonomy/ci_triage.py`<br>`tests/ops/autonomy/test_ci_triage.py` | none | none |
| G13 | P3-LOW | 3 | `swarm_role_gate` checks that a steered session is in the CTO's own pool | T9 (D6); landing lane for D2 and D9 if approved | `ops/autonomy/swarm_role_gate.py`<br>`ops/autonomy/session_role.py`<br>`environment/agents/adapters/claude-code/hooks/`<br>`environment/agents/adapters/claude-code/settings.template.json`<br>`tests/ops/autonomy/test_swarm_role_gate_pool.py`<br>`tests/ops/autonomy/test_session_role.py` | D6 (new restriction; operator sign-off) | D6 |
| G14 | P3-LOW | 1 | Branch hygiene catches squash merges; self-check runs the claude-code adapter tests | C1, S5 (D4 for scheduled deletion), S67 | `.github/workflows/branch-hygiene.yml`<br>`.github/workflows/governance-self-check.yml`<br>`tests/github_workflows/` | D4 for scheduled deletion only; the detection change and self-check addition need none | none |
| G15 | P3-LOW | 3 | Settle and state the `semgrep-l9` lane in `make pr` | B5 (D8) | `ops/scripts/run_pr_gate.sh`<br>`ops/ci_parity/tools.yaml`<br>`AGENTS.md`<br>`tests/ops/ci_parity/` | D8 (option b loosens what `make pr` blocks) | D8 |

## Noncollision

- No two lanes share a write path. Pairs that touch neighbouring files:
  - G02 edits `stack_safe_merge.py`; G03 edits only the message string in `merge_gate.py:204-209`. G02 does not edit `merge_gate.py`.
  - G03 owns `MODE.yaml`, `commands/lcto.md`, `ownership.yaml`. G04 and G05 do **not** edit `MODE.yaml`; G03
    documents their new commands after they merge.
  - G03 owns `tests/ops/autonomy/test_swarm_role_gate_launch.py`; G13 puts its tests in a new
    `test_swarm_role_gate_pool.py`.
  - G07 owns `session_deps_cloud.sh`; G13 owns `settings.template.json`. G10 owns only `docs/DEGRADED_MODE_CONTRACT.md`.
  - G11 owns `rules/*.mdc` and the regenerated projections. No other lane edits a rule.
  - G15 is the only lane that may append to `AGENTS.md`. G09 is the only lane that edits `Repo.mk` (list append).
- In-flight gov-cto-01 lanes H (`MODE.yaml`, T17), I (#1193) and J (archived skill) are not in this pool. G03
  starts its `MODE.yaml` edit only after H merges, or merges H's result into its branch.

## Merge order

1. Wave 1, any order (independent): G01, G02, G06, G08, G12, G07, G09, G04, G05, G14 (detection and self-check part).
2. Wave 2: G10 after G07; G11 after G08; G03 after H, G04 and G05 (part (a) after D1).
3. Wave 3, decision-gated: G13 after D6; G15 after D8; G14 scheduled deletion after D4.

Each lane publishes one PR against `main` (`make pr`, not stacked). A dependent lane merges `origin/main` into
its branch after its predecessor lands (never rebase or force-push).

## Pool sizing

Ten wave-1 lanes are small (one module plus its test). Five slots clear wave 1 in two rounds; waves 2 and 3
reuse the same slots. More slots would not shorten the critical path, which runs H → G04/G05 → G03.
