#!/usr/bin/env python3
"""Contract tests for l9-pr-remediation 6.2.0. Stdlib only.

Structural and wiring checks: every link resolves, every deterministic owner
the pack names exists, the pre-v5 contradictions stay gone, and the pack never
re-acquires a campaign, admission-token, or lane-count dependency. Behavioral
coverage of the fleet planner lives in tests/ops/autonomy/test_pr_fleet.py.

Since 6.0.0 SKILL.md is a bootloader and runtime/MANIFEST.yaml is the load
contract: the manifest check proves every listed path resolves, every reference
is listed and the strict merge-authority reference is never always-loaded; the
merge-only check proves the pack names no merge route but stack_safe_merge.py
except to forbid it.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = Path(__file__).resolve().parents[3]
SKILL = (ROOT / "SKILL.md").read_text(encoding="utf-8")
REFS = {p.name: p.read_text(encoding="utf-8") for p in (ROOT / "references").glob("*.md")}
PACK = "\n".join([SKILL, *REFS.values()])
MANIFEST_PATH = ROOT / "runtime" / "MANIFEST.yaml"
MANIFEST_TEXT = MANIFEST_PATH.read_text(encoding="utf-8") if MANIFEST_PATH.is_file() else ""
#: Everything a run can load: the bootloader, every reference, the load contract.
LOADABLE = "\n".join([PACK, MANIFEST_TEXT])
STRICT_REF = "references/merge-authority-strict.md"

OWNERS = (
    "ops/autonomy/pr_fleet.py",
    "ops/autonomy/pr_board.py",
    "ops/autonomy/pr_watch.py",
    "ops/autonomy/stack_safe_merge.py",
    "ops/autonomy/merge_gate.py",
    "ops/autonomy/authorize_merge.py",
    "ops/autonomy/execution_profile.py",
    "ops/scripts/lib/gh_subscribe_pr.sh",
    "environment/agents/cursor-subagents/DELEGATION_CONTRACT.yaml",
    "environment/agents/cursor-subagents/schemas/cursor-subagent-result.schema.json",
    "environment/agents/cursor-subagents/result_bridge.py",
    "environment/agents/results/gateway.py",
    "environment/contracts/autonomy/MANIFEST.yaml",
    "skills/l9-issue-remediation/SKILL.md",
    "skills/l9-pr-audit/SKILL.md",
    "skills/l9-pr-audit/schemas/remediation-handoff.schema.json",
    "skills/l9-pr-audit/scripts/finding_threads.py",
    "skills/l9-pr-remediation/scripts/require_audit.py",
    "ops/hooks/graphiti-prefetch.sh",
    "ops/hooks/graphiti-session-end.sh",
    "tests/ops/autonomy/test_pr_fleet.py",
)

#: Pre-v5 text that re-introduced a contradiction or a dead dependency.
STALE = (
    "mint_admission",
    "L9_ADMISSION_TOKEN",
    "the public local gate **is** `pr-check`",
    "Raw `git push` when Makefile `pr` exists",
    "PUBLIC verbs recorded when a Makefile exists (`pr-check`",
    "every 15s (cap `max_wait_snapshots`)",
    "PR **not merged**",
    "gh run watch",
    "8 minutes",
    "HUMAN / CI_PIPELINE leftovers still stop that PR",
    "Only `CI_PIPELINE` / `HUMAN` / `ENVIRONMENT` blockers remain",
    "leave true human-decision threads open",
    "except open HUMAN decisions",
    "Lazy: only if configured **and** check failing",
    "require_digest.py --mode converge",
    "Digest first (mandatory)",
)


def _fail(msg: str) -> None:
    print(f"FAIL: {msg}", file=sys.stderr)
    raise SystemExit(1)


def _need(text: str, needle: str, where: str) -> None:
    if needle not in text:
        _fail(f"{where} missing required string: {needle!r}")


def _forbid(text: str, needle: str, where: str) -> None:
    if needle in text:
        _fail(f"{where} contains forbidden string: {needle!r}")


def test_frontmatter_and_map() -> None:
    _need(SKILL, "version: 6.2.0", "SKILL.md")
    _need(SKILL, "tier: exemplary", "SKILL.md")
    _need(SKILL, "disable-model-invocation: true", "SKILL.md")
    match = re.search(r"^description: (.+)$", SKILL, re.M)
    if match is None or not (150 <= len(match.group(1)) <= 500):
        _fail("SKILL.md description must be 150-500 characters")
    _need(match.group(1), "use when", "SKILL.md description")
    for name in (
        "run-contract.md",
        "fleet-waves.md",
        "diagnose-workflow.md",
        "remediation-plan.md",
        "finding-classifier.md",
        "fix-engine.md",
        "convergence-loop.md",
        "ownership-boundary.md",
        "merge-advise.md",
        "issue-handoff.md",
        "code-review-agents.md",
        "generated-heal.md",
        "review-replies.md",
        "signal-ingestion.md",
        "validation-gates.md",
        "sonarcloud-remediation.md",
        "codeql-remediation.md",
        "semgrep-remediation.md",
        "debt-remediation.md",
        "review-angles.md",
    ):
        if name not in REFS:
            _fail(f"references/{name} missing")
        _need(MANIFEST_TEXT, f"references/{name}", "runtime/MANIFEST.yaml")
    scripts = (
        "self_test.py",
        "reply_threads.py",
        "protocol.py",
        "ingest_signals.py",
        "validate_plan.py",
        "gate_receipt.py",
        "issue_handoff.py",
        "sonar_fetch.py",
        "codeql_fetch.py",
        "semgrep_fetch.py",
        "debt_audit.py",
        "pr_live.py",
        "stack_propagate.py",
    )
    for script in scripts:
        if not (ROOT / "scripts" / script).is_file():
            _fail(f"scripts/{script} missing")
    if not (ROOT / "agents" / "meta.yaml").is_file():
        _fail("agents/meta.yaml missing")
    if (ROOT / "scripts" / "fixtures").exists():
        _fail("scripts/fixtures is dead weight; fleet fixtures live in tests/ops/autonomy")


def test_links_resolve() -> None:
    for name, text in {"SKILL.md": SKILL, **REFS}.items():
        base = ROOT if name == "SKILL.md" else ROOT / "references"
        for target in re.findall(r"\]\(([^)#]+)\)", text):
            if target.startswith(("http://", "https://")):
                continue
            if not (base / target).exists():
                _fail(f"{name} links to a missing path: {target}")
    for name in REFS:
        if name == "review-angles.md":
            continue
        _need(REFS[name], "L9_META", f"references/{name}")


def test_owners_exist_and_are_named() -> None:
    for rel in OWNERS:
        if not (REPO / rel).exists():
            _fail(f"deterministic owner missing on disk: {rel}")
    for rel in (
        "ops/autonomy/pr_fleet.py",
        "ops/autonomy/pr_board.py",
        "ops/autonomy/stack_safe_merge.py",
        "ops/autonomy/authorize_merge.py",
        "ops/autonomy/execution_profile.py",
        "environment/agents/cursor-subagents/DELEGATION_CONTRACT.yaml",
        "environment/contracts/autonomy/MANIFEST.yaml",
    ):
        _need(LOADABLE, rel, "l9-pr-remediation pack")
    board = (REPO / "ops/autonomy/pr_board.py").read_text(encoding="utf-8")
    _need(board, "rules/branches", "pr_board.py")
    _need(board, "/protection", "pr_board.py")
    _forbid(board, "gh pr merge", "pr_board.py")
    fleet = (REPO / "ops/autonomy/pr_fleet.py").read_text(encoding="utf-8")
    for needle in (
        "claim_scopes_conflict",
        "execution_profile",
        "validate_result_against_assignment",
        "gateway.accept",
        "is_generated_path",
        "L9_PR_FLEET_PROBE_FILE",
    ):
        _need(fleet, needle, "pr_fleet.py")
    for needle in ("gh pr merge", "mint_admission", "program-execution", "leases.issue"):
        _forbid(fleet, needle, "pr_fleet.py")
    subscribe = (REPO / "ops/scripts/lib/gh_subscribe_pr.sh").read_text(encoding="utf-8")
    _need(subscribe, "updateSubscription", "gh_subscribe_pr.sh")
    _forbid(subscribe, "gh api -X PUT", "gh_subscribe_pr.sh")
    reply = (ROOT / "scripts" / "reply_threads.py").read_text(encoding="utf-8")
    reply_needles = (
        "GH_TIMEOUT_SEC = 30",
        "addPullRequestReviewThreadReply",
        "flush=True",
        "inspected",
    )
    for needle in reply_needles:
        _need(reply, needle, "reply_threads.py")
    sonar = (ROOT / "scripts" / "sonar_fetch.py").read_text(encoding="utf-8")
    _need(sonar, "SONAR_TOKEN", "sonar_fetch.py")
    _forbid(sonar, "require_trusted(", "sonar_fetch.py")
    for helper in (
        "sonar_fetch.py",
        "codeql_fetch.py",
        "semgrep_fetch.py",
        "debt_audit.py",
        "ingest_signals.py",
        "issue_handoff.py",
    ):
        _need((ROOT / "scripts" / helper).read_text(encoding="utf-8"), "_validated_output", helper)
    protocol = (ROOT / "scripts" / "protocol.py").read_text(encoding="utf-8")
    for needle in (
        "def edit_axis",
        "def reviewer_class",
        "def validate_plan",
        "def validate_gate",
        "HUMAN",
        "FALSE_POSITIVE",
    ):
        _need(protocol, needle, "protocol.py")
    _forbid(protocol, 'disposition = "fix"', "protocol.py")
    semgrep_fetch = (ROOT / "scripts" / "semgrep_fetch.py").read_text(encoding="utf-8")
    _need(semgrep_fetch, "SEMGREP_APP_TOKEN", "semgrep_fetch.py")
    _need(semgrep_fetch, "capability_bind", "semgrep_fetch.py")
    _forbid(semgrep_fetch, "require_trusted(", "semgrep_fetch.py")
    _forbid(semgrep_fetch, "urllib.request.urlopen", "semgrep_fetch.py")


def test_no_second_plane() -> None:
    for needle in STALE:
        _forbid(PACK, needle, "l9-pr-remediation pack")
    for name in ("SKILL.md", "remediation-plan.md"):
        text = SKILL if name == "SKILL.md" else REFS[name]
        _forbid(text, "pre-commit run --all-files", name)
    for needle in ("max_wait_snapshots", "poll_interval_seconds", "Max 4 total", "max 2 mutation"):
        _forbid(PACK, needle, "l9-pr-remediation pack (lane caps belong to execution_profile.py)")
    defaults = REFS["defaults-and-failures.md"]
    _need(defaults, "concurrency_caps_owner: ops/autonomy/pr_fleet.py skill_caps", "defaults")
    _forbid(PACK, "skill_subagent_cap: 10", "l9-pr-remediation pack")
    _need(defaults, "skill_caps_pass_through: true", "defaults-and-failures.md")
    _need(defaults, "ops/autonomy/execution_profile.py", "defaults-and-failures.md")
    _need(SKILL, "no campaign, no Program Execution", "SKILL.md")
    for word in ("surface_profile.yaml", "lease", "scheduler"):
        if word in SKILL.lower() and "environment/contracts/autonomy" not in SKILL:
            _fail(f"SKILL.md mentions {word!r} without pointing at the canonical owner")


def test_verbs_and_publish() -> None:
    laws = REFS["converge-laws.md"]
    _need(laws, "scripts/publish_cycle.py", "converge-laws.md")
    _need(laws, "PR_STACK=auto PR_REMEDIATE=0 make pr", "converge-laws.md")
    _need(laws, "File-Scope Invariant", "converge-laws.md")
    _need(REFS["run-contract.md"], "publish_cycle.py", "run-contract.md")
    _need(REFS["fix-engine.md"], "publish_cycle.py", "fix-engine.md")
    _need(REFS["merge-advise.md"], "make pr", "merge-advise.md")
    hot = REFS["hot-path.md"]
    _need(hot, "publish_cycle.py", "hot-path.md")
    _need(hot, "--push-receipt", "hot-path.md")
    _need(hot, "apply-bind --repo {owner}/{repo} --pr {n}", "hot-path.md")
    # The commit is publish_cycle.py and the push is make pr: no reference tells the
    # agent to stage, commit or push by hand, or to run precommit-repo before make pr.
    for name, text in REFS.items():
        for verb in ("git add <", "git commit -m", "`git push` the PR branch"):
            _forbid(text, verb, name)
        _forbid(text, "PR_BASE=origin/main make precommit-repo", name)
    defaults = REFS["defaults-and-failures.md"]
    _need(defaults, "require_precommit_all_files: false", "defaults-and-failures.md")
    _need(defaults, "forbid_no_verify: true", "defaults-and-failures.md")


def test_fleet_and_waves() -> None:
    hot, laws, defaults = (
        REFS["hot-path.md"],
        REFS["converge-laws.md"],
        REFS["defaults-and-failures.md"],
    )
    _need(hot, "pr_fleet.py plan --repo {owner}/{repo} --board --json", "hot-path.md")
    _need(defaults, "fleet_receipt: .l9/pr/fleet.json", "defaults-and-failures.md")
    _need(defaults, "replan_on: fingerprint_change", "defaults-and-failures.md")
    _need(defaults, "wave_launch: merge_now_plus_remediate", "defaults-and-failures.md")
    _need(defaults, "result_acceptance: pr_fleet.py accept", "defaults-and-failures.md")
    _need(laws, "in **one** message", "converge-laws.md")
    _need(laws, "one status read", "converge-laws.md")
    _need(laws, "owns the terminal result", "converge-laws.md")
    _need(laws, "One census per unchanged cohort", "converge-laws.md")
    _forbid(PACK, "15s snapshots", "l9-pr-remediation pack")
    _forbid(PACK, "polls every PR", "l9-pr-remediation pack")
    _need(laws, "Results are documents, not sentences", "converge-laws.md")
    _need(laws, "l9.cursor-subagent.result.v1", "converge-laws.md")
    _need(REFS["run-contract.md"], "P_fleet", "run-contract.md")
    _need(REFS["run-contract.md"], "pr_fleet.py plan", "run-contract.md")
    waves = REFS["fleet-waves.md"]
    for needle in (
        "claim_scopes_conflict",
        "pr_fleet.py assign",
        "pr_fleet.py accept",
        "ACCEPTED_INCOMPLETE",
        "REJECTED",
        "l9-pr-remediation",
        "l9-recon",
        "l9-watch",
        "pr_watch.py",
        "execution_profile.py",
        "`skill_caps` pass through",
        "merge_now",
    ):
        _need(waves, needle, "fleet-waves.md")
    _need(REFS["fix-engine.md"], "pr_fleet.py plan", "fix-engine.md")
    _need(REFS["convergence-loop.md"], "pr_fleet.py assign --kind watch", "convergence-loop.md")
    _need(REFS["issue-handoff.md"], "above_paygrade_handoff", "issue-handoff.md")
    _need(REFS["issue-handoff.md"], "not a sixth Cursor role", "issue-handoff.md")


def test_board_and_merge() -> None:
    for needle in (
        "board_authority: ops/autonomy/pr_board.py",
        "board_values: [merge, fix, wait, leftover]",
        "leftover_requires_declaration: true",
        # CANONICAL_LAW §6.2.24: done means every open PR green, conflict-free and
        # thread-clean, held only by merge authorization.
        "done_predicate: open_prs=0 or every open PR green, conflict-free, zero unresolved threads",
        "human_policy: decide_and_resolve",
        "threads_policy: resolve_every_thread",
        "new_pr_policy: conflict_only",
        "The board is computed, not judged",
        "ownership is not the board",
        "--human-decision",
        "--unfixable-check",
        "FIRST_MERGE_GATE",
        "MERGE_TRAIN",
        "REMEDIATE_ALL",
        "oldest_created_at_default: true",
        "stack_safe_merge.py --head-sha {head} --run",
        "never `gh pr update-branch`",
        "An agent's own Skill call is not merge authority for any PR",
        "is merge authority for its repository's open PRs (CANONICAL_LAW §6.2.15)",
        "Only the invoking (parent) agent transcribes",
        "MERGE_PENDING",
        "merge_on_converge: false",
        "merge_on_direct_invocation: true",
        "grant_issuer: parent_remediator",
        "merge_authority: human_github_record_or_operator_prompt_instruction",
        "operator_instruction_transcription: authorize_merge.py --operator-instruction",
        "self_issue_merge_grant: forbidden",
        "--head-sha {head} --run",
        "isResolved: false",
        "any author",
        "Paginate threads",
        "Never add `continue-on-error`",
        "Poll workers and watchers never merge",
        "Never finish with",
        "forbid_reinvoke_handoff: true",
    ):
        _need(PACK, needle, "l9-pr-remediation pack")
    # CANONICAL_LAW §6.2.12/§6.2.15: only the operator's typed invocation (or
    # another human record) authorizes, per PR and head; the skill never
    # self-issues the grant and never asks for a repository-wide one.
    for retired in (
        "is merge authorization for",
        "merge_on_converge: true",
        "authorize_merge.py --repo {owner}/{repo} --all-open",
    ):
        _forbid(PACK, retired, "l9-pr-remediation pack")
    _forbid(REFS["merge-advise.md"], "--all-open \\", "merge-advise.md")
    _need(REFS["merge-advise.md"], "MERGE_PENDING", "merge-advise.md")
    _need(SKILL, "**never** commit/push/merge", "SKILL.md")
    _forbid(REFS["diagnose-workflow.md"], "gh pr merge {number}", "diagnose-workflow.md")
    _need(REFS["diagnose-workflow.md"], "Diagnose never merges", "diagnose-workflow.md")
    _need(REFS["diagnose-workflow.md"], "require_audit.py", "diagnose-workflow.md")
    _need(REFS["diagnose-workflow.md"], "ingest_signals.py", "diagnose-workflow.md")
    _need(REFS["run-contract.md"], "ingest_signals.py", "run-contract.md")
    _need(REFS["code-review-agents.md"], "ingest_signals.py", "code-review-agents.md")
    _need(SKILL, "hold_merge", "SKILL.md")
    _need(SKILL, "graphiti-prefetch", "SKILL.md")
    _need(REFS["defaults-and-failures.md"], "max_mutation_lanes: 128", "defaults-and-failures.md")
    _need(SKILL, "require_audit.py", "SKILL.md")
    _need(LOADABLE, "skills/l9-pr-audit", "l9-pr-remediation pack")
    for needle in (
        "scripts/ingest_signals.py",
        "scripts/validate_plan.py",
        "scripts/gate_receipt.py",
        "scripts/issue_handoff.py",
        "scripts/protocol.py",
        "scripts/pr_live.py",
        "scripts/stack_propagate.py",
    ):
        _need(SKILL, needle, "SKILL.md")
    for needle in (
        "before every publish and before any test run of 2 minutes or more",
        "Exit 3 = stop that PR",
        "Exit 4 = re-plan",
        "never hand-merge layers; test layers concurrently",
    ):
        _need(REFS["converge-laws.md"], needle, "converge-laws.md")
    for needle in (
        "before any test run of 2 minutes or more",
        "Exit 3 = stop that PR",
        "Exit 4 = re-plan",
        "never hand-merge layers; test layers concurrently",
    ):
        _need(REFS["hot-path.md"], needle, "hot-path.md")
    live = (ROOT / "scripts" / "pr_live.py").read_text(encoding="utf-8")
    _need(live, "stack_safe_merge.merged_state", "pr_live.py")
    propagate = (ROOT / "scripts" / "stack_propagate.py").read_text(encoding="utf-8")
    for needle in ("worktree_add_wired.sh", "pr_fleet.plan(", "pr_live.check(", '"--no-edit"'):
        _need(propagate, needle, "stack_propagate.py")
    for needle in ('"push"', '"rebase"', '"--force"', '"reset"'):
        if f"_git(worktree, {needle}" in propagate or f"_git(repo_root, {needle}" in propagate:
            _fail(f"stack_propagate.py runs git {needle}; it never pushes, rebases or forces")
    _need(REFS["run-contract.md"], "P_audit", "run-contract.md")
    _need(REFS["merge-advise.md"], "Never merge", "merge-advise.md")
    _need(REFS["merge-advise.md"], "oldest `createdAt` first", "merge-advise.md")
    _forbid(REFS["merge-advise.md"], "git checkout main", "merge-advise.md")
    _need(REFS["remediation-plan.md"], "board_declaration", "remediation-plan.md")
    _need(REFS["ownership-boundary.md"], "edit axis", "ownership-boundary.md")


def test_sonar_directive() -> None:
    _need(REFS["converge-laws.md"], "SonarCloud: resolve fully, block never", "converge-laws.md")
    _need(REFS["defaults-and-failures.md"], "merge_blocking: false", "defaults-and-failures.md")
    _need(
        REFS["converge-laws.md"],
        "Always when `sonar-project.properties` exists",
        "converge-laws.md",
    )
    sonar = REFS["sonarcloud-remediation.md"]
    _need(sonar, "## When (always, never blocking)", "sonarcloud-remediation.md")
    _need(sonar, "never paste a token", "sonarcloud-remediation.md")
    _need(REFS["signal-ingestion.md"], "never blocks merge", "signal-ingestion.md")


def _sonar_census_fixture(root: Path) -> Path:
    """Offline GitHub payloads for a PR whose head carries no Sonar fixture."""
    fixture = root / "fx"
    fixture.mkdir()
    (fixture / "pr.json").write_text(json.dumps({"head": {"sha": "c" * 40}}), encoding="utf-8")
    for name in ("reviews.json", "comments.json", "issue_comments.json", "checks.json"):
        (fixture / name).write_text("[]", encoding="utf-8")
    (fixture / "threads.json").write_text(json.dumps({"nodes": []}), encoding="utf-8")
    (root / "sonar-project.properties").write_text("sonar.projectKey=demo\n", encoding="utf-8")
    return fixture


def _run_ingest_in(root: Path, fixture: Path, pr_number: str) -> tuple[int | None, str]:
    """Run ingest_signals.main with cwd=root; return (rc or None on SystemExit, stderr)."""
    import contextlib
    import io
    import os

    sys.path.insert(0, str(ROOT / "scripts"))
    import ingest_signals  # noqa: PLC0415

    argv = [
        "--repo",
        "acme/app",
        "--pr",
        pr_number,
        "--output",
        "findings.json",
        "--fixture-dir",
        str(fixture),
    ]
    stderr = io.StringIO()
    previous = Path.cwd()
    os.chdir(root)
    try:
        with contextlib.redirect_stderr(stderr), contextlib.redirect_stdout(io.StringIO()):
            try:
                rc: int | None = ingest_signals.main(argv)
            except SystemExit as exc:
                rc = None if exc.code not in (0, None) else 0
    finally:
        os.chdir(previous)
    return rc, stderr.getvalue()


def test_sonar_snapshot_binding() -> None:
    """A worktree-retained Sonar snapshot enters the census only when bound to --pr.

    File presence is not evidence identity: `sonarcloud-issues-before.json` left
    behind by another PR or an earlier run must be rejected with a diagnostic,
    while a snapshot whose `branch_or_pull_request.pullRequest` names the
    current PR still ingests. A snapshot with no binding at all is unbound.
    """
    import tempfile

    stale_issue = {"key": "S1", "message": "stale finding", "component": "src:a.py"}
    cases = (
        ("other PR", {"branch_or_pull_request": {"pullRequest": "123"}}),
        ("main analysis", {"branch_or_pull_request": {"scope": "main-analysis"}}),
        ("branch scope", {"branch_or_pull_request": {"branch": "feature/x"}}),
        ("no binding", {}),
    )
    for label, binding in cases:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fixture = _sonar_census_fixture(root)
            (root / "sonarcloud-issues-before.json").write_text(
                json.dumps({**binding, "issues": [stale_issue]}), encoding="utf-8"
            )
            rc, err = _run_ingest_in(root, fixture, "584")
            if rc is not None:
                _fail(f"ingest_signals ingested a Sonar snapshot with {label} binding (rc={rc})")
            if (root / "findings.json").is_file():
                _fail(f"ingest_signals wrote a census from a Sonar snapshot with {label} binding")
            if "sonarcloud-issues-before.json" not in err or "584" not in err:
                _fail(f"rejection diagnostic for {label} names neither the snapshot nor the PR")

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        fixture = _sonar_census_fixture(root)
        (root / "sonarcloud-issues-before.json").write_text(
            json.dumps(
                {
                    "repository": "acme/app",
                    "branch_or_pull_request": {"pullRequest": "584"},
                    "head_sha": "c" * 40,
                    "issues": [{"key": "S2", "message": "live", "component": "src:b.py"}],
                }
            ),
            encoding="utf-8",
        )
        rc, err = _run_ingest_in(root, fixture, "584")
        if rc != 0:
            _fail(f"ingest_signals rejected a Sonar snapshot bound to the current PR: {err}")
        census = json.loads((root / "findings.json").read_text(encoding="utf-8"))
        if not any(str(item.get("id", "")).startswith("sonar-") for item in census["findings"]):
            _fail("a Sonar snapshot bound to the current PR did not reach the census")


def test_semgrep_directive() -> None:
    _need(MANIFEST_TEXT, "references/semgrep-remediation.md", "runtime/MANIFEST.yaml")
    _need(MANIFEST_TEXT, "scripts/semgrep_fetch.py", "runtime/MANIFEST.yaml")
    defaults = REFS["defaults-and-failures.md"]
    _need(defaults, "SEMGREP_APP_TOKEN via capability_bind", "defaults-and-failures.md")
    _need(REFS["converge-laws.md"], "capability_bind", "converge-laws.md")
    _need(defaults, "ops/scripts/run_pr_security.sh", "defaults-and-failures.md")
    semgrep = REFS["semgrep-remediation.md"]
    _need(semgrep, "## When this signal applies", "semgrep-remediation.md")
    _need(semgrep, "Never paste a token", "semgrep-remediation.md")
    _need(semgrep, "semgrep_fetch.py", "semgrep-remediation.md")
    _need(semgrep, "SEMGREP_APP_TOKEN", "semgrep-remediation.md")
    _need(semgrep, "run_pr_security.sh", "semgrep-remediation.md")
    _need(REFS["signal-ingestion.md"], "source: semgrep", "signal-ingestion.md")
    _need(REFS["signal-ingestion.md"], "semgrep_fetch.py", "signal-ingestion.md")
    _need(REFS["signal-ingestion.md"], "ingest_signals.py", "signal-ingestion.md")
    _need(REFS["validation-gates.md"], "gate_receipt.py", "validation-gates.md")
    _need(REFS["remediation-plan.md"], "validate_plan.py", "remediation-plan.md")
    _need(REFS["issue-handoff.md"], "issue_handoff.py", "issue-handoff.md")
    _need(REFS["ownership-boundary.md"], "protocol.py", "ownership-boundary.md")
    _need(REFS["code-review-agents.md"], "reviewer_class", "code-review-agents.md")
    _need(REFS["remediation-plan.md"], "semgrep", "remediation-plan.md")


CONVERGE_SIGNALS = (
    "/l9-pr-remediation",
    "remediate",
    "babysit",
    "converge",
    "merge them",
    "get them merged",
    "merge train",
    "merge the failing",
    "fix the review comments",
    "pr remediation",
    "land the open prs",
    "into main",
)
DIAGNOSE_SIGNALS = (
    "/pr ",
    "ready to merge",
    "merge blockers",
    "review pr",
    "unresolved review comments",
    "status of the prs",
)
#: Converge (no merge): the same run with every merge lane skipped (SKILL.md intent table).
NO_MERGE_SIGNALS = (
    "do not merge",
    "don't merge",
    "no merge",
    "--no-merge",
    "without merging",
)
REJECT_SIGNALS = (
    "issues",
    "/issues",
    "make pr",
    "open a pr for",
    "force-push",
    "admin merge",
    "edit the workflow",
    "diff i pasted",
    "campaign branch",
    "one ci finding",
    "catch up from main",
)


def classify_intent(prompt: str) -> str:
    """The pack's intent-precedence rule, executable: reject owners first, then
    the mutate verbs, then read-only readiness. An explicit slash always wins."""
    text = prompt.lower()
    converge = "converge_no_merge" if any(s in text for s in NO_MERGE_SIGNALS) else "converge"
    if "/l9-pr-remediation" in text:
        return converge
    if any(signal in text for signal in REJECT_SIGNALS):
        return "reject"
    if any(signal in text for signal in CONVERGE_SIGNALS):
        return converge
    if any(signal in text for signal in DIAGNOSE_SIGNALS):
        return "diagnose"
    return "none"


def test_activation_precision() -> None:
    path = ROOT / "scripts" / "activation_cases.json"
    if not path.is_file():
        _fail("scripts/activation_cases.json missing")
    cases = json.loads(path.read_text(encoding="utf-8"))["cases"]
    if len(cases) < 12:
        _fail("activation_cases.json needs at least 12 labeled prompts")
    wrong = [
        (case["prompt"], case["expected"], classify_intent(case["prompt"]))
        for case in cases
        if classify_intent(case["prompt"]) != case["expected"]
    ]
    false_activations = [
        item for item in wrong if item[1] == "reject" and item[2] in {"converge", "diagnose"}
    ]
    if wrong:
        _fail(f"activation cases misclassified: {wrong}")
    accuracy = (len(cases) - len(wrong)) / len(cases)
    specificity = round(5 * accuracy, 2)
    report = (ROOT / "skill_intelligence_report.yaml").read_text(encoding="utf-8")
    _need(report, f"specificity_score: {specificity}", "skill_intelligence_report.yaml")
    _need(
        report,
        f"false_positive_risk_score: {len(false_activations)}",
        "skill_intelligence_report.yaml",
    )
    _need(report, f"{len(cases)} labeled prompts", "skill_intelligence_report.yaml")


def test_exemplary_artifacts() -> None:
    for name in ("expertise_model.yaml", "skill_intelligence_report.yaml"):
        if not (ROOT / name).is_file():
            _fail(f"{name} missing (exemplary tier)")
        _need(SKILL, name, "SKILL.md")
    for term in (
        "extract_expertise",
        "skill_intelligence_report",
        "validate_exemplary_skill.py",
        "enforcement-gates",
    ):
        _need(SKILL, term, "SKILL.md")
    _need(REFS["intelligence-layer.md"], "After-use capture", "intelligence-layer.md")
    model = (ROOT / "expertise_model.yaml").read_text(encoding="utf-8")
    for owner in ("pr_fleet.py", "pr_board.py", "execution_profile.py", "stack_safe_merge.py"):
        _need(model, owner, "expertise_model.yaml")
    for stale in STALE:
        _forbid(model, stale, "expertise_model.yaml")


def test_venv_and_counters() -> None:
    rc = REFS["run-contract.md"]
    venv_needles = (
        "UV_PYTHON",
        "uv python find --system",
        "conda",
        "symlink a failing SSOT venv",
        "ensure_gov_python.sh",
    )
    for needle in venv_needles:
        _need(rc, needle, "run-contract.md")
    _forbid(rc, "pip install cryptography==", "run-contract.md")
    _need(REFS["ownership-boundary.md"], "## ENVIRONMENT", "ownership-boundary.md")
    for key in (
        "time_to_first_useful_action",
        "blocked_command_attempts",
        "environment_repair_count",
        "ci_run_count",
        "merge_conflict_count",
        "repeated_command_count",
    ):
        _need(REFS["hot-path.md"], key, "hot-path.md")
        _need(rc, key, "run-contract.md")


def parse_manifest(text: str) -> tuple[list[str], dict[str, dict[str, list[str]]]]:
    """``load_order`` and ``optional_load`` of runtime/MANIFEST.yaml, stdlib only.

    The manifest keeps one shape so this reader needs no YAML library: a
    top-level ``load_order:`` list, and under ``optional_load:`` one mapping per
    entry whose values (``when``, ``artifacts``, ``tools``) are lists of plain
    one-line scalars. tests/skills/l9_pr_remediation/test_runtime_manifest.py
    proves this reader agrees with a real YAML parse of the shipped file.
    """
    load_order: list[str] = []
    optional: dict[str, dict[str, list[str]]] = {}
    section = entry = key = ""
    for raw in text.splitlines():
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        indent = len(raw) - len(raw.lstrip(" "))
        line = raw.strip()
        if indent == 0:
            section, entry, key = line.rstrip(":"), "", ""
        elif section == "load_order" and line.startswith("- "):
            load_order.append(line[2:].strip())
        elif section == "optional_load" and indent == 2 and line.endswith(":"):
            entry, key = line[:-1], ""
            optional[entry] = {}
        elif section == "optional_load" and indent == 4 and line.endswith(":") and entry:
            key = line[:-1]
            optional[entry][key] = []
        elif section == "optional_load" and line.startswith("- ") and entry and key:
            optional[entry][key].append(line[2:].strip())
        elif section == "optional_load":
            _fail(
                f"runtime/MANIFEST.yaml optional_load has a line this reader cannot place: {raw!r}"
            )
    return load_order, optional


def _resolves(ref: str) -> bool:
    """A manifest path names a pack file, or a file of the hosting repository."""
    return (ROOT / ref).exists() or (REPO / ref).exists()


def manifest_errors(text: str, reference_names: set[str]) -> list[str]:
    """Why a load contract is unsound; empty when it is sound.

    Modelled on skills/l9-global-architect/scripts/validate_runtime_alignment.py:
    every ``load_order`` and ``optional_load`` path resolves and every entry
    carries a trigger. Added for this pack: every references/*.md is listed, and
    the strict merge-authority reference is listed but never always-loaded.
    """
    errors: list[str] = []
    load_order, optional = parse_manifest(text)
    if not load_order:
        errors.append("load_order is empty")
    for ref in load_order:
        if not _resolves(ref):
            errors.append(f"load_order path does not resolve: {ref}")
    listed = set(load_order)
    for name, spec in optional.items():
        if not spec.get("when"):
            errors.append(f"optional_load entry has no `when` trigger: {name}")
        if not spec.get("artifacts"):
            errors.append(f"optional_load entry lists no artifacts: {name}")
        for ref in [*spec.get("artifacts", []), *spec.get("tools", [])]:
            if not _resolves(ref):
                errors.append(f"optional_load path does not resolve: {name} -> {ref}")
        listed.update(spec.get("artifacts", []))
    for name in sorted(reference_names):
        if f"references/{name}" not in listed:
            errors.append(f"references/{name} is not listed in runtime/MANIFEST.yaml")
    if STRICT_REF in load_order:
        errors.append(f"{STRICT_REF} is in load_order; strict text is never always-loaded")
    strict = optional.get("strict_merge_authority", {})
    if STRICT_REF not in strict.get("artifacts", []):
        errors.append(f"optional_load.strict_merge_authority does not list {STRICT_REF}")
    if not any("strict" in when for when in strict.get("when", [])):
        errors.append("optional_load.strict_merge_authority is not triggered by the strict switch")
    return errors


#: Text that binds only when merge authority is strict. None of it may sit in
#: what every run loads (the SKILL.md body and the ``load_order`` references).
STRICT_ONLY = (
    "authorize_merge.py",
    "--operator-instruction",
    "human authorization",
    "transcrib",
    "grant_issuer",
    "merge_on_direct_invocation",
    "self_issue_merge_grant",
    "operator_merge_instruction",
)


def test_runtime_manifest() -> None:
    if not MANIFEST_TEXT:
        _fail("runtime/MANIFEST.yaml missing")
    errors = manifest_errors(MANIFEST_TEXT, set(REFS))
    if errors:
        _fail("runtime/MANIFEST.yaml: " + "; ".join(errors))
    _need(MANIFEST_TEXT, "version: 6.2.0", "runtime/MANIFEST.yaml")
    load_order, optional = parse_manifest(MANIFEST_TEXT)
    if load_order != ["references/run-contract.md", "references/ownership-boundary.md"]:
        _fail(f"load_order is not the two always-loaded references: {load_order}")
    for entry in (
        "strict_merge_authority",
        "diagnose",
        *(f"converge_step_{n}" for n in range(3, 10)),
        "sonar",
        "codeql",
        "semgrep",
        "debt",
        "generated_heal",
    ):
        if entry not in optional:
            _fail(f"runtime/MANIFEST.yaml optional_load lacks the {entry} entry")
    _need(SKILL, "runtime/MANIFEST.yaml", "SKILL.md")
    _need(SKILL, "`load_order`", "SKILL.md")
    _need(SKILL, "`optional_load`", "SKILL.md")
    _need(SKILL, "only when its `when` holds", "SKILL.md")
    _need(SKILL, "\n## Diagnose\n", "SKILL.md")
    _need(SKILL, "\n## Converge — Inputs → Actions\n", "SKILL.md")
    body = SKILL.split("\n---\n", 1)[1]
    always = {"SKILL.md body": body, **{ref: (ROOT / ref).read_text("utf-8") for ref in load_order}}
    for where, text in always.items():
        for marker in STRICT_ONLY:
            _forbid(text, marker, f"{where} (always loaded; strict text lives in {STRICT_REF})")
    strict = REFS[STRICT_REF.rpartition("/")[2]]
    for marker in STRICT_ONLY:
        _need(strict, marker, STRICT_REF)


#: Ways to merge or enqueue a pull request other than stack_safe_merge.py.
MERGE_ROUTES = (
    ("`gh pr merge`", re.compile(r"\bgh\s+pr\s+merge\b")),
    ("the REST merge endpoint", re.compile(r"pulls/[^/\s`]+/merge\b")),
    ("an auto-merge endpoint", re.compile(r"\bauto_merge\b")),
    (
        "an MCP merge tool",
        re.compile(r"\bmerge_pull_request\b|\benable_pr_auto_merge\b|mcp__\w*merge\w*"),
    ),
    (
        "a GraphQL merge mutation",
        re.compile(r"\b(?:mergePullRequest|enqueuePullRequest|enablePullRequestAutoMerge)\b"),
    ),
    ("`--admin`", re.compile(r"(?<![\w-])--admin\b")),
)
#: A line forbids a route only when the line itself carries one of these words.
#: A heading, a table header or a neighbouring line never lends its prohibition.
FORBIDDING = re.compile(
    r"(?i)\b(?:never|forbidden|forbids?|denied|den(?:y|ies)|do(?:es)? not|don't|must not"
    r"|refus(?:e|es|ed)|prohibit(?:s|ed)?|violation)\b"
)
#: The one rule, as SKILL.md and merge-advise.md must state it.
MERGE_RULE = (
    '"$HOME/.cursor-governance/ops/autonomy/stack_safe_merge.py" --repo {owner}/{repo} --pr '
)
MERGE_RULE_TAIL = "--run`, nothing else, in any mode"


def merge_route_violations(texts: dict[str, str]) -> list[str]:
    """Lines that name a merge route other than stack_safe_merge.py without forbidding it.

    Forbidding context is decided per line: the same line must contain a word
    matched by ``FORBIDDING``. Nothing else exempts a line.
    """
    found: list[str] = []
    for name, text in texts.items():
        for number, line in enumerate(text.splitlines(), 1):
            if FORBIDDING.search(line):
                continue
            for label, pattern in MERGE_ROUTES:
                if pattern.search(line):
                    found.append(f"{name}:{number} names {label} outside a prohibition")
    return found


def test_merge_only() -> None:
    texts = {
        "SKILL.md": SKILL,
        **{f"references/{name}": text for name, text in REFS.items()},
        "runtime/MANIFEST.yaml": MANIFEST_TEXT,
    }
    violations = merge_route_violations(texts)
    if violations:
        _fail("merge only through stack_safe_merge.py: " + "; ".join(violations))
    if not merge_route_violations({"seed": "then run `gh pr merge 12 --squash`"}):
        _fail("the merge-only check passes a bare `gh pr merge` line")
    if merge_route_violations({"seed": "never `gh pr merge`"}):
        _fail("the merge-only check rejects a line that forbids `gh pr merge`")
    for name, text in (("SKILL.md", SKILL), ("merge-advise.md", REFS["merge-advise.md"])):
        rule = next((line for line in text.splitlines() if MERGE_RULE_TAIL in line), "")
        if MERGE_RULE not in rule or "Every merge or enqueue is" not in rule:
            _fail(f"{name} does not state the one merge rule")


def main() -> None:
    test_frontmatter_and_map()
    test_runtime_manifest()
    test_merge_only()
    test_links_resolve()
    test_owners_exist_and_are_named()
    test_no_second_plane()
    test_verbs_and_publish()
    test_fleet_and_waves()
    test_board_and_merge()
    test_sonar_directive()
    test_sonar_snapshot_binding()
    test_semgrep_directive()
    test_venv_and_counters()
    test_activation_precision()
    test_exemplary_artifacts()
    print("l9-pr-remediation self_test: PASS")


if __name__ == "__main__":
    main()
