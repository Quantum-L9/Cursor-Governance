"""A new admission must not make an admitted bundle unreadable, and must not admit a bad one.

The authority here is a real git repository shaped like Quantum-L9/.github: release records,
decision records, evidence and a projection catalog on main's first-parent history. Only the
release resolver is a stand-in (the newest ADMITTED record at a tip); the walk, the snapshot
checkouts and the edit checks are the real code.
"""

from __future__ import annotations

import subprocess
import sys
import threading
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO))

from tools.authority import prior_release  # noqa: E402
from tools.authority.verify_coding_projection import Unobserved, blob_at, resolve  # noqa: E402

REF = "l9.projection/x@1"
OWNER = "https://github.com/Quantum-L9/.github"


class Authority:
    def __init__(self, root: Path) -> None:
        self.root = root
        root.mkdir()
        self.git("init", "-q", "-b", "main")
        self.git("remote", "add", "origin", OWNER)
        self.write("semantics/projection_profiles.yaml", f"projection_profiles:\n- id: {REF}\n")
        self.cut = self.admit("v1.0.0", law="one")

    def git(self, *args: str) -> str:
        who = ["-c", "user.name=t", "-c", "user.email=t@invalid"]
        return subprocess.run(
            ["git", "-C", str(self.root), *who, *args], check=True, capture_output=True, text=True
        ).stdout.strip()

    def write(self, rel: str, text: str) -> None:
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def commit(self, message: str) -> str:
        self.git("add", "-A")
        self.git("commit", "-qm", message)
        self.git("update-ref", "refs/remotes/origin/main", "HEAD")
        return self.git("rev-parse", "HEAD")

    def admit(self, version: str, law: str) -> str:
        self.write("semantics/law.txt", law)
        self.write(f"docs/semantic-foundation/{version}/README.md", "Status: **ADMITTED**\n")
        self.write(f"docs/adr/ADR-{version[1:]}-admission-of-{version}-x.md", "Accepted\n")
        self.write(f"docs/semantic-foundation/admission-evidence/{version}.json", "{}\n")
        return self.commit(f"admit {version}")


@pytest.fixture
def authority(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Authority:
    monkeypatch.delenv(prior_release.STRICT_ENV, raising=False)
    authority = Authority(tmp_path / "authority")

    def newest(root: Path, tip: str) -> dict[str, str] | None:
        records = authority.git("ls-tree", "--name-only", f"{tip}:docs/semantic-foundation")
        versions = sorted(v for v in records.split() if v.startswith("v"))
        if not versions:
            return None
        path = f"docs/semantic-foundation/{versions[-1]}/README.md"
        added = authority.git("log", "--diff-filter=A", "--format=%H", tip, "--", path)
        return {"release": versions[-1], "commit": added}

    monkeypatch.setattr(prior_release, "_admitted_head", newest)
    return authority


class Verifier:
    """Admits the bundle where main's law equals the law it was cut from, as the real one does."""

    def __init__(self, law: str = "one", otherwise: str = "stale") -> None:
        self.law, self.otherwise = law, otherwise
        self.asked: list[str] = []

    def __call__(self, checkout: Path) -> tuple[str, str]:
        main = resolve(checkout, prior_release.MAIN_REF)
        assert main is not None and main == resolve(checkout, "HEAD")
        self.asked.append(main)
        found = blob_at(checkout, main, "semantics/law.txt")
        assert found is not None
        return ("admitted" if found.decode() == self.law else self.otherwise), found.decode()


def _judge(authority: Authority, judge: Callable, revision: str | None = None):
    return prior_release.judge_at_prior_release(
        authority.root,
        profile_ref=REF,
        bundle_revision=revision or authority.cut,
        judge=judge,
    )


def test_a_new_admission_leaves_the_bundle_admitted_at_the_release_before(
    authority: Authority,
) -> None:
    authority.admit("v1.1.0", law="two")
    found = _judge(authority, Verifier())
    assert found is not None
    prior, verdict = found
    assert (prior.release, prior.behind, verdict) == ("v1.0.0", ("v1.1.0",), "one")
    assert prior.authority_main == authority.cut
    assert "reconcile_projection_bundles.py" in prior.as_dict()["repair"]


def test_several_admissions_before_a_rebuild_are_all_named(authority: Authority) -> None:
    for number, law in enumerate(("two", "three", "four"), start=1):
        authority.admit(f"v1.{number}.0", law=law)
    found = _judge(authority, Verifier())
    assert found is not None
    assert found[0].release == "v1.0.0"
    assert found[0].behind == ("v1.3.0", "v1.2.0", "v1.1.0")


def test_the_operators_authority_checkout_is_not_moved(authority: Authority) -> None:
    head = authority.admit("v1.1.0", law="two")
    assert _judge(authority, Verifier()) is not None
    assert resolve(authority.root, prior_release.MAIN_REF) == head
    assert authority.git("rev-parse", "HEAD") == head


@pytest.mark.parametrize(
    "path",
    [
        "docs/semantic-foundation/v1.0.0/README.md",
        "docs/semantic-foundation/admission-evidence/v1.0.0.json",
        "docs/adr/ADR-1.0.0-admission-of-v1.0.0-x.md",
    ],
)
@pytest.mark.parametrize("removed", [False, True])
def test_an_earlier_release_edited_or_withdrawn_since_is_not_used(
    authority: Authority, path: str, removed: bool
) -> None:
    authority.admit("v1.1.0", law="two")
    if removed:
        (authority.root / path).unlink()
    else:
        authority.write(path, "Status: **WITHDRAWN**\n")
    authority.commit("withdraw v1.0.0")
    verifier = Verifier()
    assert _judge(authority, verifier) is None
    assert verifier.asked == []


def test_a_change_to_another_releases_record_does_not_matter(authority: Authority) -> None:
    authority.write("docs/adr/ADR-9-admission-of-v1.0.01-other.md", "Accepted\n")
    authority.write("docs/adr/ADR-8-admission-of-v11.0.0-other.md", "Accepted\n")
    authority.commit("other records")
    authority.admit("v1.1.0", law="two")
    authority.write("docs/adr/ADR-9-admission-of-v1.0.01-other.md", "edited\n")
    authority.write("docs/adr/ADR-8-admission-of-v11.0.0-other.md", "edited\n")
    authority.commit("edit the other records")
    assert _judge(authority, Verifier()) is not None


def test_a_projection_the_newest_release_removed_is_not_loaded(authority: Authority) -> None:
    authority.write("semantics/projection_profiles.yaml", "projection_profiles: []\n")
    authority.admit("v1.1.0", law="two")
    verifier = Verifier()
    assert _judge(authority, verifier) is None
    assert verifier.asked == []


def test_a_refused_bundle_is_not_asked_about_older_releases(authority: Authority) -> None:
    authority.admit("v1.1.0", law="two")
    authority.admit("v1.2.0", law="three")
    forged = Verifier(law="never admitted", otherwise="refused")
    assert _judge(authority, forged) is None
    assert len(forged.asked) == 1


def test_a_bundle_cut_after_the_earlier_release_stops_the_walk(authority: Authority) -> None:
    newer = authority.admit("v1.1.0", law="two")
    verifier = Verifier(law="unrelated")
    assert _judge(authority, verifier, revision=newer) is None
    assert verifier.asked == []


def test_a_bundle_no_release_admits_ends_the_walk(authority: Authority) -> None:
    authority.admit("v1.1.0", law="two")
    authority.admit("v1.2.0", law="three")
    assert _judge(authority, Verifier(law="never admitted")) is None


def test_strict_activation_accepts_only_the_newest_release(
    authority: Authority, monkeypatch: pytest.MonkeyPatch
) -> None:
    authority.admit("v1.1.0", law="two")
    monkeypatch.setenv(prior_release.STRICT_ENV, "1")
    assert _judge(authority, Verifier()) is None


def test_no_authority_checkout_is_never_admitted() -> None:
    assert (
        prior_release.judge_at_prior_release(
            None, profile_ref=REF, bundle_revision="0" * 40, judge=Verifier()
        )
        is None
    )


def test_an_unreadable_authority_is_reported_not_swallowed(
    authority: Authority, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(_root: Path, _tip: str) -> None:
        raise ValueError("resolver unavailable")

    authority.admit("v1.1.0", law="two")
    monkeypatch.setattr(prior_release, "_admitted_head", broken)
    with pytest.raises(Unobserved, match="ValueError: resolver unavailable"):
        _judge(authority, Verifier())


def test_parallel_projections_read_the_resolver_one_at_a_time(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Its import state is process-wide: read from two threads it fails now and then, and one
    # projection of an otherwise working mode was refused.
    inside, most, guard = 0, 0, threading.Lock()

    class Resolver:
        @staticmethod
        def resolve_admitted_head(_root: Path, _tip: str) -> None:
            nonlocal inside, most
            with guard:
                inside += 1
                most = max(most, inside)
            time.sleep(0.01)
            with guard:
                inside -= 1

    monkeypatch.setattr(prior_release, "_verifier", lambda: Resolver)
    with ThreadPoolExecutor(8) as pool:
        list(pool.map(lambda _: prior_release._admitted_head(Path("."), "tip"), range(16)))
    assert most == 1
