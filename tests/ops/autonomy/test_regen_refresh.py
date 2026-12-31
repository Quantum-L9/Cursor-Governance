"""regen_refresh: refresh a PR whose only conflict is a regenerated file, and nothing else.

Witness (2026-12-07): #1585, #1575, #1573 and #1556 each conflicted with main only on the
Program Execution digest manifests, and were refreshed by hand: merge main, keep ours,
rerun the generators, validate, push. This is that procedure as a tool, with the
refusals that keep it from resolving anything a generator does not own.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "ops" / "autonomy"))

import regen_refresh as rr  # noqa: E402

REPO = "Quantum-L9/Cursor-Governance"
MANIFEST = "pe/MANIFEST.txt"

GEN = """\
import hashlib, pathlib
root = pathlib.Path("pe")
lines = [f"{p.name} {hashlib.sha256(p.read_bytes()).hexdigest()[:12]}"
         for p in sorted(root.glob("*.py"))]
(root / "MANIFEST.txt").write_text("\\n".join(lines) + f"\\ncount {len(lines)}\\n")
"""
VAL = """\
import hashlib, pathlib, sys
root = pathlib.Path("pe")
lines = [f"{p.name} {hashlib.sha256(p.read_bytes()).hexdigest()[:12]}"
         for p in sorted(root.glob("*.py"))]
want = "\\n".join(lines) + f"\\ncount {len(lines)}\\n"
sys.exit(0 if (root / "MANIFEST.txt").read_text() == want else 1)
"""


def _git(cwd: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(cwd), *args], capture_output=True, text=True, check=True
    ).stdout.strip()


class Origin:
    def __init__(self, tmp_path: Path) -> None:
        self.bare = tmp_path / "Quantum-L9" / "Cursor-Governance.git"
        self.bare.parent.mkdir(parents=True)
        _git(tmp_path, "init", "-q", "--bare", "-b", "main", str(self.bare))
        self.work = tmp_path / "author"
        _git(tmp_path, "clone", "-q", str(self.bare), str(self.work))
        for repo in (self.work,):
            _git(repo, "config", "user.email", "t@example.com")
            _git(repo, "config", "user.name", "t")
        w = self.work
        (w / ".gitattributes").write_text(f"{MANIFEST} merge=l9-generated\n", encoding="utf-8")
        (w / "pe").mkdir()
        (w / "pe" / "a.py").write_text("a = 1\n", encoding="utf-8")
        (w / "pe" / "b.py").write_text("b = 1\n", encoding="utf-8")
        (w / "gen.py").write_text(GEN, encoding="utf-8")
        (w / "val.py").write_text(VAL, encoding="utf-8")
        driver = w / rr.DRIVER
        driver.parent.mkdir(parents=True)
        shutil.copy(ROOT / rr.DRIVER, driver)
        (w / ".gitignore").write_text(".l9/\n", encoding="utf-8")
        self._gen()
        _git(w, "add", ".")
        _git(w, "commit", "-qm", "base")
        _git(w, "push", "-q", "origin", "HEAD:main")
        self.clone = tmp_path / "clone"
        _git(tmp_path, "clone", "-q", str(self.bare), str(self.clone))
        _git(self.clone, "config", "user.email", "t@example.com")
        _git(self.clone, "config", "user.name", "t")

    def _gen(self) -> None:
        subprocess.run([sys.executable, "gen.py"], cwd=self.work, check=True)

    def change(self, branch: str, file: str, text: str, *, start: str = "origin/main") -> str:
        _git(self.work, "fetch", "-q", "origin")
        _git(self.work, "switch", "-q", "-C", branch, start)
        (self.work / file).write_text(text, encoding="utf-8")
        self._gen()
        _git(self.work, "add", ".")
        _git(self.work, "commit", "-qm", branch)
        target = "main" if branch == "main" else branch
        _git(self.work, "push", "-q", "origin", f"HEAD:refs/heads/{target}")
        return _git(self.work, "rev-parse", "HEAD")

    def head(self, branch: str) -> str:
        return _git(self.bare, "rev-parse", f"refs/heads/{branch}")


FAKE = rr.Regenerator(
    name="fake-manifest",
    owns=lambda path: path == MANIFEST,
    commands=(("gen.py",),),
    validators=(("val.py",),),
)


@pytest.fixture
def origin(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Origin:
    # The fixture repos must not inherit the host's git config: a global
    # commit.gpgsign=true routes every fixture commit (and refresh's merge commit)
    # through the host signer, whose failure surfaces as `git commit` exit 128.
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", "/dev/null")
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    made = Origin(tmp_path)
    monkeypatch.setattr(rr, "REGENERATORS", (FAKE,))
    monkeypatch.setattr(rr, "_queued", lambda repo, pr: False)
    return made


def _view(origin: Origin, branch: str, *, repo: str = REPO, state: str = "open") -> Any:
    return lambda r, pr: {
        "state": state,
        "head": {"ref": branch, "sha": origin.head(branch), "repo": {"full_name": repo}},
        "base": {"ref": "main"},
    }


def _diverge(origin: Origin) -> str:
    """A PR and main that both regenerated the manifest: conflict only there."""
    pr_head = origin.change("feature", "pe/a.py", "a = 2\n")
    origin.change("main", "pe/b.py", "b = 2\n")
    return pr_head


def test_a_generated_only_conflict_is_refreshed_and_pushed(origin, monkeypatch) -> None:
    old = _diverge(origin)
    monkeypatch.setattr(rr, "_pull", _view(origin, "feature"))
    report = rr.refresh(REPO, "7", clone=origin.clone)
    assert report.status == "REFRESHED" and report.pushed
    assert report.conflicts == [MANIFEST]
    assert report.changed_generated == [MANIFEST]
    new = origin.head("feature")
    assert new == report.new_head and new != old
    # Fast-forward of the PR head, carrying main, with a manifest of the merged tree.
    _git(origin.clone, "fetch", "-q", "origin")
    _git(origin.clone, "merge-base", "--is-ancestor", old, new)
    _git(origin.clone, "merge-base", "--is-ancestor", "origin/main", new)
    _git(origin.clone, "switch", "-q", "--detach", new)
    assert subprocess.run([sys.executable, "val.py"], cwd=origin.clone).returncode == 0
    assert (origin.clone / "pe" / "a.py").read_text() == "a = 2\n"
    assert (origin.clone / "pe" / "b.py").read_text() == "b = 2\n"


def test_dry_run_pushes_nothing(origin, monkeypatch) -> None:
    old = _diverge(origin)
    monkeypatch.setattr(rr, "_pull", _view(origin, "feature"))
    report = rr.refresh(REPO, "7", clone=origin.clone, dry_run=True)
    assert report.status == "DRY_RUN" and not report.pushed
    assert origin.head("feature") == old


def test_a_clean_pr_is_left_alone(origin, monkeypatch) -> None:
    origin.change("feature", "pe/a.py", "a = 2\n")
    monkeypatch.setattr(rr, "_pull", _view(origin, "feature"))
    assert rr.refresh(REPO, "7", clone=origin.clone).status == "NOTHING_TO_DO"


def test_a_hand_written_conflict_is_refused(origin, monkeypatch) -> None:
    origin.change("feature", "pe/a.py", "a = 2\n")
    origin.change("main", "pe/a.py", "a = 3\n")
    monkeypatch.setattr(rr, "_pull", _view(origin, "feature"))
    with pytest.raises(rr.Refused, match="non-generated"):
        rr.refresh(REPO, "7", clone=origin.clone)


def test_a_queued_pr_is_refused(origin, monkeypatch) -> None:
    _diverge(origin)
    monkeypatch.setattr(rr, "_pull", _view(origin, "feature"))
    monkeypatch.setattr(rr, "_queued", lambda repo, pr: True)
    with pytest.raises(rr.Refused, match="merge queue"):
        rr.refresh(REPO, "7", clone=origin.clone)


def test_a_fork_is_refused(origin, monkeypatch) -> None:
    _diverge(origin)
    monkeypatch.setattr(rr, "_pull", _view(origin, "feature", repo="someone/fork"))
    with pytest.raises(rr.Refused, match="fork"):
        rr.refresh(REPO, "7", clone=origin.clone)


def test_a_conflict_no_generator_owns_is_refused(origin, monkeypatch) -> None:
    _diverge(origin)
    monkeypatch.setattr(rr, "_pull", _view(origin, "feature"))
    monkeypatch.setattr(rr, "REGENERATORS", ())
    with pytest.raises(rr.Refused, match="no generator"):
        rr.refresh(REPO, "7", clone=origin.clone)


def test_a_failing_validator_pushes_nothing(origin, monkeypatch) -> None:
    old = _diverge(origin)
    monkeypatch.setattr(rr, "_pull", _view(origin, "feature"))
    broken = rr.Regenerator(
        name="broken", owns=FAKE.owns, commands=FAKE.commands, validators=(("missing.py",),)
    )
    monkeypatch.setattr(rr, "REGENERATORS", (broken,))
    with pytest.raises(rr.Refused, match="validator"):
        rr.refresh(REPO, "7", clone=origin.clone)
    assert origin.head("feature") == old


@pytest.mark.optional_consumer
def test_the_pe_table_names_all_three_attributed_manifests() -> None:
    attributed = [
        line.split()[0]
        for line in (ROOT / ".gitattributes").read_text(encoding="utf-8").splitlines()
        if "merge=l9-generated" in line and line.startswith("environment/program-execution")
    ]
    assert sorted(attributed) == sorted(rr.PE_MANIFESTS)
    owner = rr._owner
    assert all(owner(path) is not None for path in rr.PE_MANIFESTS)
    assert owner("ops/generated/skill-registry.json").name == "sync-generated-artifacts"
    # Generated elsewhere: never the sync generator's, but its own owner now regenerates it.
    assert owner("docs/decisions/README.md").name == "adr-identity"


def test_an_adr_index_conflict_is_owned_not_refused() -> None:
    """#2160: a conflict on docs/decisions/README.md is regenerated by its owner, not
    resolved by hand."""
    path = "docs/decisions/README.md"
    rr.check_conflicts([path], [path])  # no Refused: generated, and owned
    plan = rr.plan_regenerators([path], [])
    assert [r.name for r in plan] == ["adr-identity"]
    assert plan[0].commands == (("ops/scripts/validate_adr_identity.py", "--write"),)
    assert plan[0].validators == (("ops/scripts/validate_adr_identity.py",),)
    assert rr._owner(path).name != "sync-generated-artifacts"


# --- --catch-up: a clean PR behind its base whose required check never started (#1557) ---


def test_catch_up_merges_the_base_into_a_clean_pr_that_is_behind(origin, monkeypatch) -> None:
    old = origin.change("feature", "pe/a.py", "a = 2\n")
    origin.change("main", "gen.py", "# unrelated\n" + rr_gen_text())
    monkeypatch.setattr(rr, "_pull", _view(origin, "feature"))
    assert rr.refresh(REPO, "7", clone=origin.clone).status == "NOTHING_TO_DO"
    report = rr.refresh(REPO, "7", clone=origin.clone, catch_up=True)
    assert report.status == "REFRESHED" and report.pushed
    new = origin.head("feature")
    _git(origin.clone, "fetch", "-q", "origin")
    _git(origin.clone, "merge-base", "--is-ancestor", old, new)
    _git(origin.clone, "merge-base", "--is-ancestor", "origin/main", new)


def test_catch_up_on_an_up_to_date_pr_does_nothing(origin, monkeypatch) -> None:
    old = origin.change("feature", "pe/a.py", "a = 2\n")
    monkeypatch.setattr(rr, "_pull", _view(origin, "feature"))
    assert rr.refresh(REPO, "7", clone=origin.clone, catch_up=True).status == "NOTHING_TO_DO"
    assert origin.head("feature") == old


def rr_gen_text() -> str:
    return GEN
