# Scripts

**Path:** `skills/l9-pr-remediation/scripts` | **Tier:** discovered

## Purpose

Fail-closed, secret-safe CodeQL code-scanning alert snapshot fetcher (stdlib only).



## Components

### `DirectTransport`

HTTPS transport; bearer only when a token was bound in-process.

- File: `skills/l9-pr-remediation/scripts/semgrep_fetch.py` (L65–103)
- Methods: `authenticated`, `get`

### `DirectTransport`

HTTPS transport; bearer only when a token was already in the environment.

- File: `skills/l9-pr-remediation/scripts/sonar_fetch.py` (L68–103)
- Methods: `authenticated`, `get`

## Functions

- `def fetch_alerts(base_url, owner, repo, ref, state, token) -> dict`
- `def latest_analysis(base_url, owner, repo, ref, token) -> dict | None`
- `def main() -> int`
- `def detect_languages(repo) -> list[str]`
- `def python_gates(repo) -> list[dict]`
- `def node_gates(repo) -> list[dict]`
- `def count_suppressions(repo, languages) -> dict[str, int]`
- `def run_gates(repo, gates) -> list[dict]`
- `def main() -> int`
- `def main(argv) -> int`
- `def sonar_snapshot_binding_error(snapshot, pr) -> str | None` — Explain why a Sonar snapshot is not evidence for ``pr``; None when it binds.
- `def resolve_sonar_snapshot(cwd, fixture_dir, explicit) -> Path | None` — Attach Sonar whenever sonar-project.properties exists. --sonar stays optional.
- `def collect() -> dict[str, Any]`
- `def main(argv) -> int`
- `def main(argv) -> int`
- `def rest_only() -> bool` — True when this surface refuses GitHub GraphQL and REST routes must be used.
- `def strip_bot_suffix(login) -> str`
- `def reviewer_class(login) -> str`
- `def ledger_source() -> str` — Map an ingest event onto the remediation-plan source vocabulary.
- `def is_code_review_agent(login) -> bool`
- `def est(timestamp) -> str` — ``2026-12-18T15:04:05Z`` -> ``2026-12-18 10:04 AM EST``; unknown when unparseable. (`pr_live.py`)
- `def check(repo, pr, head) -> dict[str, Any]` — One observation of ``repo#pr``. Never raises; ``exit_code`` carries the verdict. (`pr_live.py`: 0 open, 3 merged or closed, 4 head moved, 5 unread)
- `def render(result) -> str` — One line a person can act on. (`pr_live.py`)
- `def stack_above(plan, from_pr) -> list[dict[str, Any]]` — PRs stacked on ``from_pr``, bottom to top, each with its parent number. (`stack_propagate.py`)
- `def load_proves(path) -> dict[int, list[list[str]]]` — ``{"<pr>": ["cmd ...", ["argv", ...]]}`` -> argv lists per PR. Raises ValueError. (`stack_propagate.py`)
- `def derive_suite(files, worktree) -> list[str]` — Test paths that own this PR's files: the skill's suite, and test files it touches. (`stack_propagate.py`)
- `def create_wired_worktree(repo_root, path, start) -> None` — Default worktree seam: ``ops/scripts/worktree_add_wired.sh`` from the governance root. (`stack_propagate.py`)
- `def prepare_layer(repo, pr, parent_sha) -> None` — Worktree, live check, merge, regenerate, File-Scope for one layer. Raises Stop. (`stack_propagate.py`)
- `def run_tests(layers, files_by_pr, proves) -> None` — Every layer's commands, layers in parallel; proves first, then the scoped suite. (`stack_propagate.py`)
- `def propagate(repo, from_pr) -> dict[str, Any]` — Run the whole propagation and return the receipt (also written to `.l9/pr/stack-propagate.json`). Never pushes. (`stack_propagate.py`)
- `def live_pr(repo, number) -> dict[str, Any]` — One REST read of a PR: state, head, live base ref. (`catch_up.py`)
- `def behind_by(repo, base, head) -> int` — Commits the base has that the head lacks (REST compare). (`catch_up.py`)
- `def update_branch(repo, number, head) -> tuple[str, str]` — update-branch pinned to ``head``; ``updated`` / ``conflicted`` / ``head_moved``. (`catch_up.py`)
- `def run(repo, fleet, dry_run, parent_wait) -> dict[str, Any]` — Catch every behind PR up, parents before children; the receipt (also written to `.l9/pr/catch-up.json`). Never merges a PR. (`catch_up.py`)
- `def base_merge_plan(commit_sha, live_head, commits, head_before) -> list[dict[str, Any]] | None` — The base / join merges above a cycle commit that Gate E may accept. (`protocol.py`)

## Exports

`count_suppressions`, `detect_languages`, `main`, `run_gates`

## Dependencies

`__future__`, `argparse`, `capability_bind`, `collections.abc`, `concurrent.futures`, `datetime`, `json`, `os`, `pathlib`, `pr_fleet`, `pr_live`, `protocol`, `re`, `safe_https`, `shlex`, `shutil`, `stack_safe_merge`, `subprocess`, `surface_trust`, `sync_generated_artifacts`, `sys`, `time`, `typing`, `urllib.error`, `urllib.parse`, `urllib.request`

<!-- l9-module-readme: generated-from-ast -->
