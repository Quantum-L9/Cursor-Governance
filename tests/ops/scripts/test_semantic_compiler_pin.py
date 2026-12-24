"""l9-semantic-compiler installs at the exact consumer pin, fail closed (#931, lane D2-ENV).

The pin is read from the committed bundle locks, never written; the installed tree is the
pinned commit, never the source checkout's HEAD. ``uv`` is a stub on PATH that records the
tree it was asked to install, so no network or real build is involved.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "scripts"))

import semantic_compiler_pin as scp  # noqa: E402

BOOTSTRAP = REPO / "ops" / "scripts" / "bootstrap_agent_environment.sh"

FAKE_UV = r"""#!/usr/bin/env bash
# venv <path> | pip install --python <py> <tree>
set -eu
if [ "$1" = venv ]; then
  dest="${@: -1}"; mkdir -p "$dest/bin"; : > "$dest/bin/python"; exit 0
fi
tree="${@: -1}"; py="$5"; bin="$(dirname "$py")"
[ -f "$tree/pyproject.toml" ] || { echo "no project in $tree" >&2; exit 1; }
cp "$tree/MARKER" "$bin/../installed-marker"
if grep -q 'entry = true' "$tree/pyproject.toml"; then
  printf '#!/bin/sh\necho compiler\n' > "$bin/l9-semantic-compiler"
  chmod +x "$bin/l9-semantic-compiler"
fi
"""


def _git(root: Path, *args: str) -> str:
    env = {
        "PATH": os.environ["PATH"],
        "HOME": str(root),
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": "/dev/null",
        "GIT_AUTHOR_NAME": "Fixture",
        "GIT_AUTHOR_EMAIL": "fixture@example.invalid",
        "GIT_COMMITTER_NAME": "Fixture",
        "GIT_COMMITTER_EMAIL": "fixture@example.invalid",
    }
    return subprocess.run(
        ["git", "-C", str(root), *args], env=env, check=True, capture_output=True, text=True
    ).stdout.strip()


def _commit(source: Path, marker: str, *, entry: bool = True) -> str:
    (source / "MARKER").write_text(marker, encoding="utf-8")
    (source / "pyproject.toml").write_text(f"[fixture]\nentry = {str(entry).lower()}\n")
    _git(source, "add", ".")
    _git(source, "commit", "-qm", marker)
    return _git(source, "rev-parse", "HEAD")


def _locks(repo: Path, *revisions: str, version: str = "0.10.0") -> None:
    for index, revision in enumerate(revisions):
        lock = repo / "generated" / "governance" / f"bundle_{index}" / "bundle.lock.json"
        lock.parent.mkdir(parents=True)
        lock.write_text(
            json.dumps(
                {
                    "producer": {
                        "compiler": "l9-semantic-compiler",
                        "repository": scp.PRODUCER_REPOSITORY,
                        "revision": revision,
                        "version": version,
                    }
                }
            ),
            encoding="utf-8",
        )


@pytest.fixture
def env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict[str, Path]:
    source = tmp_path / "l9-semantic-compiler-engine"
    source.mkdir()
    _git(source, "init", "-q")
    stub = tmp_path / "stub-bin"
    stub.mkdir()
    (stub / "uv").write_text(FAKE_UV, encoding="utf-8")
    (stub / "uv").chmod(0o755)
    monkeypatch.setenv("PATH", f"{stub}{os.pathsep}{os.environ['PATH']}")
    paths = {"source": source, "repo": tmp_path / "repo", "root": tmp_path / "root"}
    paths["bin"] = tmp_path / "bin"
    paths["repo"].mkdir()
    return paths


def test_consumer_pin_is_the_one_producer_revision_the_committed_bundles_record() -> None:
    pin = scp.consumer_pin()
    locks = sorted(REPO.glob(scp.BUNDLE_GLOB))
    assert locks, "no committed bundle lock"
    recorded = {json.loads(p.read_text())["producer"]["revision"] for p in locks}
    assert recorded == {pin["revision"]}
    assert pin["repository"] == "Quantum-L9/l9-semantic-compiler-engine"


def test_disagreeing_bundle_locks_have_no_consumer_pin(env: dict[str, Path]) -> None:
    _locks(env["repo"], "a" * 40, "b" * 40)
    with pytest.raises(scp.PinError, match="disagree"):
        scp.consumer_pin(env["repo"])


def test_no_bundle_lock_has_no_consumer_pin(env: dict[str, Path]) -> None:
    with pytest.raises(scp.PinError, match="no bundle lock") as refused:
        scp.consumer_pin(env["repo"])
    # The refusal names every place a lock is looked for.
    for glob in (scp.BUNDLE_GLOB, *scp.BINDING_BUNDLE_GLOBS):
        assert glob in str(refused.value)


def _binding_locks(repo: Path, binding: str, revision: str, *, domain_revision: str) -> None:
    """A domain binding bundle: binding.lock.json plus one nested per-domain bundle lock."""
    root = repo / "generated" / "governance" / "domain_bindings" / binding
    for path, pinned in (
        (root / "binding.lock.json", revision),
        (root / "alpha" / "bundle.lock.json", domain_revision),
    ):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(
                {
                    "producer": {
                        "compiler": "l9-semantic-compiler",
                        "repository": scp.PRODUCER_REPOSITORY,
                        "revision": pinned,
                        "version": "0.10.0",
                    }
                }
            ),
            encoding="utf-8",
        )


def test_binding_bundle_locks_count_toward_the_one_consumer_pin(env: dict[str, Path]) -> None:
    _locks(env["repo"], "a" * 40)
    _binding_locks(env["repo"], "planner", "a" * 40, domain_revision="a" * 40)
    assert scp.consumer_pin(env["repo"])["revision"] == "a" * 40


@pytest.mark.parametrize(
    ("binding_revision", "domain_revision", "named"),
    [
        ("b" * 40, "a" * 40, "domain_bindings/planner"),
        ("a" * 40, "b" * 40, "domain_bindings/planner/alpha"),
    ],
    ids=["binding-lock", "nested-domain-lock"],
)
def test_a_binding_bundle_cut_by_another_compiler_has_no_consumer_pin(
    env: dict[str, Path], binding_revision: str, domain_revision: str, named: str
) -> None:
    _locks(env["repo"], "a" * 40)
    _binding_locks(env["repo"], "planner", binding_revision, domain_revision=domain_revision)
    with pytest.raises(scp.PinError, match="disagree") as refused:
        scp.consumer_pin(env["repo"])
    assert named in str(refused.value)


def test_committed_binding_bundles_record_the_consumer_pin() -> None:
    pin = scp.consumer_pin()
    nested = sorted(p for glob in scp.BINDING_BUNDLE_GLOBS for p in REPO.glob(glob))
    assert nested, "no committed domain binding bundle lock"
    recorded = {json.loads(p.read_text())["producer"]["revision"] for p in nested}
    assert recorded == {pin["revision"]}


def test_install_takes_the_pinned_commit_not_the_checkout_head(env: dict[str, Path]) -> None:
    pin = _commit(env["source"], "pinned")
    _commit(env["source"], "newer-head")
    _locks(env["repo"], pin)
    target = scp.install(env["source"], root=env["root"], bin_dir=env["bin"], repo=env["repo"])
    assert target == env["root"] / pin
    assert (target / "venv" / "installed-marker").read_text() == "pinned"
    assert "@ " + pin[:12] in scp.check(root=env["root"], bin_dir=env["bin"], repo=env["repo"])
    receipt = json.loads((target / scp.RECEIPT).read_text())
    assert receipt["revision"] == pin and receipt["version"] == "0.10.0"


def test_source_without_the_pin_refuses_and_installs_nothing(env: dict[str, Path]) -> None:
    _commit(env["source"], "only-commit")
    _locks(env["repo"], "c" * 40)
    with pytest.raises(scp.PinError, match="does not hold the consumer pin"):
        scp.install(env["source"], root=env["root"], bin_dir=env["bin"], repo=env["repo"])
    assert not env["root"].exists() and not env["bin"].exists()


def test_revision_without_the_entry_point_leaves_no_install(env: dict[str, Path]) -> None:
    pin = _commit(env["source"], "broken", entry=False)
    _locks(env["repo"], pin)
    with pytest.raises(scp.PinError, match="no l9-semantic-compiler entry point"):
        scp.install(env["source"], root=env["root"], bin_dir=env["bin"], repo=env["repo"])
    assert not (env["root"] / pin).exists()
    with pytest.raises(scp.PinError, match="ABSENT"):
        scp.check(root=env["root"], bin_dir=env["bin"], repo=env["repo"])


def test_check_refuses_a_compiler_installed_for_another_revision(env: dict[str, Path]) -> None:
    old = _commit(env["source"], "old")
    new = _commit(env["source"], "new")
    _locks(env["repo"], old)
    scp.install(env["source"], root=env["root"], bin_dir=env["bin"], repo=env["repo"])
    # The bundles are regenerated at a new compiler revision; the old install is now off-pin.
    shutil.rmtree(env["repo"] / "generated")
    _locks(env["repo"], new)
    with pytest.raises(scp.PinError, match="not the install for pin"):
        scp.check(root=env["root"], bin_dir=env["bin"], repo=env["repo"])


def test_check_refuses_an_install_whose_receipt_names_another_revision(
    env: dict[str, Path],
) -> None:
    pin = _commit(env["source"], "pinned")
    _locks(env["repo"], pin)
    target = scp.install(env["source"], root=env["root"], bin_dir=env["bin"], repo=env["repo"])
    receipt = json.loads((target / scp.RECEIPT).read_text())
    receipt["revision"] = "d" * 40
    (target / scp.RECEIPT).write_text(json.dumps(receipt))
    with pytest.raises(scp.PinError, match="does not record pin"):
        scp.check(root=env["root"], bin_dir=env["bin"], repo=env["repo"])


def test_bootstrap_installs_from_the_attached_checkout_and_counts_off_pin_as_degraded() -> None:
    text = BOOTSTRAP.read_text(encoding="utf-8")
    block = text[text.index('SC_PIN="$GOV_DIR/ops/scripts/semantic_compiler_pin.py"') :]
    block = block[: block.index("\nfi\n", block.index("off the consumer pin")) + 4]
    assert '"$SC_PIN" check' in block
    assert 'install --source "$sc_src"' in block
    assert '"$CHECK" != "1"' in block, "--check must never install"
    assert block.count("DEGRADED=$((DEGRADED + 1))") == 2  # failed install, off-pin
