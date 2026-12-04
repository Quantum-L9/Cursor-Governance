"""validate_cited_commits must refuse a cited commit origin does not carry.

Every test builds a real repository with a real bare "origin" and pushes to
it, so reachability is decided by git, not by a mock of git. Each protection
is proved in both directions: the reachable citation passes, the unpublished
one fails.
"""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[3] / "ops" / "scripts" / "validate_cited_commits.py"


def _load():
    spec = importlib.util.spec_from_file_location("validate_cited_commits", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


validator = _load()

ENV = {
    "GIT_AUTHOR_NAME": "t",
    "GIT_AUTHOR_EMAIL": "t@example.invalid",
    "GIT_COMMITTER_NAME": "t",
    "GIT_COMMITTER_EMAIL": "t@example.invalid",
    "GIT_CONFIG_GLOBAL": "/dev/null",
    "GIT_CONFIG_NOSYSTEM": "1",
}


def git(repo: Path, *args: str, stdin: bytes | None = None) -> str:
    out = subprocess.run(
        ["git", "-C", str(repo), *args],
        input=stdin,
        capture_output=True,
        check=True,
        env={**os.environ, **ENV},
    )
    return out.stdout.decode().strip()


def commit(repo: Path, name: str) -> str:
    (repo / name).write_text(name + "\n", encoding="utf-8")
    git(repo, "add", name)
    git(repo, "commit", "-q", "-m", name)
    return git(repo, "rev-parse", "HEAD")


@pytest.fixture()
def repo(tmp_path: Path) -> Path:
    """A clone whose main is on origin, plus one local-only commit on `local`."""
    origin = tmp_path / "origin.git"
    work = tmp_path / "work"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(origin)], check=True)
    subprocess.run(["git", "init", "-q", "-b", "main", str(work)], check=True)
    git(work, "remote", "add", "origin", str(origin))
    commit(work, "published.txt")
    git(work, "push", "-q", "origin", "main")
    git(work, "fetch", "-q", "origin")
    git(work, "switch", "-q", "-c", "local")
    commit(work, "unpublished.txt")
    git(work, "switch", "-q", "main")
    return work


def published(repo: Path) -> str:
    return git(repo, "rev-parse", "origin/main")


def unpublished(repo: Path) -> str:
    return git(repo, "rev-parse", "local")


def doc(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "evidence.md"
    path.write_text(text, encoding="utf-8")
    return path


def run(repo: Path, *files: Path, refs: tuple[str, ...] = ()) -> tuple[int, dict]:
    argv = [str(f) for f in files] + ["--repo", str(repo), "--json"]
    for ref in refs:
        argv += ["--evidence-ref", ref]
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = validator.main(argv)
    return code, json.loads(buf.getvalue())


def test_reachable_commit_passes(repo: Path, tmp_path: Path) -> None:
    sha = published(repo)
    code, out = run(repo, doc(tmp_path, f"Merged at {sha[:12]} and {sha}.\n"))
    assert code == 0, out
    assert out["verdict"] == "PASS"
    assert out["stats"]["commits"] == 2


def test_unreachable_commit_fails_with_file_line_and_full_sha(repo: Path, tmp_path: Path) -> None:
    sha = unpublished(repo)
    path = doc(tmp_path, "intro\n\nTests ran at " + sha[:7] + ".\n")
    code, out = run(repo, path)
    assert code == 1
    assert out["verdict"] == "FAIL"
    [finding] = out["findings"]
    assert finding == {
        "path": str(path),
        "line": 3,
        "token": sha[:7],
        "sha": sha,
        "status": "unreachable",
        "detail": finding["detail"],
    }


def test_text_output_names_file_line_and_sha(repo: Path, tmp_path: Path, capsys) -> None:
    sha = unpublished(repo)
    path = doc(tmp_path, f"see {sha}\n")
    assert validator.main([str(path), "--repo", str(repo)]) == 1
    assert f"{path}:1: {sha} ({sha}) unreachable" in capsys.readouterr().out


def test_container_local_on_same_line_passes(repo: Path, tmp_path: Path) -> None:
    sha = unpublished(repo)
    code, out = run(repo, doc(tmp_path, f"Built at {sha[:9]} (container-local).\n"))
    assert code == 0, out
    assert out["stats"]["container_local"] == 1


def test_container_local_on_another_line_does_not_exempt(repo: Path, tmp_path: Path) -> None:
    sha = unpublished(repo)
    code, out = run(repo, doc(tmp_path, f"container-local notes follow\nBuilt at {sha[:9]}.\n"))
    assert code == 1
    assert out["findings"][0]["line"] == 2


def test_non_commit_hex_passes(repo: Path, tmp_path: Path) -> None:
    blob = git(repo, "rev-parse", "HEAD:published.txt")
    tree = git(repo, "rev-parse", "HEAD^{tree}")
    text = f"blob {blob}\ntree {tree[:10]}\ncolor #deadbee and id 0123456789abcdef\n"
    code, out = run(repo, doc(tmp_path, text))
    assert code == 0, out
    assert out["stats"]["commits"] == 0
    assert out["stats"]["skipped_non_commit"] == 4


def test_digest_and_identifier_hex_are_not_tokens(repo: Path, tmp_path: Path) -> None:
    sha = unpublished(repo)
    text = f"sha256:{'a' * 64}\nname_{sha[:8]} and {sha[:8]}_x\n"
    code, out = run(repo, doc(tmp_path, text))
    assert code == 0, out
    assert out["stats"]["tokens"] == 0


def test_evidence_ref_makes_commit_reachable(repo: Path, tmp_path: Path) -> None:
    sha = unpublished(repo)
    path = doc(tmp_path, f"evidence {sha}\n")
    assert run(repo, path)[0] == 1
    code, out = run(repo, path, refs=("refs/heads/local",))
    assert code == 0, out


def test_unresolvable_evidence_ref_is_unresolved(repo: Path, tmp_path: Path) -> None:
    code, out = run(repo, doc(tmp_path, "nothing\n"), refs=("refs/evidence/missing",))
    assert code == 2
    assert out["verdict"] == "UNRESOLVED"


def test_no_origin_ref_is_unresolved_not_pass(tmp_path: Path) -> None:
    work = tmp_path / "lonely"
    subprocess.run(["git", "init", "-q", "-b", "main", str(work)], check=True)
    sha = commit(work, "a.txt")
    code, out = run(work, doc(tmp_path, f"{sha}\n"))
    assert code == 2
    assert "reachability cannot be established" in out["error"]


def test_missing_file_is_unresolved(repo: Path, tmp_path: Path) -> None:
    code, out = run(repo, tmp_path / "absent.md")
    assert code == 2
    assert out["verdict"] == "UNRESOLVED"


def test_not_a_repository_is_unresolved(tmp_path: Path) -> None:
    plain = tmp_path / "plain"
    plain.mkdir()
    code, _ = run(plain, doc(tmp_path, "x\n"))
    assert code == 2


def _colliding_commits(repo: Path) -> list[str]:
    """Write orphan-chain commits until two share a 7-hex prefix; return them.

    Content is fixed (timestamps included), so the collision is deterministic.
    """
    parts = []
    for i in range(40000):
        msg = f"c{i}\n".encode()
        parts.append(
            b"commit refs/heads/bulk\nmark :%d\ncommitter T <t@t> 0 +0000\ndata %d\n%s\n"
            % (i + 1, len(msg), msg)
        )
    marks = repo / ".git" / "bulk-marks"
    git(repo, "fast-import", "--quiet", f"--export-marks={marks}", stdin=b"".join(parts))
    by_prefix: dict[str, list[str]] = {}
    for line in marks.read_text(encoding="utf-8").splitlines():
        sha = line.split()[1]
        by_prefix.setdefault(sha[:7], []).append(sha)
    collisions = [shas for shas in by_prefix.values() if len(shas) > 1]
    assert collisions, "fixture produced no 7-hex collision"
    return collisions[0]


def test_ambiguous_short_sha_is_reported_not_crashed(repo: Path, tmp_path: Path) -> None:
    pair = _colliding_commits(repo)
    prefix = pair[0][:7]
    code, out = run(repo, doc(tmp_path, f"ran at {prefix}\n"))
    assert code == 1
    [finding] = out["findings"]
    assert finding["status"] == "ambiguous"
    assert finding["sha"] is None
    for sha in pair:
        assert sha in finding["detail"]


def test_full_clone_reports_not_shallow(repo: Path, tmp_path: Path) -> None:
    code, out = run(repo, doc(tmp_path, "x\n"))
    assert code == 0
    assert out["stats"]["shallow"] == 0


def test_hex_branch_name_is_not_an_object_id(repo: Path, tmp_path: Path) -> None:
    """A branch spelled like a short SHA must neither hide nor stand in for a commit."""
    hidden = unpublished(repo)
    git(repo, "branch", "cafe123", hidden)
    code, out = run(repo, doc(tmp_path, "evidence at cafe123\n"))
    assert code == 0, out
    assert out["stats"]["commits"] == 0
    prefix = published(repo)[:9]
    git(repo, "branch", prefix, hidden)
    code, out = run(repo, doc(tmp_path, f"merged at {prefix}\n"))
    assert code == 0, out
    assert out["stats"]["commits"] == 1


def test_line_numbers_count_newlines_only(repo: Path, tmp_path: Path) -> None:
    sha = unpublished(repo)
    path = tmp_path / "evidence.md"
    path.write_bytes(f"a\fb\x0bc\x1cd e\u0085f\r\nsee {sha}\n".encode())
    code, out = run(repo, path)
    assert code == 1
    assert out["findings"][0]["line"] == 2


def test_negated_container_local_does_not_exempt(repo: Path, tmp_path: Path) -> None:
    sha = unpublished(repo)
    for line in (
        f"{sha} is NOT container-local",
        f"{sha} non-container-local",
        f"{sha} never container-local",
    ):
        code, _ = run(repo, doc(tmp_path, line + "\n"))
        assert code == 1, line
    code, out = run(repo, doc(tmp_path, f"{sha} (container-local)\n"))
    assert code == 0, out
