"""Regression tests for skills/l9-release-publication: its post-runner verifiers and its procedure.

Local tag identity runs against real git repositories built in tmp_path; host
responses are replaced at the single `gh_api` seam, so no test touches GitHub.
"""

from __future__ import annotations

import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path
from types import ModuleType

import pytest

SCRIPTS = Path(__file__).resolve().parents[3] / "skills" / "l9-release-publication" / "scripts"


def _load(name: str) -> ModuleType:
    if str(SCRIPTS) not in sys.path:
        sys.path.insert(0, str(SCRIPTS))
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


tags = _load("verify_release_tag")
releases = _load("verify_github_release")

SHA_A = "a" * 40
SHA_B = "b" * 40
SHA_T = "c" * 40


def _git(repo: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", "-c", "user.email=t@example.invalid", "-c", "user.name=t", *args],
        cwd=repo,
        capture_output=True,
        text=True,
        check=True,
    )
    return result.stdout.strip()


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    root = tmp_path / "repo"
    root.mkdir()
    _git(root, "init", "-q")
    (root / "README.md").write_text("x\n", encoding="utf-8")
    _git(root, "add", "--", "README.md")
    _git(root, "commit", "-q", "-m", "c1")
    _git(root, "remote", "add", "origin", "https://github.com/Org/repo.git")
    return root


def _run_main(module: ModuleType, argv: list[str], capsys) -> tuple[int, dict]:
    old = sys.argv
    sys.argv = [module.__name__, *argv]
    try:
        code = module.main()
    finally:
        sys.argv = old
    return code, json.loads(capsys.readouterr().out)


# ---- verify_release_tag: local --------------------------------------------------


def test_local_annotated_match(repo, capsys):
    _git(repo, "tag", "-a", "v1.0.0", "-m", "v1.0.0")
    obj, commit = _git(repo, "rev-parse", "v1.0.0"), _git(repo, "rev-parse", "HEAD")
    argv = [
        "--repo-dir",
        str(repo),
        "--tag",
        "v1.0.0",
        "--tag-object",
        obj,
        "--peeled-commit",
        commit,
    ]
    code, out = _run_main(tags, argv, capsys)
    assert code == 0 and out["status"] == "MATCH" and out["local_kind"] == "tag"


def test_local_lightweight_rejected_as_annotated(repo, capsys):
    _git(repo, "tag", "v1.0.0")
    commit = _git(repo, "rev-parse", "HEAD")
    argv = [
        "--repo-dir",
        str(repo),
        "--tag",
        "v1.0.0",
        "--tag-object",
        commit,
        "--peeled-commit",
        commit,
    ]
    code, out = _run_main(tags, argv, capsys)
    assert code == 1 and out["status"] == "MISMATCH"


def test_local_lightweight_accepted_with_kind(repo, capsys):
    _git(repo, "tag", "v1.0.0")
    commit = _git(repo, "rev-parse", "HEAD")
    argv = [
        "--repo-dir",
        str(repo),
        "--tag",
        "v1.0.0",
        "--kind",
        "lightweight",
        "--peeled-commit",
        commit,
    ]
    code, out = _run_main(tags, argv, capsys)
    assert code == 0 and out["status"] == "MATCH"


def test_local_tag_at_older_commit_is_mismatch(repo, capsys):
    _git(repo, "tag", "-a", "v1.0.0", "-m", "v1.0.0")
    obj = _git(repo, "rev-parse", "v1.0.0")
    (repo / "README.md").write_text("y\n", encoding="utf-8")
    _git(repo, "commit", "-q", "-am", "c2")
    head = _git(repo, "rev-parse", "HEAD")
    argv = [
        "--repo-dir",
        str(repo),
        "--tag",
        "v1.0.0",
        "--tag-object",
        obj,
        "--peeled-commit",
        head,
    ]
    code, out = _run_main(tags, argv, capsys)
    assert code == 1 and out["status"] == "MISMATCH"


def test_bind_origin_rejects_other_repository(repo, capsys, monkeypatch):
    _git(repo, "tag", "-a", "v1.0.0", "-m", "v1.0.0")
    obj, commit = _git(repo, "rev-parse", "v1.0.0"), _git(repo, "rev-parse", "HEAD")
    monkeypatch.setattr(tags, "gh_api", lambda path: pytest.fail("host must not be queried"))
    argv = [
        "--repo-dir",
        str(repo),
        "--tag",
        "v1.0.0",
        "--tag-object",
        obj,
        "--peeled-commit",
        commit,
        "--remote",
        "Org/other",
        "--bind-origin",
    ]
    code, out = _run_main(tags, argv, capsys)
    assert code == 1 and out["detail"] == "origin is not the verified owner/name"


# ---- verify_release_tag: remote -------------------------------------------------


def _host(responses: dict[str, tuple[int, str, str]]):
    def fake(path: str) -> tuple[int, str, str]:
        return responses.get(path, (1, "", "gh: Not Found (HTTP 404)"))

    return fake


def _ref(kind: str, sha: str) -> tuple[int, str, str]:
    return 0, json.dumps({"object": {"type": kind, "sha": sha}}), ""


def test_remote_lightweight_match(monkeypatch, capsys):
    monkeypatch.setattr(
        tags, "gh_api", _host({"repos/Org/repo/git/ref/tags/v4.3.0": _ref("commit", SHA_A)})
    )
    argv = [
        "--remote",
        "Org/repo",
        "--tag",
        "v4.3.0",
        "--kind",
        "any",
        "--peeled-commit",
        SHA_A,
        "--require-remote",
    ]
    code, out = _run_main(tags, argv, capsys)
    assert code == 0 and out["remote_kind"] == "commit"


def test_remote_annotated_match_and_wrong_peel(monkeypatch, capsys):
    host = {
        "repos/Org/repo/git/ref/tags/v1.0.0": _ref("tag", SHA_T),
        f"repos/Org/repo/git/tags/{SHA_T}": (
            0,
            json.dumps({"object": {"type": "commit", "sha": SHA_A}}),
            "",
        ),
    }
    monkeypatch.setattr(tags, "gh_api", _host(host))
    base = ["--remote", "Org/repo", "--tag", "v1.0.0", "--tag-object", SHA_T, "--require-remote"]
    code, out = _run_main(tags, [*base, "--peeled-commit", SHA_A], capsys)
    assert code == 0 and out["status"] == "MATCH"
    code, out = _run_main(tags, [*base, "--peeled-commit", SHA_B], capsys)
    assert code == 1 and out["status"] == "MISMATCH"


def test_remote_absent_and_required(monkeypatch, capsys):
    monkeypatch.setattr(tags, "gh_api", _host({}))
    base = ["--remote", "Org/repo", "--tag", "v9.9.9", "--kind", "any", "--peeled-commit", SHA_A]
    code, out = _run_main(tags, base, capsys)
    assert code == 2 and out["status"] == "REMOTE_ABSENT"
    code, out = _run_main(tags, [*base, "--require-remote"], capsys)
    assert code == 1 and out["status"] == "MISMATCH"


def test_remote_forbidden_is_transport_blocked(monkeypatch, capsys):
    monkeypatch.setattr(tags, "gh_api", lambda path: (1, "", "gh: access not enabled (HTTP 403)"))
    argv = ["--remote", "Org/repo", "--tag", "v1.0.0", "--kind", "any", "--peeled-commit", SHA_A]
    code, out = _run_main(tags, argv, capsys)
    assert code == 3 and out["status"] == "TRANSPORT_BLOCKED"


def test_input_allowlist(capsys):
    code, out = _run_main(
        tags,
        ["--remote", "Org/repo", "--tag", "v1;rm", "--kind", "any", "--peeled-commit", SHA_A],
        capsys,
    )
    assert code == 1 and "allowlisted" in out["detail"]
    code, out = _run_main(
        tags, ["--remote", "Org/repo", "--tag", "v1", "--peeled-commit", SHA_A], capsys
    )
    assert code == 1 and "--tag-object" in out["detail"]


# ---- verify_github_release ------------------------------------------------------


def _release(**overrides) -> tuple[int, str, str]:
    record = {
        "tag_name": "v4.3.0",
        "draft": False,
        "prerelease": False,
        "html_url": "https://github.com/Org/repo/releases/tag/v4.3.0",
        "assets": [{"name": "pkg.tgz"}],
    }
    record.update(overrides)
    return 0, json.dumps(record), ""


def _release_host(release: tuple[int, str, str], major_sha: str = SHA_A):
    return _host(
        {
            "repos/Org/repo/git/ref/tags/v4.3.0": _ref("commit", SHA_A),
            "repos/Org/repo/git/ref/tags/v4": _ref("commit", major_sha),
            "repos/Org/repo/releases/tags/v4.3.0": release,
        }
    )


RELEASE_ARGV = ["--remote", "Org/repo", "--tag", "v4.3.0", "--peeled-commit", SHA_A]


def test_release_verified(monkeypatch, capsys):
    monkeypatch.setattr(tags, "gh_api", _release_host(_release()))
    code, out = _run_main(
        releases, [*RELEASE_ARGV, "--major-tag", "v4", "--require-asset", "pkg.tgz"], capsys
    )
    assert code == 0 and out["status"] == "RELEASE_VERIFIED"


@pytest.mark.parametrize(
    ("release", "extra", "fragment"),
    [
        (_release(draft=True), [], "draft"),
        (_release(prerelease=True), [], "prerelease"),
        (_release(assets=[]), ["--require-asset", "pkg.tgz"], "missing assets"),
        (_release(tag_name="v4.2.0"), [], "tag_name"),
    ],
)
def test_release_mismatches(monkeypatch, capsys, release, extra, fragment):
    monkeypatch.setattr(tags, "gh_api", _release_host(release))
    code, out = _run_main(releases, [*RELEASE_ARGV, *extra], capsys)
    assert code == 1 and fragment in out["detail"]


def test_major_tag_left_behind_is_mismatch(monkeypatch, capsys):
    monkeypatch.setattr(tags, "gh_api", _release_host(_release(), major_sha=SHA_B))
    code, out = _run_main(releases, [*RELEASE_ARGV, "--major-tag", "v4"], capsys)
    assert code == 1 and "v4 does not point" in out["detail"]


def test_release_absent(monkeypatch, capsys):
    monkeypatch.setattr(
        tags,
        "gh_api",
        _host({"repos/Org/repo/git/ref/tags/v4.3.0": _ref("commit", SHA_A)}),
    )
    code, out = _run_main(releases, RELEASE_ARGV, capsys)
    assert code == 2 and out["status"] == "RELEASE_ABSENT"


@pytest.mark.parametrize("assets", [["pkg.tgz", None], {"name": "pkg.tgz"}, "pkg.tgz"])
def test_malformed_release_assets_are_a_mismatch_not_a_crash(monkeypatch, capsys, assets):
    monkeypatch.setattr(tags, "gh_api", _release_host(_release(assets=assets)))
    code, out = _run_main(releases, [*RELEASE_ARGV, "--require-asset", "pkg.tgz"], capsys)
    assert code == 1 and "missing assets" in out["detail"]
    assert out["release"]["assets"] == []


def test_executable_outside_absolute_path_is_never_run_by_bare_name(monkeypatch, tmp_path):
    rogue = tmp_path / "git"
    rogue.write_text("#!/bin/sh\necho hijacked\n", encoding="utf-8")
    rogue.chmod(0o755)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("PATH", ".")
    assert tags._absolute("git") is None
    result = tags._run(["git", "--version"])
    assert result.returncode == 127 and "hijacked" not in result.stdout


# ---- the procedure: Core's release runner through make release --------------------

ROOT = Path(__file__).resolve().parents[3]
PACK = ROOT / "skills" / "l9-release-publication"
SKILL = (PACK / "SKILL.md").read_text(encoding="utf-8")
FENCES = "\n".join(re.findall(r"```bash\n(.*?)```", SKILL, re.S))


def test_skill_drives_the_runner_through_make_release():
    assert 'make -C "$GOV" release WS="$WS"' in FENCES
    assert 'make -C "$GOV" release WS="$WS" DISPATCH=1' in FENCES
    assert 'make release PYTHON=python3 WS="$0" DRY_RUN=1' in FENCES
    for step in ("l9 release`", "l9 release DRY_RUN=1", "l9 release DISPATCH=1"):
        assert step in SKILL


def test_skill_never_instructs_a_manual_tag_push_or_release_creation():
    commands = FENCES.splitlines()
    assert not [c for c in commands if re.search(r"\bgit\s+push\b", c)]
    assert not [c for c in commands if re.search(r"\bgit\s+tag\b", c)]
    assert not [c for c in commands if re.search(r"\bgh\s+release\s+create\b", c)]
    assert "complete_release" not in SKILL and "detect_release_model" not in SKILL
    for retired in ("complete_release.py", "detect_release_model.py"):
        assert not (PACK / "scripts" / retired).exists()
    assert not (PACK / "references").exists() and not (PACK / "adapters").exists()


def test_skill_states_the_four_preconditions_with_their_sources():
    section = SKILL.split("## Preconditions", 1)[1].split("\n## ", 1)[0]
    assert "before the first `l9 release`" in section
    # The runner enrolls by declaration and reads the registry only to exclude
    # (Core tools/l9_release/runner.py, "organization" discovery). Its `members`
    # command refuses repositories a release accepts, so it is not a check.
    assert "semantics/repository_registry.yaml" in section
    for excluded in ("Core itself", "archived or disabled", "`superseded`", "`retired`"):
        assert excluded in " ".join(section.split())
    assert "runner members" not in SKILL and "lifecycle: current" not in SKILL
    assert "`.l9/release.json`" in section and "release.schema.json" in section
    assert "cat-file -e origin/main:.l9/release.json" in FENCES
    assert "tip of `main`" in section and "merged to `main` first" in section
    assert "Never work around it" in section


def test_skill_keeps_the_post_runner_verifiers():
    assert '"$SKILL_DIR/scripts/verify_release_tag.py"' in FENCES
    assert '"$SKILL_DIR/scripts/verify_github_release.py"' in FENCES
    for kept in ("verify_release_tag.py", "verify_github_release.py"):
        assert (PACK / "scripts" / kept).is_file()


def test_trial_run_is_mandatory_before_dispatch_and_quoted():
    """Addendum (a): no version is dispatched, or its bump merged, before a passing DRY_RUN=1.

    A trial outlasts the time between two merges to a busy `main`, so it is bound to the
    version and not to `main`'s tip. The runner repeats the phases at the commit it releases.
    """
    assert "**Trial run (mandatory).**" in SKILL
    step = " ".join(_section("Sequence (enrolled repository)").split())
    assert "No `DISPATCH=1`, and no merge of a version bump, without a passing trial" in step
    assert "Any later commit to the pull request needs a new trial." in step
    assert "Other merges to `main` meanwhile do not void the trial." in step
    assert "same `main` tip" not in SKILL and "<main tip>" not in SKILL
    assert "its output is quoted in the report" in SKILL
    assert FENCES.index("DRY_RUN=1") < FENCES.index("DISPATCH=1")


def test_python_312_requirement_is_cited_to_core():
    """Addendum (b): the 3.12 requirement names its source in Core, at one exact revision."""
    section = SKILL.split("## Python 3.12 and the container", 1)[1].split("\n## ", 1)[0]
    assert "**Python 3.12**" in section
    assert ".github/workflows/release-runner.yml" in section
    assert 'python-version: "3.12"' in section
    assert re.search(r"read at\s+`[0-9a-f]{8}`", section)
    pin = json.loads((ROOT / "ops" / "config" / "release-core.json").read_text(encoding="utf-8"))
    assert pin["repository"] == "Quantum-L9/l9-ci-core"


def test_the_trial_uses_the_core_that_releases_run():
    """The image and the engine come from the release schedule's Core, not a recorded copy."""
    assert 'CORE_REV="$("$GOV_PY" "$GOV/ops/scripts/l9_release.py" --core-revision)"' in FENCES
    assert "release-core.json" not in FENCES
    trial = FENCES.split("# Trial run", 1)[1].split("\n\n", 1)[0]
    # The schedule lives in a private repository, so git in the container needs the token.
    assert "credential.https://github.com.helper" in trial and "\\$GH_TOKEN" in trial
    assert "announces the recorded fallback did not qualify this release" in _section(
        "Sequence (enrolled repository)"
    )


def test_dry_run_executes_in_a_python_312_container_never_on_the_host():
    """Addendum (c): exact docker command, digest-pinned image, BLOCKED without Docker."""
    assert 'docker_sandbox.py" ensure --core-ref "$CORE_REV"' in FENCES
    trial = FENCES.split("# Trial run", 1)[1].split("\n\n", 1)[0]
    assert trial.lstrip().splitlines()[1].startswith("docker run --rm")
    assert '-v "$WS:$WS"' in trial and '-v "$GOV:$GOV:ro"' in trial
    # A worktree's git directory is outside it; without this mount git finds no repository.
    assert '-v "$WS_GIT:$WS_GIT"' in trial and "--git-common-dir)" in FENCES
    assert "DRY_RUN=1" in trial
    assert "pinned by registry digest" in SKILL
    assert "**BLOCKED**" in SKILL
    assert "Never fall back to the host Python" in SKILL


def _section(title: str) -> str:
    """One SKILL.md section as prose: line wrapping is collapsed so phrases match."""
    return " ".join(SKILL.split(f"## {title}", 1)[1].split("\n## ", 1)[0].split())


def test_enrollment_discovery_and_validation():
    section = _section("Preconditions")
    assert "Enrollment" in section and "closed" in section
    for field in ("`adapter`", "`version_authority`", "`changelog`", "`major_tag`"):
        assert field in section


def test_version_authority_and_dated_changelog():
    section = _section("Version authority and changelog")
    assert "`pyproject.toml` `[project].version`" in section
    assert "`package.json` `version`" in section
    assert "strictly greater" in section
    assert "## X.Y.Z - YYYY-MM-DD" in section


def test_existing_release_and_major_tag_policy_keep_tags_immutable():
    section = _section("Existing release and major-tag policy")
    assert "at another commit" in section and "not a reason to move the tag" in section
    assert "create-only" in section
    assert "The agent never moves a major tag" in section
    assert "is never moved, deleted or recreated" in " ".join(SKILL.split())


def test_dispatch_is_authorized_and_approvals_are_human_steps():
    sequence = _section("Sequence (enrolled repository)")
    assert "Dispatch only on the operator's order" in sequence
    assert "**human step**" in sequence and "Never approve" in sequence
    # No environment on this path has a reviewer (l9-deploy ADR 0010), so none is announced.
    assert "0010-sole-operator-approval.md" in sequence
    assert "`repo-birth` environment" in sequence and "required reviewer" not in SKILL


def test_a_merge_that_already_dispatched_is_not_dispatched_twice():
    sequence = _section("Sequence (enrolled repository)")
    assert "`stack_safe_merge.py --run` already asks for the release" in sequence
    assert "follow that run and dispatch nothing" in sequence
    assert "Dispatch once per release commit" in sequence


def test_a_release_goes_only_to_the_host_the_repository_declares():
    section = _section("Preconditions")
    assert "`targets` in `.l9/deployment.yaml` on `main`" in section
    assert "The operator named another host: stop before releasing" in section
    assert "show origin/main:.l9/deployment.yaml" in FENCES
    assert "The operator named a host the repository does not declare" in _section("Stops")


def test_a_deploy_is_reported_only_from_its_result():
    sequence = _section("Sequence (enrolled repository)")
    assert 'make -C "$GOV" release WS="$WS" DEPLOY_RESULT=<tag> WAIT=1' in FENCES
    assert FENCES.index("DISPATCH=1") < FENCES.index("DEPLOY_RESULT=")
    # An older clone knows no DEPLOY_RESULT and runs a plan instead, which also exits 0.
    assert "Report `DEPLOY_VERIFIED` only when it prints `DEPLOYED:`" in sequence
    assert "say nothing about the host" in sequence
    assert "Compare the host with the one the operator named" in sequence


def test_the_skill_never_touches_a_host_or_requests_a_deploy_itself():
    commands = FENCES.splitlines()
    assert not [c for c in commands if re.search(r"\bssh\b|docker[ -]compose|\btofu\b", c)]
    assert not [c for c in commands if "l9-deploy" in c or "repository_dispatch" in c]
    assert "sends no deploy request of its own" in _section("Sequence (enrolled repository)")


def test_a_repeat_finishes_the_same_release():
    section = _section("Repeating safely")
    assert "Only a passing cause is repeated" in section
    assert "once only" in section and "wins" in section
    assert "repos/Quantum-L9/l9-deploy/actions/runs/<id>/rerun-failed-jobs" in section
    assert "repos/<owner>/<name>/actions/runs/<id>/rerun-failed-jobs" in section
    assert "Re-running every job makes a new plan" in section
    assert "The same cause twice: stop" in section


def test_legacy_workflow_only_where_applicable_and_says_why():
    section = _section("Legacy repository workflows")
    assert "only where the preferred path does not apply" in section
    assert "receipt gate" in section and "docs/receipts/l9-memory-release-<version>.md" in section
    assert "why the legacy route applies" in section
    assert "actions/workflows/<file>/dispatches" in section
    assert "never pushes, moves or recreates a tag" in section


# ---- routing: a normal release request and a CTO-delegated release find this skill --


def _route(prompt: str):
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    module = importlib.import_module("ops.skill_routing.route_prompt")
    return module.route_prompt(prompt, module.load_registry(ROOT))


@pytest.mark.parametrize(
    "prompt",
    [
        "release l9-graphiti-memory 3.4.7",
        "cut a release of l9-constellation-topology",
        "ship a release of l9-meta-injector",
        "CTO ASSIGN RELEASE-L9-META-INJECTOR: release Quantum-L9/l9-meta-injector 4.5.0 "
        "through the release runner",
        "/l9-release-publication",
        "release and deploy Cursor-Governance to C2",
        "deploy Cursor-Governance to C2",
        "deploy Constellation.Gate v1.3.3 to production",
        "deploy the release of l9-command-center to C2",
        "redeploy l9-state to C1",
        "is Cursor-Governance 4.0.2 running on C2?",
        "is v4.0.2 live in production?",
        "was Gate 1.3.3 deployed to C2?",
        "redeploy l9-command-center",
        "publish a new version of l9-state and deploy it",
        "release and deploy l9-state to C1 and roll back if it fails",
        # the memory route scores on the repository's name
        "deploy l9-graphiti-memory to C1",
        "release and deploy l9-graphiti-memory to C1",
        # another skill's word inside a plain request to release
        "release Cursor-Governance with the new ADR and deploy it to C2",
        "merge the ADR pull request, then release Cursor-Governance and deploy it to C2",
        "the root cause is fixed, release Cursor-Governance and deploy it to C2",
        "release the root cause fix and deploy it to C2",
        "release l9-state with the security audit fixes and deploy to C2",
        "release the fix for the production incident and deploy it to C1",
        "run the e2e tests, then release Cursor-Governance and deploy it to C2",
    ],
)
def test_release_requests_route_to_this_skill(prompt):
    decision = _route(prompt)
    assert decision is not None and decision["primary"] == "l9-release-publication"


@pytest.mark.parametrize(
    "prompt",
    [
        "write the release notes for 3.4.7",
        "release the phase lock on memory",
        "python3 ops/autonomy/l4_local.py authorize-release",
        # audit #1837 F1: CI and workflow investigation is not a release request
        "the release job failed in CI, investigate",
        "debug the release workflow",
        "why is the release run red",
        "CI is failing on the release job",
        "investigate the failed release for l9-graphiti-memory",
        # a deploy somewhere else, or no deploy of a product at all
        "deploy the memory host",
        "deploy the api to production on kubernetes",
        "deploy the odoo module to production",
        "deploy IB-Odoo_19 to production",
        "deploy the plasticos module to production",
        "who may deploy to production?",
        "roll back the deploy to C2",
        "deploy the website to production on vercel",
        "use harvest to deploy the files",
        "the deploy to C2 failed in CI, investigate",
        "ssh to c1 and check the disk",
        "move CEG and EIE to C2",
        "add a deploy step to the workflow",
        "do not deploy it",
        "don't deploy it yet",
        "do not deploy anything to C2",
        "don't deploy to C2 yet",
        "how do I deploy it with docker compose?",
        # another skill's work that mentions a deploy or a release in passing
        "write an ADR about how we deploy to c2",
        "write an ADR about how we release and deploy to c2",
        "root cause analysis: why did the deploy to c2 break memory",
        "run a security audit of how we deploy to c2",
        "production incident: the deploy to c2 took the gate down",
        "write a postmortem for the release we deployed to c2",
        # `deployed` has a route of its own: beside `deploy`, the signal "deployed to c2"
        # matches "deploy to c2" as well, counts it twice and beats the skill it belongs to
        "sev1: the deploy to C1 took memory down",
        "the endpoint returns 404 since the last deploy to C2",
        "run the e2e tests against the last deploy to C2",
        "what is missing before we can deploy to C2?",
        "analyze this code before we deploy to C2",
        "run a memory prefetch before the deploy to C1",
        # one signal each: the deploy routes have the lower priority
        "compare the trade-offs before we deploy to C2",
        "watch the terminal while the image deployed to C2 starts",
        # a fault in something that is deployed
        "plasticos_logistics was deployed to production and now throws an RPC error",
        "the memory service deployed to production returns 403 on writes",
        "the code deployed to production is slow, profile it",
        "the website we deployed to production shows a 500, fix it",
        "document how the gate is deployed to production",
    ],
)
def test_non_release_prompts_do_not_route_here(prompt):
    decision = _route(prompt)
    assert decision is None or decision["primary"] != "l9-release-publication"


def test_memory_prompts_still_route_to_the_memory_skill():
    decision = _route("hydrate l9-graphiti-memory decisions")
    assert decision is not None and decision["primary"] == "l9-graphiti-memory"


# AUDITOR-SECTION-BEGIN (audit of #1837 @cd5789e7cec24ba38ff5c97f8505ae5e72f3550f, auditor
# session_0144YsS4PAADzHenhW2ybtKn). Lane C added the bare word "release" to the route's
# required_any and positive_signals. Prompts that are about a CI job or a workflow named
# release, not a request to cut one, now route here. At main (86db90c8) they routed nowhere.


@pytest.mark.parametrize(
    "prompt",
    [
        "the release job failed in CI, investigate",
        "debug why the release workflow is red on main",
    ],
)
def test_audit_a_ci_investigation_does_not_route_to_the_release_skill(prompt):
    decision = _route(prompt)
    assert decision is None or decision["primary"] != "l9-release-publication", decision


# AUDITOR-SECTION-END
