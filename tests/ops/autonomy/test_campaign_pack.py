"""G27: a lane spec counts only once it is published on origin.

Fixtures are synthesised: a throwaway local git repository whose origin URL names a made-up
repository, and a fake origin client. Nothing here reads the network.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))

import campaign_pack as cp  # noqa: E402

GH = "acme/widgets"
SPEC = "docs/lanes/X_EXAMPLE.md"


class FakeOrigin:
    """Origin holds ``pushed`` commits and, at each, the paths in ``paths[sha]``."""

    def __init__(self, paths: dict[str, set[str]] | None = None, error: Exception | None = None):
        self.paths = paths or {}
        self.error = error
        self.calls: list[tuple[str, ...]] = []

    def has_commit(self, repo: str, sha: str) -> bool:
        self.calls.append(("commit", repo, sha))
        if self.error:
            raise self.error
        return repo == GH and sha in self.paths

    def has_path(self, repo: str, path: str, sha: str) -> bool:
        self.calls.append(("path", repo, path, sha))
        if self.error:
            raise self.error
        return path in self.paths.get(sha, set())


def _git(cwd: Path, *args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=cwd, check=True, capture_output=True, text=True
    ).stdout.strip()


@pytest.fixture
def checkout(tmp_path: Path) -> Path:
    root = tmp_path / "widgets"
    root.mkdir()
    _git(root, "init", "-q", "-b", "main")
    _git(root, "config", "user.email", "builder@example.invalid")
    _git(root, "config", "user.name", "builder")
    _git(root, "remote", "add", "origin", f"https://github.com/{GH}.git")
    spec = root / SPEC
    spec.parent.mkdir(parents=True)
    spec.write_text("# Lane X\n\n## Acceptance\n- refuses an unpublished spec\n", "utf-8")
    _git(root, "add", SPEC)
    _git(root, "commit", "-q", "-m", "spec")
    return root


def _head(root: Path) -> str:
    return _git(root, "rev-parse", "HEAD")


def test_a_pushed_clean_spec_resolves_to_repo_path_and_commit(checkout: Path) -> None:
    sha = _head(checkout)
    result = cp.resolve(SPEC, workspace=checkout, client=FakeOrigin({sha: {SPEC}}))
    assert result == cp.PackSpec(GH, SPEC, sha)
    assert result.ref == f"{GH}:{SPEC}@{sha}"
    assert cp.describe(result)["status"] == "PUBLISHED"


def test_the_cited_commit_is_the_last_one_that_touched_the_spec(checkout: Path) -> None:
    spec_commit = _head(checkout)
    (checkout / "other.txt").write_text("unrelated\n", "utf-8")
    _git(checkout, "add", "other.txt")
    _git(checkout, "commit", "-q", "-m", "later, unrelated")
    result = cp.resolve(SPEC, workspace=checkout, client=FakeOrigin({spec_commit: {SPEC}}))
    assert isinstance(result, cp.PackSpec) and result.commit == spec_commit


def test_an_absolute_or_nested_path_resolves_the_same(checkout: Path) -> None:
    sha = _head(checkout)
    origin = FakeOrigin({sha: {SPEC}})
    assert cp.resolve(checkout / SPEC, workspace=checkout, client=origin) == cp.PackSpec(
        GH, SPEC, sha
    )
    nested = checkout / "docs"
    assert cp.resolve("lanes/X_EXAMPLE.md", workspace=nested, client=origin) == cp.PackSpec(
        GH, SPEC, sha
    )


def test_a_commit_not_on_origin_is_unpublished(checkout: Path) -> None:
    result = cp.resolve(SPEC, workspace=checkout, client=FakeOrigin({}))
    assert isinstance(result, cp.Unpublished) and result.reason == "SPEC_NOT_PUSHED"


def test_a_pushed_commit_without_the_path_is_unpublished(checkout: Path) -> None:
    sha = _head(checkout)
    result = cp.resolve(SPEC, workspace=checkout, client=FakeOrigin({sha: set()}))
    assert isinstance(result, cp.Unpublished) and result.reason == "SPEC_NOT_AT_COMMIT"


def test_local_edits_are_unpublished_even_when_the_commit_is_pushed(checkout: Path) -> None:
    sha = _head(checkout)
    (checkout / SPEC).write_text("# Lane X, edited only here\n", "utf-8")
    result = cp.resolve(SPEC, workspace=checkout, client=FakeOrigin({sha: {SPEC}}))
    assert isinstance(result, cp.Unpublished) and result.reason == "SPEC_MODIFIED"


def test_an_untracked_spec_is_unpublished(checkout: Path) -> None:
    scratch = checkout / "docs" / "lanes" / "SCRATCH.md"
    scratch.write_text("only in the scratchpad\n", "utf-8")
    result = cp.resolve(scratch, workspace=checkout, client=FakeOrigin({_head(checkout): {SPEC}}))
    assert isinstance(result, cp.Unpublished) and result.reason == "SPEC_UNTRACKED"


def test_a_missing_spec_is_unpublished(checkout: Path) -> None:
    result = cp.resolve("docs/lanes/NOPE.md", workspace=checkout, client=FakeOrigin())
    assert isinstance(result, cp.Unpublished) and result.reason == "SPEC_MISSING"


def test_a_path_outside_the_checkout_is_unpublished(checkout: Path, tmp_path: Path) -> None:
    outside = tmp_path / "elsewhere.md"
    outside.write_text("x\n", "utf-8")
    result = cp.resolve(outside, workspace=checkout, client=FakeOrigin())
    assert isinstance(result, cp.Unpublished) and result.reason == "SPEC_OUTSIDE_CHECKOUT"


def test_a_workspace_that_is_not_a_checkout_is_unpublished(tmp_path: Path) -> None:
    plain = tmp_path / "plain"
    plain.mkdir()
    (plain / "SPEC.md").write_text("x\n", "utf-8")
    result = cp.resolve("SPEC.md", workspace=plain, client=FakeOrigin())
    assert isinstance(result, cp.Unpublished) and result.reason == "NOT_A_CHECKOUT"


def test_an_unreadable_origin_is_never_published(checkout: Path) -> None:
    result = cp.resolve(SPEC, workspace=checkout, client=FakeOrigin(error=RuntimeError("HTTP 502")))
    assert isinstance(result, cp.Unpublished) and result.reason == "ORIGIN_UNREADABLE"


def test_an_unknown_origin_repository_is_unpublished(checkout: Path) -> None:
    _git(checkout, "remote", "remove", "origin")
    result = cp.resolve(SPEC, workspace=checkout, client=FakeOrigin({_head(checkout): {SPEC}}))
    assert isinstance(result, cp.Unpublished) and result.reason == "REPO_UNKNOWN"


def test_an_explicit_repo_overrides_the_remote(checkout: Path) -> None:
    sha = _head(checkout)
    result = cp.resolve(
        SPEC, workspace=checkout, client=FakeOrigin({sha: {SPEC}}), repo="acme/other"
    )
    assert isinstance(result, cp.Unpublished) and result.reason == "SPEC_NOT_PUSHED"


@pytest.mark.parametrize(
    ("url", "repo"),
    [
        ("https://github.com/acme/widgets.git", "acme/widgets"),
        ("git@github.com:acme/widgets.git", "acme/widgets"),
        ("http://proxy@127.0.0.1:9/git/acme/widgets", "acme/widgets"),
    ],
)
def test_origin_repo_reads_the_remote(url: str, repo: str) -> None:
    assert cp.origin_repo(Path("."), lambda _cwd, _args: (0, url + "\n")) == repo


# --- check / parse_ref -----------------------------------------------------------------------

SHA = "d" * 40


def test_check_verifies_a_cited_ref() -> None:
    origin = FakeOrigin({SHA: {SPEC}})
    assert cp.check(GH, SPEC, SHA, origin) == cp.PackSpec(GH, SPEC, SHA)
    assert isinstance(cp.check(GH, "docs/other.md", SHA, origin), cp.Unpublished)


@pytest.mark.parametrize(
    ("repo", "path", "sha"),
    [
        ("widgets", SPEC, SHA),
        (GH, SPEC, "d" * 12),
        (GH, "../outside.md", SHA),
        (GH, "/abs/spec.md", SHA),
        (GH, "docs/./lanes/X.md", SHA),
    ],
)
def test_check_refuses_a_malformed_ref_before_any_read(repo: str, path: str, sha: str) -> None:
    origin = FakeOrigin(error=AssertionError("must not be read"))
    result = cp.check(repo, path, sha, origin)
    assert isinstance(result, cp.Unpublished) and result.reason == "SPEC_REF_MALFORMED"
    assert origin.calls == []


def test_parse_ref_reads_the_citation_form() -> None:
    assert cp.parse_ref(f"{GH}:{SPEC}@{SHA}") == (GH, SPEC, SHA)
    for bad in (f"{GH}:{SPEC}", f"{SPEC}@{SHA}", f"{GH}:../x.md@{SHA}", f"{GH}:{SPEC}@{'D' * 40}"):
        assert cp.parse_ref(bad) is None, bad


# --- the default REST client -----------------------------------------------------------------


def test_the_rest_client_maps_404_to_absent_and_other_errors_to_unreadable() -> None:
    seen: list[list[str]] = []

    def run(args: list[str]) -> tuple[int, str, str]:
        seen.append(args)
        if args[-1].startswith(f"repos/{GH}/commits/"):
            return 0, "", ""
        if "contents/docs/lanes/X_EXAMPLE.md?ref=" in args[-1]:
            return 1, "", "gh: Not Found (HTTP 404)"
        return 1, "", "gh: Bad Gateway (HTTP 502)"

    client = cp.GhRestOrigin(run=run)
    assert client.has_commit(GH, SHA) is True
    assert client.has_path(GH, SPEC, SHA) is False
    with pytest.raises(RuntimeError):
        client.has_path(GH, "docs/other.md", SHA)
    assert all(args[0] == "api" and "graphql" not in args for args in seen)
