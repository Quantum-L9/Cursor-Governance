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
