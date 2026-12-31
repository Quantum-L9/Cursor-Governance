"""gh and gitleaks install from Core's binary locks with digest verification, fail closed.

Lane D2-ENV (#1389): Core (l9-ci-core #438) owns the gh and gitleaks pins; this repository
vendors the lock files byte for byte and installs only an asset whose sha256 equals the lock's.
Every test runs offline: assets are synthetic tarballs and the download is a stub.
"""

from __future__ import annotations

import hashlib
import io
import json
import re
import shutil
import sys
import tarfile
from collections.abc import Callable, Iterable
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "scripts"))

import core_binary_lock as cbl  # noqa: E402

KEY = "linux-x64"


def _tarball(members: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as tar:
        for name, body in members.items():
            info = tarfile.TarInfo(name)
            info.size, info.mode = len(body), 0o755
            tar.addfile(info, io.BytesIO(body))
    return buffer.getvalue()


def _script(tool: str, version: str) -> bytes:
    out = f"gh version {version} (fixture)" if tool == "gh" else version
    return f"#!/bin/sh\necho '{out}'\n".encode()


class Fixture:
    """A synthetic repository carrying one vendored lock and its matching asset."""

    def __init__(self, root: Path, tool: str = "gitleaks", version: str = "9.9.9") -> None:
        self.root, self.tool, self.version = root, tool, version
        self.repo = root / "repo"
        self.bin, self.install_root, self.cache = root / "bin", root / "root", root / "cache"
        member = f"{tool}_{version}_linux_amd64/bin/{tool}" if tool == "gh" else tool
        self.asset_name = f"{tool}_{version}_linux_x64.tar.gz"
        self.asset = _tarball({member: _script(tool, version), "LICENSE": b"fixture\n"})
        self.write_lock(hashlib.sha256(self.asset).hexdigest())

    def write_lock(self, asset_sha: str) -> None:
        lock = {
            "platforms": {KEY: {"asset": self.asset_name, "sha256": asset_sha}},
            "release": f"https://github.com/example/{self.tool}/releases/tag/v{self.version}",
            "schema": "l9.binary-lock/v1",
            "version": self.version,
        }
        rel = f"ops/config/vendor/l9-ci-core/binary-locks/{self.tool}-{self.version}.json"
        path = self.repo / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        data = (json.dumps(lock, indent=2) + "\n").encode()
        path.write_bytes(data)
        record = {
            "schema": cbl.RECORD_SCHEMA,
            "repository": "Quantum-L9/l9-ci-core",
            "commit": "f" * 40,
            "locks": {
                self.tool: {
                    "path": f".github/actions/install-consumer-ci/locks/{path.name}",
                    "sha256": hashlib.sha256(data).hexdigest(),
                    "vendored_at": rel,
                }
            },
        }
        (self.repo / cbl.SOURCE_RECORD).write_text(json.dumps(record), encoding="utf-8")

    def install(self, **kwargs: object) -> Path:
        options = {"bin_dir": self.bin, "root": self.install_root, "cache": self.cache}
        options.update(kwargs)
        return cbl.install(self.tool, key=KEY, repo=self.repo, **options)  # type: ignore[arg-type]

    def serve(self, monkeypatch: pytest.MonkeyPatch, body: bytes) -> list[str]:
        calls: list[str] = []

        def fetch(url: str, dest: Path) -> None:
            calls.append(url)
            dest.write_bytes(body)

        monkeypatch.setattr(cbl, "_fetch", fetch)
        return calls


# --- the vendored locks in this repository --------------------------------------------


def test_vendored_core_locks_verify_against_their_source_record() -> None:
    record = json.loads((REPO / cbl.SOURCE_RECORD).read_text(encoding="utf-8"))
    assert record["repository"] == "Quantum-L9/l9-ci-core"
    assert re.fullmatch(r"[0-9a-f]{40}", record["commit"])
    assert sorted(record["locks"]) == ["gh", "gitleaks"]
    for tool in ("gh", "gitleaks"):
        lock = cbl.load_lock(tool)
        assert lock["schema"] == "l9.binary-lock/v1"
        assert set(lock["platforms"]) >= {"linux-x64", "linux-arm64"}
        for entry in lock["platforms"].values():
            assert re.fullmatch(r"[0-9a-f]{64}", entry["sha256"])


def test_no_second_gh_or_gitleaks_version_pin_in_the_environment_path(
    installed_only: Callable[[Iterable[str]], list[str]],
) -> None:
    versions = {tool: cbl.load_lock(tool)["version"] for tool in ("gh", "gitleaks")}
    paths = (
        "ops/scripts/bootstrap_agent_environment.sh",
        "ops/scripts/run_pr_security.sh",
        "environment/agents/adapters/claude-code/web/setup.sh",
        "environment/program-execution/container/pec-container.yaml",
    )
    kept = installed_only(paths)
    assert set(paths[:3]) <= set(kept)
    for rel in kept:
        text = (REPO / rel).read_text(encoding="utf-8")
        for tool, version in versions.items():
            assert version not in text, f"{rel} carries a literal {tool} pin {version}"
        assert not re.search(r'(GITLEAKS|GH)_(PIN|VERSION)="[0-9]', text), rel


# --- fail closed ------------------------------------------------------------------------


def test_altered_vendored_lock_is_refused(tmp_path: Path) -> None:
    fx = Fixture(tmp_path)
    vendored = next((fx.repo / "ops/config/vendor").rglob("*.json"))
    vendored.write_bytes(vendored.read_bytes().replace(b"9.9.9", b"9.9.8"))
    with pytest.raises(cbl.LockError, match="is not the recorded"):
        cbl.load_lock(fx.tool, fx.repo)


def test_asset_digest_mismatch_installs_nothing_and_caches_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fx = Fixture(tmp_path)
    fx.serve(monkeypatch, fx.asset + b"tampered")
    with pytest.raises(cbl.LockError, match="is not Core's locked"):
        fx.install()
    assert not fx.bin.exists()
    assert not (fx.install_root / fx.tool).exists()
    assert list(fx.cache.iterdir()) == []


def test_mismatch_leaves_a_previous_install_untouched(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fx = Fixture(tmp_path)
    fx.serve(monkeypatch, fx.asset)
    installed = fx.install()
    before = installed.read_bytes()
    (fx.cache / fx.asset_name).write_bytes(b"corrupted cache")
    fx.serve(monkeypatch, b"tampered download")
    with pytest.raises(cbl.LockError, match="is not Core's locked"):
        fx.install()
    assert installed.read_bytes() == before
    assert not (fx.cache / fx.asset_name).exists(), "a cached asset that fails is discarded"


def test_offline_with_no_verified_cache_refuses(tmp_path: Path) -> None:
    fx = Fixture(tmp_path)
    with pytest.raises(cbl.LockError, match="--offline forbids a download"):
        fx.install(offline=True)


def test_unsupported_platform_has_no_fallback() -> None:
    with pytest.raises(cbl.LockError, match="no Core lock architecture"):
        cbl.platform_key("linux", "riscv64")
    assert cbl.platform_key("Linux", "x86_64") == "linux-x64"
    assert cbl.platform_key("Linux", "aarch64") == "linux-arm64"


def test_lock_without_this_platform_is_refused(tmp_path: Path) -> None:
    fx = Fixture(tmp_path)
    with pytest.raises(cbl.LockError, match="no asset for darwin-arm64"):
        cbl.install(fx.tool, key="darwin-arm64", repo=fx.repo, cache=fx.cache)


# --- the verified path ---------------------------------------------------------------


@pytest.mark.parametrize("tool", ["gitleaks", "gh"])
def test_verified_asset_installs_once_and_reinstalls_offline_from_cache(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, tool: str
) -> None:
    fx = Fixture(tmp_path, tool=tool)
    calls = fx.serve(monkeypatch, fx.asset)
    installed = fx.install()
    assert calls == [f"https://github.com/example/{tool}/releases/download/v9.9.9/{fx.asset_name}"]
    assert installed == fx.install_root / tool / "9.9.9" / tool
    assert (fx.bin / tool).resolve() == installed.resolve()
    assert "9.9.9 (Core lock)" in cbl.check(tool, bin_dir=fx.bin, repo=fx.repo)
    shutil.rmtree(fx.install_root)
    fx.install(offline=True)  # the cached environment needs no second download
    assert len(calls) == 1


def test_check_refuses_a_binary_reporting_another_version(tmp_path: Path) -> None:
    fx = Fixture(tmp_path)
    fx.bin.mkdir()
    (fx.bin / fx.tool).write_text("#!/bin/sh\necho 9.9.90\n", encoding="utf-8")
    (fx.bin / fx.tool).chmod(0o755)
    with pytest.raises(cbl.LockError, match="does not report Core's locked"):
        cbl.check(fx.tool, bin_dir=fx.bin, repo=fx.repo)


def test_security_gate_survives_an_unreadable_gitleaks_pin(tmp_path: Path) -> None:
    """Under errexit, a pin read that fails (no python3 on PATH) must not end the gate silently.

    The PEC image keeps python3 in /usr/local/bin, outside a bare PATH; the gate then printed
    nothing and exited, which hid every scanner result.
    """
    import subprocess

    bare = tmp_path / "bin"
    bare.mkdir()
    # Everything a bare /usr/bin:/bin offers, except python3: the PEC image's layout.
    for directory in (Path("/usr/bin"), Path("/bin")):
        for entry in directory.iterdir():
            # /bin is /usr/bin on merged-usr images, so each name arrives twice. is_symlink(), not
            # exists(): exists() follows the link and is False for a dangling one, so the second
            # symlink_to() would raise FileExistsError (FACTORY-RELIABILITY-01 CI-MAIN item 1).
            if entry.name.startswith("python") or (bare / entry.name).is_symlink():
                continue
            (bare / entry.name).symlink_to(entry)
    ws = tmp_path / "ws"
    ws.mkdir()
    git_env = {"PATH": str(bare), "HOME": str(tmp_path), "GIT_CONFIG_GLOBAL": "/dev/null"}

    def git(*args: str) -> None:
        subprocess.run(["git", "-C", str(ws), *args], env=git_env, check=True)

    git("init", "-q", "-b", "main")
    (ws / "base.py").write_text('print("base")\n', encoding="utf-8")
    git("add", "base.py")
    git("-c", "user.email=a@b.c", "-c", "user.name=t", "commit", "-qm", "base")
    (ws / "changed.py").write_text('print("changed")\n', encoding="utf-8")
    git("add", "changed.py")
    proc = subprocess.run(
        ["bash", str(REPO / "ops/scripts/run_pr_security.sh"), "--mode", "gate", str(ws)],
        env={**git_env, "LANG": "C.UTF-8"},
        capture_output=True,
        text=True,
        check=False,
    )
    out = proc.stdout + proc.stderr
    assert "gitleaks pin unreadable" in out or "gitleaks is NOT INSTALLED" in out, out
    assert "RESULT:" in out, out


# --- auditor-contributed criteria (audit of PR #1626 @ 9ab2276e, auditor session
# session_01X2K62G6jmAuLWXbkvyD69v). Spec: "Bootstrap installs gitleaks and gh from Core's
# lock with digest verification and fails closed on mismatch". The bootstrap skips the
# install whenever `check` passes, and `check` accepts any binary that prints the locked
# version string, so an image-provided or substituted binary is never digest-verified. A
# binary that is not the one extracted from the verified asset must not pass `check`. Each
# case below passed at the audited head. The producer satisfies these by changing the
# candidate, never by editing this section.
# AUDITOR-SECTION-BEGIN


def _audit_imposter(directory: Path, fx: Fixture) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / fx.tool
    path.write_text(f"#!/bin/sh\necho '{fx.version}'\n# not Core's asset\n", encoding="utf-8")
    path.chmod(0o755)
    return path


def test_audit_check_refuses_an_unverified_binary_in_the_bin_dir(tmp_path: Path) -> None:
    fx = Fixture(tmp_path)
    _audit_imposter(fx.bin, fx)
    with pytest.raises(cbl.LockError):
        cbl.check(fx.tool, bin_dir=fx.bin, repo=fx.repo)


def test_audit_check_refuses_an_unverified_binary_on_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fx = Fixture(tmp_path)
    elsewhere = tmp_path / "image-bin"
    _audit_imposter(elsewhere, fx)
    monkeypatch.setenv("PATH", f"{elsewhere}:/usr/bin:/bin")
    with pytest.raises(cbl.LockError):
        cbl.check(fx.tool, bin_dir=fx.bin, repo=fx.repo)


def test_audit_check_accepts_the_binary_installed_from_the_verified_asset(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fx = Fixture(tmp_path)
    fx.serve(monkeypatch, fx.asset)
    fx.install()
    assert "Core lock" in cbl.check(fx.tool, bin_dir=fx.bin, repo=fx.repo)


# AUDITOR-SECTION-END
