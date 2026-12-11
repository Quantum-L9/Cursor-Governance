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


# --- cto_campaign: no lane registration or launch without a published spec ------------------

import cto_campaign  # noqa: E402


def _campaign(checkout: Path) -> Path:
    cto_campaign.init_campaign(
        checkout,
        campaign="c1",
        cto_session="session_cto",
        repos=[GH],
        train=None,
        cadence_min=20,
        force=False,
    )
    return checkout


def _register(checkout: Path, origin: FakeOrigin, **kwargs: object) -> dict:
    base: dict = {
        "agent": "b1",
        "session": "session_b1",
        "lane": "X",
        "state": None,
        "prs": None,
        "repo": None,
        "origin": origin,
    }
    base.update(kwargs)
    return cto_campaign.pool_set(checkout, **base)


def test_a_lane_registered_with_a_published_spec_records_it(checkout: Path) -> None:
    ws = _campaign(checkout)
    sha = _head(checkout)
    entry = _register(ws, FakeOrigin({sha: {SPEC}}), spec=SPEC)
    assert entry["spec"] == {"repo": GH, "path": SPEC, "commit": sha}
    assert cto_campaign.load_campaign(ws)["pool"][0]["spec"]["commit"] == sha


@pytest.mark.parametrize("pushed", [False, True], ids=["not-pushed", "pushed-but-edited"])
def test_a_lane_with_an_unpublished_spec_is_refused(checkout: Path, pushed: bool) -> None:
    ws = _campaign(checkout)
    sha = _head(checkout)
    if pushed:
        (checkout / SPEC).write_text("edited only in the scratchpad\n", "utf-8")
    origin = FakeOrigin({sha: {SPEC}} if pushed else {})
    with pytest.raises(cto_campaign.CampaignError, match="not published"):
        _register(ws, origin, spec=SPEC)
    assert cto_campaign.load_campaign(ws)["pool"] == []


def test_a_lane_without_any_spec_is_refused(checkout: Path) -> None:
    ws = _campaign(checkout)
    with pytest.raises(cto_campaign.CampaignError, match="no published pack spec"):
        _register(ws, FakeOrigin())
    assert cto_campaign.load_campaign(ws)["pool"] == []


def test_launching_a_lane_needs_its_spec(checkout: Path) -> None:
    ws = _campaign(checkout)
    sha = _head(checkout)
    _register(ws, FakeOrigin({sha: {SPEC}}), spec=SPEC)
    entry = cto_campaign.lane_set(ws, lane="X", state="working", prs=None, add_prs=[])
    assert entry["state"] == "working"
    # A lane change drops the old lane's spec, so the new lane needs its own.
    with pytest.raises(cto_campaign.CampaignError, match="no published pack spec"):
        _register(ws, FakeOrigin(), lane="Y")


def test_an_idle_agent_without_a_lane_needs_no_spec(checkout: Path) -> None:
    ws = _campaign(checkout)
    entry = _register(ws, FakeOrigin(), lane="", state="idle")
    assert entry["lane"] is None and "spec" not in entry


def test_the_cli_refuses_an_unpublished_spec(
    checkout: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    ws = _campaign(checkout)
    monkeypatch.setattr(cto_campaign.campaign_pack, "GhRestOrigin", lambda: FakeOrigin())
    argv = ["--workspace", str(ws), "pool", "set", "--agent", "b1", "--session", "s"]
    assert cto_campaign.main([*argv, "--lane", "X", "--spec", SPEC]) == 1
    assert "SPEC_NOT_PUSHED" in capsys.readouterr().err


# --- audit_verdict: a verdict must cite its published lane spec -----------------------------

import json  # noqa: E402
import re  # noqa: E402

import audit_verdict as av  # noqa: E402

HEAD = "a" * 40
SPEC_SHA = "e" * 40
PR = 7

# --- verified skill evidence for accepted PASS fixtures (CTO REMEDIATE 1920) -------------------
# A PASS is accepted only with verified l9-pr-audit skill evidence. No genuine bundle can conclude
# NO_FINDINGS until the Bind coordinate F-AUD-DCB is admitted, so these PASS fixtures cite a
# marked synthetic NO_FINDINGS document. Only that marked document skips the skill's re-derivation;
# presence, digest, subject and outcome are still checked. Removal trigger: F-AUD-DCB admitted.
SYNTHETIC_MARK = "l9-test-synthetic-no-findings"
EVIDENCE_COMMIT = "9" * 40
EVIDENCE_DIGEST = "8" * 64
_SYNTHETIC_PATH = re.compile(r"evidence/pr-(?P<pr>[0-9]+)/(?P<head>[0-9a-f]{40})/swarm-audit\.json")


def _evidence_line(pr: int, head: str) -> str:
    return (
        f"Audit evidence: {GH}:evidence/pr-{pr}/{head}/swarm-audit.json@{EVIDENCE_COMMIT} "
        f"sha256:{EVIDENCE_DIGEST}"
    )


class _SyntheticOrigin:
    def __init__(self, fallback: object) -> None:
        self.fallback = fallback

    def file_bytes(self, repo: str, sha: str, path: str) -> bytes | None:
        match = _SYNTHETIC_PATH.fullmatch(path)
        if sha == EVIDENCE_COMMIT and match:
            return json.dumps(
                {
                    "fixture": SYNTHETIC_MARK,
                    "repository": repo,
                    "pr_number": int(match["pr"]),
                    "head_sha": match["head"],
                    "evidence_binding": {"files": {}, "digest": EVIDENCE_DIGEST},
                    "conclusion": {"outcome": "NO_FINDINGS", "findings": [], "blockers": []},
                }
            ).encode()
        return None if self.fallback is None else self.fallback.file_bytes(repo, sha, path)


@pytest.fixture(autouse=True)
def _synthetic_skill_evidence(monkeypatch: pytest.MonkeyPatch) -> None:
    real_skill = av._swarm_audit()

    class Skill:
        @staticmethod
        def verify(root: Path) -> list[str]:
            doc = json.loads((root / "swarm-audit.json").read_text())
            return [] if doc.get("fixture") == SYNTHETIC_MARK else real_skill.verify(root)

    def reader_for(client: object, reader: object) -> object:
        fallback = reader if reader is not None else client
        return _SyntheticOrigin(
            fallback if callable(getattr(fallback, "file_bytes", None)) else None
        )

    monkeypatch.setattr(av, "_reader_for", reader_for)
    monkeypatch.setattr(av, "_swarm_audit", lambda: Skill)


class VerdictOrigin(FakeOrigin):
    """A verdict client (live head + comments) that is also an origin client."""

    def __init__(self, comments: list[dict], paths: dict[str, set[str]]) -> None:
        super().__init__(paths)
        self.comments = comments

    def pull_head(self, repo: str, pr: int) -> str:
        return HEAD

    def issue_comments(self, repo: str, pr: int) -> list[dict]:
        return self.comments


def _verdict_comment(spec_line: str | None) -> dict:
    body = (
        f"AUDIT PASS {GH}#{PR}@{HEAD}\n\nAuditor: session_auditorEXAMPLE\n"
        f"Required CI at {HEAD}: 6/6 success\n{_evidence_line(PR, HEAD)}\n"
    )
    if spec_line is not None:
        body += f"{spec_line}\n"
    return {
        "id": 501,
        "created_at": "2030-01-01T00:00:00Z",
        "issue_url": f"https://api.github.com/repos/{GH}/issues/{PR}",
        "body": body,
    }


def test_a_verdict_citing_its_published_spec_verifies() -> None:
    client = VerdictOrigin(
        [_verdict_comment(f"Lane spec: {GH}:{SPEC}@{SPEC_SHA}")], {SPEC_SHA: {SPEC}}
    )
    record = av.verify(GH, PR, HEAD, client)
    assert isinstance(record, av.VerdictRecord), record
    assert record.to_dict()["lane_spec"] == {"repo": GH, "path": SPEC, "commit": SPEC_SHA}
    av.validate_record(record.to_dict())


@pytest.mark.parametrize(
    ("spec_line", "paths", "reason"),
    [
        (None, {SPEC_SHA: {SPEC}}, "LANE_SPEC_MISSING"),
        (f"Lane spec: {GH}:{SPEC}@{SPEC_SHA}", {}, "LANE_SPEC_UNPUBLISHED"),
        (f"Lane spec: {GH}:docs/other.md@{SPEC_SHA}", {SPEC_SHA: {SPEC}}, "LANE_SPEC_UNPUBLISHED"),
    ],
    ids=["missing", "commit-not-on-origin", "path-not-at-commit"],
)
def test_a_verdict_without_a_published_spec_is_refused(
    spec_line: str | None, paths: dict[str, set[str]], reason: str
) -> None:
    client = VerdictOrigin([_verdict_comment(spec_line)], paths)
    result = av.verify(GH, PR, HEAD, client)
    assert isinstance(result, av.Refusal) and result.reason == reason, result


@pytest.mark.parametrize(
    "spec_line",
    [
        f"Lane spec: {SPEC}@{SPEC_SHA}",
        f"Lane spec: {GH}:{SPEC}@abc1234",
        f"Lane spec: {GH}:../outside.md@{SPEC_SHA}",
        f"Lane spec: {GH}:{SPEC}@{SPEC_SHA}\nLane spec: {GH}:{SPEC}@{SPEC_SHA}",
    ],
    ids=["no-repo", "short-sha", "escapes", "twice"],
)
def test_a_malformed_lane_spec_line_is_refused(spec_line: str) -> None:
    result = av.parse_comment(_verdict_comment(spec_line))
    assert isinstance(result, av.Refusal) and result.reason == "LANE_SPEC_MALFORMED", result


def test_an_explicit_origin_client_is_used_when_given() -> None:
    client = VerdictOrigin([_verdict_comment(f"Lane spec: {GH}:{SPEC}@{SPEC_SHA}")], {})
    record = av.verify(GH, PR, HEAD, client, origin=FakeOrigin({SPEC_SHA: {SPEC}}))
    assert isinstance(record, av.VerdictRecord), record
