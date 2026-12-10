# PE-COMPILER — W1 PEC reliability: base_ref agreement and compiler findings

Brief-SHA256: 8846f6e527a8 (prefix; the full sha is in the CTO's pool record)

- Campaign: FACTORY-RELIABILITY-01
- CTO session: session_0144YsRzwidan5yND3hXgRHp
- Repository: Quantum-L9/Cursor-Governance (write)
- Sources: CG #1710 `docs/campaigns/handoffs/2026-12-08/master-cto-handoff.md`
  (branch `master-cto/handoffs-1709`), "PE defects" item 1 and "PEC finding (f)";
  CG #1711 (SCE-REL compiler handoff, branch `agent/cto-compiler/sce-rel-handoff`).
- Out of scope: the verify/publish binding (lane PE-HARDEN), and
  `environment/program-execution/scripts/compile_campaign_source.py` (open PR #1719
  owns it).

## Spec

Fix these in the existing PE campaign compiler and pec-fill code:

1. **base_ref agreement.** `targets[].base_ref` has one spelling and one meaning,
   validated on both sides: `campaign_input` intake (through `campaign_stack`) and
   the `compile_campaign_source` schema.
2. **Compiler findings.**
   - (a) Bulleted write paths compiled as `read_only`.
   - (b) Validations capped at 6, padded or truncated.
   - (c) `_PATH_RE` and `lstrip("./")` mangle root dotfiles (`.github/…`, `.gitignore`).
   - (d) The lane-spec template has drifted.
   - (e) A continuation lane that overlaps its own PR's footprint is treated as a collision.
   - (f) The pec-fill queue-exit refill ignores operator HALT.

## Acceptance

- One failing-first test per finding (base_ref, a–f), each green after the fix.
- A test proves pec-fill launches nothing while HALT is set, including on queue exit.
- A test proves `.github/x.yml` and `.gitignore` write paths survive compilation unchanged.
- A test proves more than 6 validations compile without padding or truncation.

## Root causes and decisions (lane-local)

| Finding | Root cause | Fix | Test |
|---|---|---|---|
| base_ref | `campaign_stack.declared_stack` stripped, lower-cased and `str()`-ed the value, so `" pull/12/head"`, `ABCDEF1` and a YAML integer `1234567` passed intake but failed the schema. The schema's `$` let `"pull/12/head\n"` through. | The schema pattern is the one grammar and ends `(?!\n)$`, which works in both Python `re` and ECMA. `campaign_stack.base_ref_pattern()` reads it, and the raw value is validated verbatim. | `scripts/tests/test_base_ref_agreement.py` |
| (a) | A bullet that is only a path has no normative signal, so its `file_seam` was informational. It never joined the section's task, the task had no paths, and the task compiled as an inspection. | A list-item file seam joins the task of its own section, and only where that section already has work. | `test_bulleted_write_paths_compile_as_a_writing_task` |
| (b) | `_resolve_validation` appended repository-native commands after the source's commands, then cut the list to `[:6]`. | Native commands are a fallback used only when the source states none. Nothing is truncated. | `test_more_than_six_validations_compile_without_truncation`, `test_source_validations_are_not_padded_with_repository_native_commands` |
| (c) | `lstrip("./")` strips characters, not a prefix, and `_PATH_RE` needs a directory. | `clean_path()` removes leading `./` segments only. `extract_paths()` adds code-quoted root dotfiles; bare prose such as `e.g.` or `.NET` is not a path. | `test_dotfile_write_paths_survive_compilation_unchanged` and two unit tables |
| (d) | The campaign-source v2 template, which PEC lane specs are written from, never showed `targets[].base_ref`, so authors guessed spellings that intake or compile refused. | The template shows both accepted spellings as comments and is not itself stacked. The README names the rule. A guard test keeps the template valid against the schema and intake. | `scripts/tests/test_campaign_source_template_currency.py` |
| (e) | `pec_fill.compute` checked every open PR, including the one the continuation lane continues. | Optional lane field `own_pr: "<owner>/<repo>#<n>"`, which must name a PR of the queue's repository. That single PR is skipped; every other open PR still serializes the lane. | `test_a_continuation_lane_*`, `test_own_pr_must_name_*` |
| (f) | `fill()`, which the queue-exit hook calls, never read a halt. | `halt_reason()` checks `L9_PEC_HALT`, then a `HALT` file beside the queue, then the queue's `halt` field. A halted fill still records the exit and any lost runner, launches nothing, emits no IDLE_CAPACITY, and prints `PEC-HALTED`. | `test_a_halt_holds_on_queue_exit_and_still_records_the_exit` and five more |
| CONFIG (CTO ANSWER M-FR01-003; SCE-REL friction #2, #1711) | `make_launcher` built the runner argv without `CONFIG=`, so a lane whose target needs a non-default `pec-container.yaml` ran under the default one. | Optional `config` on a lane, falling back to the queue's `config`, is forwarded as `CONFIG=<path>` (the `pec-container` target already takes it). Both are validated as non-empty paths. | `test_the_launcher_forwards_a_lanes_config` and five more |

Finding (d) was asked as a CTO-QUESTION and got no answer before publication. The
resolution above is the recorded default.

## FR-M7 addendum (CTO ANSWER FR-M7, master M-FR01-010)

Added to this lane after PR #1730 and published as a PR stacked on it. FR-M7 also
directs that no PEC run starts for any target until W1 is qualified.

| Finding | Root cause | Fix | Test |
|---|---|---|---|
| pe-pec-fill-overlap-open-pr | `fill()` and `observe()` turned a queue that names no `repo` into `{}` open PRs, so every lane looked disjoint from every open PR. A renamed file was listed only under its new name. | No repo now means the open-PR paths are unknown, so each lane waits and the reason is named. A rename also counts its `previous_filename`. The velocity fixture now names its repo and stubs the GitHub read that it never made before. | `test_a_queue_without_a_repo_*`, `test_observe_without_a_repo_*`, `test_a_renamed_files_old_path_*` |
| pe-markdown-no-generators | No markdown form existed for generators. Plan todos dropped them, and `build_source` built tasks from a fixed field list. | Frontmatter `generators` attach to every task that writes paths. A todo's own `generators` win. `build_source` copies them. | `scripts/tests/test_markdown_route_fidelity.py` |
| pe-markdown-route-budgets | Budgets were never parsed, and `build_source` emitted no `budgets`. | Frontmatter `budgets` become `program.budgets`, and a todo's `budgets` become that task's. | same file |
| pe-brief-verification-dropped | `## Verification` was never parsed. Its numbered lines could become tasks, and validation was synthesized from paths. | The section is split out before task extraction. Its commands (fenced lines, or a single-backtick bullet) become the validation of every task that declares none. A todo's `validation` list wins. | same file |
| compile_brief standalone import | Since the archive, `PE_ROOT` was `parents[3]`, which is `skills/`. | `parents[4]`, matching `compile_activation_files.py`. | `test_compile_brief_imports_on_its_own` |
| pe-generator-npm-update-notifier | The generator schema has no `env` field. | **Held: CTO-QUESTION.** The controller hunks this needs (`_run_declared_generator`, `run_generator`, `_generator_findings`) are being rewritten by open #1712 and #1691 (lanes PEC-GENERATORS-2/3). | none yet |

## Launch brief (verbatim, CTO DIRECTIVE W6)

The launch brief this lane received, copied verbatim. It lives here rather than in a
separate `PE-COMPILER.brief.md` because the ADR-0052 footprint gate refuses a new file
in #1741 and M-FR01-016 forbids a new PR.

````markdown
Brief-SHA256: 8846f6e527a8 (prefix; full sha in the CTO's pool record)

# PE-COMPILER — W1 PEC Reliability: base_ref agreement and compiler findings

## TASK

Fix in the existing PE campaign compiler and pec-fill code (ops/, Program Execution compiler and schema):
1. base_ref agreement between campaign_input and the compile schema (one spelling, one meaning, validated both sides).
2. Compiler findings: (a) bulleted write paths compiled as read_only; (b) validations capped at 6 and padded or truncated; (c) `_PATH_RE` / `lstrip("./")` mangling root dotfiles (e.g. `.github/…`, `.gitignore`); (d) the lane-spec template drift; (e) a continuation lane overlapping its own PR's footprint is treated as a collision; (f) the pec-fill queue-exit refill ignores operator HALT.
Source: CG #1710 docs/campaigns/handoffs/2026-12-08/master-cto-handoff.md (branch master-cto/handoffs-1709) "PE defects" and "PEC finding (f)", and CG #1711 (SCE-REL compiler handoff, branch agent/cto-compiler/sce-rel-handoff). Do not touch the verify/publish binding (lane PE-HARDEN owns it); if you need the same file, CTO-QUESTION.

## SPEC

Spec file: docs/campaigns/FACTORY-RELIABILITY-01/lanes/PE-COMPILER.md

- One failing-first test per finding (base_ref, a-f), each green after the fix.
- A test proves pec-fill launches nothing while HALT is set, including on queue exit.
- A test proves `.github/x.yml` and `.gitignore` write paths survive compilation unchanged.
- A test proves more than 6 validations compile without padding or truncation.

## RULES

- Campaign FACTORY-RELIABILITY-01; CTO session session_0144YsRzwidan5yND3hXgRHp. Bind /coding-agent mode first; no code change until ACTIVE. Report only with CTO-STATUS / CTO-QUESTION / CTO-BLOCKER lines.
- Repository set: Quantum-L9/Cursor-Governance (write); read-only access to other Quantum-L9 repos pre-authorized. Never push to Quantum-L9/.github. No C1, no deploys.
- Dedicated worktree (`ops/scripts/agent_worktree_start.sh`) from fetched origin/main, or the existing PR branch when remediating. Remediate existing PRs; never replace them.
- Advancing pushes only within an open PR's footprint; else a stacked PR (PR_STACK=auto). No force-push, rebase, admin-merge, hard reset.
- ADOPT-WITH-CAUTION: #1694, #1695, #1714-#1717 were pushed by another account 22:38Z-23:12Z; re-read a PR's live head before pushing to any PR whose head moved in the last 2 hours; if it moves again, stop and CTO-BLOCKER.
- Fix-first; failing test first; never weaken/skip/delete tests, extend security exceptions or route around a gate; report refusals verbatim (as CTO-STATUS friction lines when a gate judges text not effect).
- Vault-first (`capability_bind.py --check`); never print secrets; never ask for breakglass, typed approval or a token. GitHub REST only.
- Never merge. Green at live head → `CTO-STATUS: published <repo>#<n> <head>`. Idle with all PRs merged/closed → /end-session, 2 briefs, inventory, `CTO-STATUS: stood-down`.

## PUBLISH

Commit with explicit pathspecs; then two separate calls: `python3 ops/autonomy/l4_local.py authorize-release`, then `PR_REMEDIATE=0 make pr` (write `.l9/pr/pr-intent.json` first). The PR carries the lane spec with a `Brief-SHA256:` line.
````

## W1-3 addendum: compiler half of "converged without acceptance" (CTO ANSWER W1-3, CTO ASSIGN after M-FR01-046)

Witness: REL20-NOTES (#1711) converged 2/2 tasks while failing both spec acceptance criteria.

| Item | Root cause | Fix | Test |
|---|---|---|---|
| Unbound acceptance | Verify decides CONVERGED from command validations only, and an `inspection` yields no verdict. Compile carried acceptance as prose, bound to nothing. | New nested field `tasks[].acceptance[].validation_ids`; no existing field linked acceptance to validation, in the campaign source or the mission model. At campaign-source `schema_version` 2.1.0, compile refuses, closed, a criterion of a writing task that names no validation, names an unknown one, or names an inspection. The binding is carried into the Task Card (`task-cards.schema.json`). | `scripts/tests/test_acceptance_binding.py` (REL20-NOTES witness included) |
| Dropped criteria | With no validation declared, `normalize_task_validation` kept only `acceptance[0]`. | Every criterion is kept as an inspection. | `test_a_read_only_task_keeps_every_criterion` |
| Version gate | The digest-pinned `campaigns/bounded-replanning-v1` (2.0.0, `source_is_immutable`) and every copy of it, which two auditor tests compile, must still compile (CTO ASSIGN 1). | `schema_version` accepts `2.0.0` (legacy, not refused) and `2.1.0` (enforced). The authoring template moves to 2.1.0 and binds `AC-001` to `VAL-001`. The pinned source is untouched. `acceptance_gate_findings` names a legacy source's unbound criteria for any caller. | `test_the_pinned_legacy_campaign_is_untouched_and_passes_the_gate`, `test_the_same_unbound_source_is_refused_at_the_binding_version`, `test_an_unknown_schema_version_is_refused_by_the_schema` |
| Generators | The architecture compiler, the markdown route and `render_campaign_source` emit 2.0.0. | Unchanged, per CTO ASSIGN 2 (minimum the compiler change needs): with the gate they compile as before. Moving them to 2.1.0, binding only the criteria they derive from their own commands and refusing the rest, is the follow-up stacked child that ASSIGN 3 allows. | n/a |

Context7 checked: `/websites/json-schema_understanding-json-schema` (`minItems`, `uniqueItems`, `additionalProperties: false`).

### W1-3 remediation (CTO REMEDIATE #1803, auditor F1)

The compiler half did not connect to the verify half. PE-HARDEN #1782 (`pec/controller.py` `_acceptance_gate`) reads `acceptance_ids` on each lock validation entry, and its gate stays dormant when no entry of a task carries the field. This compiler bound only `acceptance[].validation_ids`, so with both merged no compiled campaign would reach `acceptance_bound`.

Fix: `_task_validations` now emits, on each compiled validation entry a criterion binds, `acceptance_ids`, the inverse of `validation_ids`, listed in criterion order. An entry no criterion names carries no key, so an unbound legacy source keeps the gate dormant. `task-cards.schema.json` admits `acceptance_ids` on validation items. The auditor's test (`a25071e0`, AUDITOR-SECTION) is applied unedited with `git am` and passes; `test_an_unbound_legacy_source_emits_no_acceptance_ids` covers the dormant case.

### W1-3 remediation 2 (CTO REMEDIATE #1803 re-audit; CTO RULING: #1803 changes, #1782 stays)

The binding reached the Task Cards but not the lock. `pec.blueprint.build_program_lock` carried each card's validations only as `verification_mechanisms` and under `source.validation`, with no `validation` key. #1782's `verify_attempt` reads `lock.tasks[].validation[].acceptance_ids`, and the declared-command coverage read in `verify_attempt` reads the same key, so both saw nothing. Fix: each lock task now carries `validation`, the card's validation ledger verbatim, including `acceptance_ids`. The lock schema leaves tasks open, so no schema change. The auditor's AUDITOR-SECTION-2 (`6245742d`) is applied unedited and passes. The controller template suite (327), PE `scripts/tests` (1,750), `peer_execution` (118) and conformance (80) all pass.
