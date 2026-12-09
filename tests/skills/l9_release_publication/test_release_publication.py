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


def test_skill_states_the_three_runner_preconditions_with_their_sources():
    section = SKILL.split("## Preconditions", 1)[1].split("\n## ", 1)[0]
    assert "before the first `l9 release`" in section
    assert "lifecycle: current" in section
    assert "semantics/repository_registry.yaml" in section
    assert "tools.l9_release.runner members" in FENCES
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
    """Addendum (a): no DISPATCH=1 or tag without a passing DRY_RUN=1 at the same main tip."""
    assert "**Trial run (mandatory).**" in SKILL
    assert (
        "No `DISPATCH=1`, and no tag, without a passing trial run at the same `main` tip" in SKILL
    )
    assert "its output is quoted in the report" in SKILL
    assert FENCES.index("DRY_RUN=1") < FENCES.index("DISPATCH=1")


def test_python_312_requirement_is_cited_to_core():
    """Addendum (b): the 3.12 requirement names its source in Core, at the pinned revision."""
    section = SKILL.split("## Python 3.12 and the container", 1)[1].split("\n## ", 1)[0]
    assert "**Python 3.12**" in section
    assert ".github/workflows/release-runner.yml" in section
    assert 'python-version: "3.12"' in section
    pin = json.loads((ROOT / "ops" / "config" / "release-core.json").read_text(encoding="utf-8"))
    assert pin["repository"] == "Quantum-L9/l9-ci-core"
    assert pin["revision"][:8] in section


def test_dry_run_executes_in_a_python_312_container_never_on_the_host():
    """Addendum (c): exact docker command, digest-pinned image, BLOCKED without Docker."""
    assert 'docker_sandbox.py" ensure --core-ref "$CORE_REV"' in FENCES
    trial = FENCES.split("# Trial run", 1)[1].split("\n\n", 1)[0]
    assert trial.lstrip().splitlines()[1].startswith("docker run --rm")
    assert '-v "$WS:$WS"' in trial and '-v "$GOV:$GOV:ro"' in trial
    assert "DRY_RUN=1" in trial
    assert "pinned by registry digest" in SKILL
    assert "**BLOCKED**" in SKILL
    assert "Never fall back to the host Python" in SKILL
