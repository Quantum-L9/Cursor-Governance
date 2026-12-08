"""cto_integrate.py: integration candidate build, check run, receipt, and check gate."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))

import cto_integrate  # noqa: E402

SCRIPT = REPO / "ops" / "autonomy" / "cto_integrate.py"
PY = sys.executable


def _git(cwd: Path, *args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=cwd, check=True, capture_output=True, text=True
    ).stdout.strip()


def _commit(repo: Path, files: dict[str, str], msg: str) -> str:
    for rel, text in files.items():
        target = repo / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
        _git(repo, "add", "--", rel)
    _git(repo, "commit", "-q", "-m", msg)
    return _git(repo, "rev-parse", "HEAD")


@pytest.fixture(autouse=True)
def _isolated_git(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Isolate from the host's git config; tests that need a merge driver add one."""
    cfg = tmp_path / "gitconfig"
    cfg.write_text(
        "[user]\n\tname = test\n\temail = test@example.invalid\n"
        "[init]\n\tdefaultBranch = main\n[commit]\n\tgpgsign = false\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(cfg))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    return cfg


class Harness:
    """An origin repository with PR heads published as refs/pull/<n>/head."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.origin = root / "origin"
        self.origin.mkdir()
        _git(self.origin, "init", "-q", "-b", "main")
        self.base = _commit(
            self.origin,
            {
                "a.txt": "a\n",
                "shared.txt": "one\ntwo\nthree\n",
                "mod/__manifest__.py": "{'name': 'mod', 'version': '19.0.1.0.0'}\n",
            },
            "base",
        )
        self.workspace = root / "ws"
        self.workspace.mkdir()
        self.workdir = root / "clones" / "repo"
        self.lock_dir = root / "locks"
        # Hermetic by default: lane B's version driver is absent unless a test registers it.
        self.registrar = _registrar(root, versions=False)
        # Reviewed PR states (INTEGRATE-MERGED): every PR is open unless a test merges it.
        self.states: dict[int, dict[str, Any]] = {}

    def pr(self, number: int, files: dict[str, str]) -> str:
        _git(self.origin, "checkout", "-q", "-B", f"pr{number}", self.base)
        sha = _commit(self.origin, files, f"pr {number}")
        _git(self.origin, "update-ref", f"refs/pull/{number}/head", sha)
        _git(self.origin, "checkout", "-q", "main")
        return sha

    def train(self, numbers: list[int], **overrides: Any) -> Path:
        doc: dict[str, Any] = {
            "schema": "l9.cto-train/v1",
            "campaign": "camp",
            "repo": "acme/widget",
            "base": "main",
            "prs": [{"number": n, "lane": f"L{n}", "proven_head": None} for n in numbers],
            "order": numbers,
            "pairs": [],
            "integration_receipt": None,
            "runtime": None,
            "static": [[PY, "-c", "pass"]],
            "suite": [[PY, "-c", "print('3 passed, 1 skipped in 0.1s')"]],
        }
        doc.update(overrides)
        path = self.workspace / ".l9" / "cto-mode" / "train.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(doc), encoding="utf-8")
        return path

    def merged(self, number: int, merge_commit: str | None, files: list[dict[str, str]]) -> None:
        """Record PR `number` as merged by GitHub, with its REST file footprint."""
        self.states[number] = {
            "pull": {
                "number": number,
                "state": "closed",
                "merged": True,
                "merge_commit_sha": merge_commit,
            },
            "files": files,
        }

    def states_file(self) -> Path:
        train = json.loads(
            (self.workspace / ".l9" / "cto-mode" / "train.json").read_text(encoding="utf-8")
        )
        doc = {
            str(p["number"]): self.states.get(
                p["number"],
                {"pull": {"number": p["number"], "state": "open", "merged": False}, "files": []},
            )
            for p in train["prs"]
        }
        path = self.root / "pr-states.json"
        path.write_text(json.dumps(doc), encoding="utf-8")
        return path

    def build(self, *extra: str, workdir: Path | None = None) -> tuple[int, dict[str, Any]]:
        states = (
            () if "--pr-states-file" in extra else ("--pr-states-file", str(self.states_file()))
        )
        return self.cli(
            "build",
            *states,
            "--workspace",
            str(self.workspace),
            "--remote",
            str(self.origin),
            "--workdir",
            str(workdir or self.workdir),
            "--driver-registrar",
            str(self.registrar),
            *extra,
        )

    def run(self, candidate: str, *extra: str) -> tuple[int, dict[str, Any]]:
        # --purpose is required (MODE.yaml cto_integrates_never_remediates); a test that
        # does not exercise it runs the ordinary campaign-close proof.
        purpose = () if "--purpose" in extra else ("--purpose", "campaign_close")
        return self.cli(
            "run",
            "--candidate",
            candidate,
            "--workspace",
            str(self.workspace),
            "--lock-dir",
            str(self.lock_dir),
            *purpose,
            *extra,
        )

    @staticmethod
    def cli(*argv: str) -> tuple[int, dict[str, Any]]:
        proc = subprocess.run([PY, str(SCRIPT), *argv], capture_output=True, text=True)
        assert proc.stdout, proc.stderr
        return proc.returncode, json.loads(proc.stdout)

    def receipt(self, candidate: str) -> dict[str, Any]:
        path = self.workspace / ".l9/cto-mode/integration" / f"{candidate}.json"
        return json.loads(path.read_text(encoding="utf-8"))


@pytest.fixture
def h(tmp_path: Path) -> Harness:
    return Harness(tmp_path)


def test_clean_merge_builds_runs_and_passes(h: Harness) -> None:
    s1 = h.pr(1, {"one.txt": "1\n"})
    s2 = h.pr(2, {"two.txt": "2\n"})
    h.train([1, 2])
    rc, out = h.build("--candidate", "c1")
    assert rc == 0, out
    assert out["status"] == "built"
    assert out["grants_permission"] is False
    assert out["heads"] == {"1": s1, "2": s2}
    assert out["drivers"]["l9-versions"] == "absent"  # hermetic stub registrar: no driver
    assert out["resolutions"] == []
    clone = Path(out["clone"])
    assert (clone / "one.txt").is_file() and (clone / "two.txt").is_file()
    assert _git(clone, "rev-parse", "HEAD^{tree}") == out["tree_sha"]

    rc, rep = h.run("c1")
    assert rc == 0, rep
    assert rep["verdict"] == "pass" and rep["grants_permission"] is False
    receipt = h.receipt("c1")
    assert cto_integrate.validate_receipt(receipt) == []
    assert receipt["schema"] == "l9.cto-integration-receipt/v1"
    assert receipt["base_sha"] == h.base
    assert receipt["results"]["suite"] == {"ok": True, "passed": 3, "failed": 0, "skipped": 1}
    assert receipt["results"]["static"]["ok"] is True
    assert receipt["results"]["runtime"] is None

    receipt_path = str(h.workspace / ".l9/cto-mode/integration/c1.json")
    rc, chk = h.cli("check", "--receipt", receipt_path, "--heads", f"1={s1},2={s2}")
    assert rc == 0 and chk["ok"] is True, chk


def test_workdir_inside_workspace_is_refused(h: Harness) -> None:
    h.pr(1, {"one.txt": "1\n"})
    h.train([1])
    rc, out = h.build(workdir=h.workspace / "clone")
    assert rc == 2
    assert "overlaps the workspace" in out["error"]


def test_foreign_directory_is_never_reused(h: Harness) -> None:
    h.pr(1, {"one.txt": "1\n"})
    h.train([1])
    h.workdir.mkdir(parents=True)
    (h.workdir / "precious.txt").write_text("mine\n", encoding="utf-8")
    rc, out = h.build()
    assert rc == 2 and "not created by cto_integrate.py" in out["error"]
    assert (h.workdir / "precious.txt").read_text(encoding="utf-8") == "mine\n"


def _registrar(tmp_path: Path, *, versions: bool) -> Path:
    """A hermetic stand-in for ops/scripts/ensure_git_merge_drivers.sh.

    versions=False registers nothing (lane B's driver absent); versions=True
    registers an `l9-versions` driver the way lane B's contract does: git config
    in the clone plus attributes in <clone>/.git/info/attributes. The stand-in
    driver keeps the "theirs" side, which is enough to prove that a resolution a
    driver made is detected and recorded with its kind.
    """
    script = tmp_path / ("registrar-versions.sh" if versions else "registrar-none.sh")
    if versions:
        driver = tmp_path / "fake_versions_driver.py"
        driver.write_text(
            "import shutil, sys\nshutil.copyfile(sys.argv[3], sys.argv[2])\n", encoding="utf-8"
        )
        script.write_text(
            "set -eu\n"
            f'git -C "$1" config merge.l9-versions.driver "{PY} {driver} %O %A %B %P"\n'
            'mkdir -p "$1/.git/info"\n'
            "printf '%s\\n' '__manifest__.py merge=l9-versions' 'README* merge=l9-versions' "
            "'**/tests/__init__.py merge=l9-versions' > \"$1/.git/info/attributes\"\n"
            "echo OK: stub registrar\n",
            encoding="utf-8",
        )
    else:
        script.write_text("echo OK: stub registrar, no drivers\n", encoding="utf-8")
    return script


def test_absent_version_driver_is_tolerated_and_recorded(h: Harness, tmp_path: Path) -> None:
    h.registrar = _registrar(tmp_path, versions=False)
    h.pr(1, {"mod/__manifest__.py": "{'name': 'mod', 'version': '19.0.1.1.0'}\n"})
    h.pr(2, {"mod/__manifest__.py": "{'name': 'mod', 'version': '19.0.1.2.0'}\n"})
    h.train([1, 2])
    rc, out = h.build("--candidate", "nodriver")
    assert out["drivers"]["l9-versions"] == "absent"
    assert out["drivers"]["registrar"] == str(h.registrar.resolve())
    # Without the driver a version bump on both sides is a plain conflict: stop, never guess.
    assert rc == 3 and out["reason"] == "conflict"
    assert [c["path"] for c in out["conflicts"]] == ["mod/__manifest__.py"]


def test_registered_version_driver_resolutions_are_recorded_with_their_kind(
    h: Harness, tmp_path: Path
) -> None:
    h.registrar = _registrar(tmp_path, versions=True)
    _git(h.origin, "checkout", "-q", "main")
    h.base = _commit(
        h.origin,
        {
            "mod/README.md": "---\nmodule_version: 19.0.1.0.0\n---\n",
            "mod/tests/__init__.py": "from . import test_a\n",
        },
        "readme and tests",
    )
    h.pr(
        1,
        {
            "mod/__manifest__.py": "{'name': 'mod', 'version': '19.0.1.1.0'}\n",
            "mod/README.md": "---\nmodule_version: 19.0.1.1.0\n---\n",
            "mod/tests/__init__.py": "from . import test_a\nfrom . import test_b\n",
        },
    )
    h.pr(
        2,
        {
            "mod/__manifest__.py": "{'name': 'mod', 'version': '19.0.1.2.0'}\n",
            "mod/README.md": "---\nmodule_version: 19.0.1.2.0\n---\n",
            "mod/tests/__init__.py": "from . import test_a\nfrom . import test_c\n",
        },
    )
    h.train([1, 2])
    rc, out = h.build("--candidate", "mech")
    assert rc == 0, out
    assert out["drivers"]["l9-versions"] == "registered"
    assert sorted((r["pr"], r["path"], r["kind"]) for r in out["resolutions"]) == [
        (2, "mod/README.md", "readme_version"),
        (2, "mod/__manifest__.py", "version"),
        (2, "mod/tests/__init__.py", "tests_init"),
    ]
    assert all("l9-versions" in r["detail"] for r in out["resolutions"])
    assert out["unclassified_driver_merges"] == []
    rc, _ = h.run("mech")
    assert rc == 0
    kinds = sorted(r["kind"] for r in h.receipt("mech")["resolutions"])
    assert kinds == ["readme_version", "tests_init", "version"]


def test_governance_registrar_reports_driver_presence_truthfully(h: Harness) -> None:
    """The real registrar: the recorded status follows whether lane B's driver ships
    in the governance tree under test, so the test holds before and after B lands."""
    h.registrar = cto_integrate.ENSURE_DRIVERS
    shipped = (REPO / "ops" / "scripts" / "git_merge_driver_versions.py").is_file()
    h.pr(1, {"one.txt": "1\n"})
    h.train([1])
    rc, out = h.build("--candidate", "real")
    assert rc == 0, out
    assert out["drivers"]["l9-versions"] == ("registered" if shipped else "absent")


def test_manual_conflict_stops_then_reviewed_resolution_applies(h: Harness, tmp_path: Path) -> None:
    h.pr(1, {"shared.txt": "one\nTWO-A\nthree\n"})
    h.pr(2, {"shared.txt": "one\nTWO-B\nthree\n"})
    h.train([1, 2])
    rc, out = h.build("--candidate", "conf")
    assert rc == 3, out
    assert out["status"] == "stopped" and out["reason"] == "conflict"
    assert out["pr"] == 2
    (conflict,) = out["conflicts"]
    assert conflict["path"] == "shared.txt"
    assert "TWO-A" in conflict["ours"] and "TWO-B" in conflict["theirs"]
    assert "two" in conflict["base"]
    assert "--resolution 2:shared.txt:<file>" in out["next"]
    rc, rep = h.run("conf")
    assert rc == 2 and "stopped" in rep["error"]  # a stopped build never yields a receipt

    resolved = tmp_path / "shared.resolved"
    resolved.write_text("one\nTWO-A+B\nthree\n", encoding="utf-8")
    rc, out = h.build("--candidate", "conf", "--resolution", f"2:shared.txt:{resolved}")
    assert rc == 0, out
    (res,) = out["resolutions"]
    assert (res["pr"], res["path"], res["kind"]) == (2, "shared.txt", "manual")
    assert (Path(out["clone"]) / "shared.txt").read_text(
        encoding="utf-8"
    ) == "one\nTWO-A+B\nthree\n"


def test_failing_suite_gives_verdict_fail(h: Harness) -> None:
    s1 = h.pr(1, {"one.txt": "1\n"})
    h.train(
        [1],
        suite=[[PY, "-c", "import sys; print('2 failed, 5 passed in 1s'); sys.exit(1)"]],
    )
    rc, out = h.build("--candidate", "bad")
    assert rc == 0
    rc, rep = h.run("bad")
    assert rc == 1
    assert rep["verdict"] == "fail" and "suite_failed" in rep["reasons"]
    receipt = h.receipt("bad")
    assert receipt["results"]["suite"] == {"ok": False, "passed": 5, "failed": 2, "skipped": 0}
    path = str(h.workspace / ".l9/cto-mode/integration/bad.json")
    rc, chk = h.cli("check", "--receipt", path, "--heads", f"1={s1}")
    assert rc == 1 and "verdict is fail" in chk["reasons"]


def test_unparseable_suite_counts_stay_unknown(h: Harness) -> None:
    h.pr(1, {"one.txt": "1\n"})
    h.train([1], suite=[[PY, "-c", "print('all good')"]])
    h.build("--candidate", "nocount")
    rc, _ = h.run("nocount")
    assert rc == 0
    suite = h.receipt("nocount")["results"]["suite"]
    assert suite == {"ok": True, "passed": None, "failed": None, "skipped": None}


def test_suite_timeout_fails(h: Harness) -> None:
    h.pr(1, {"one.txt": "1\n"})
    h.train([1], static=[[PY, "-c", "import time; time.sleep(30)"]])
    h.build("--candidate", "slow")
    rc, rep = h.run("slow", "--timeout", "1")
    assert rc == 1
    receipt = h.receipt("slow")
    assert receipt["results"]["static"]["ok"] is False
    assert "timeout" in receipt["results"]["static"]["detail"]


def test_check_rejects_heads_mismatch(h: Harness) -> None:
    s1 = h.pr(1, {"one.txt": "1\n"})
    s2 = h.pr(2, {"two.txt": "2\n"})
    h.train([1, 2])
    h.build("--candidate", "m")
    assert h.run("m")[0] == 0
    path = str(h.workspace / ".l9/cto-mode/integration/m.json")
    other = "f" * 40
    rc, chk = h.cli("check", "--receipt", path, "--heads", f"1={s1},2={other}")
    assert rc == 1 and any("PR 2: receipt head" in r for r in chk["reasons"])
    rc, chk = h.cli("check", "--receipt", path, "--heads", f"1={s1}")
    assert rc == 1 and any("not asked for" in r for r in chk["reasons"])
    rc, chk = h.cli("check", "--receipt", path, "--heads", f"1={s1},2={s2},3={other}")
    assert rc == 1 and any("PR 3 is not in the receipt" in r for r in chk["reasons"])
    rc, chk = h.cli("check", "--receipt", path, "--heads", f"1={s1},2={s2}")
    assert rc == 0, chk


def test_check_rejects_a_receipt_that_fails_its_schema(h: Harness, tmp_path: Path) -> None:
    bogus = tmp_path / "r.json"
    bogus.write_text(json.dumps({"schema": "l9.cto-integration-receipt/v1"}), encoding="utf-8")
    rc, chk = h.cli("check", "--receipt", str(bogus), "--heads", f"1={'a' * 40}")
    assert rc == 1 and chk["reasons"] and chk["reasons"][0].startswith("schema:")


def test_pass_verdict_with_failed_check_is_schema_invalid() -> None:
    doc = {
        "schema": "l9.cto-integration-receipt/v1",
        "campaign": "c",
        "repo": "a/b",
        "base_ref": "main",
        "base_sha": "a" * 40,
        "candidate": "x",
        "heads": {"1": "b" * 40},
        "tree_sha": "c" * 40,
        "resolutions": [],
        "results": {
            "static": {"ok": True, "detail": ""},
            "suite": {"ok": False, "passed": 0, "failed": 1, "skipped": 0},
            "runtime": None,
        },
        "verdict": "pass",
        "created_at": "2026-11-23T00:00:00Z",
    }
    assert cto_integrate.validate_receipt(doc)
    doc["verdict"] = "fail"
    assert cto_integrate.validate_receipt(doc) == []


# --- D30 (2026-12-01): per-merge proof is CI; a receipt is owed at close/release/seams ---


def test_run_requires_a_purpose(h: Harness) -> None:
    h.pr(1, {"one.txt": "1\n"})
    h.train([1])
    assert h.build("--candidate", "np")[0] == 0
    proc = subprocess.run(
        [PY, str(SCRIPT), "run", "--candidate", "np", "--workspace", str(h.workspace)],
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 2
    assert "--purpose" in proc.stderr


def test_receipt_records_its_purpose(h: Harness) -> None:
    h.pr(1, {"one.txt": "1\n"})
    h.train([1])
    assert h.build("--candidate", "rp")[0] == 0
    rc, rep = h.run("rp", "--purpose", "release_admission")
    assert rc == 0, rep
    assert rep["purpose"] == "release_admission"
    receipt = h.receipt("rp")
    assert receipt["purpose"] == "release_admission"
    assert cto_integrate.validate_receipt(receipt) == []


def test_diagnosis_receipt_never_checks(h: Harness) -> None:
    s1 = h.pr(1, {"one.txt": "1\n"})
    h.train([1])
    assert h.build("--candidate", "dx")[0] == 0
    rc, rep = h.run("dx", "--purpose", "diagnosis")
    assert rc == 0 and rep["verdict"] == "pass", rep
    path = str(h.workspace / ".l9/cto-mode/integration/dx.json")
    rc, chk = h.cli("check", "--receipt", path, "--heads", f"1={s1}")
    assert rc == 1
    assert "diagnosis receipt is not merge or completion evidence" in chk["reasons"]


def test_receipt_purpose_is_a_closed_set_and_legacy_receipts_stay_valid() -> None:
    doc = {
        "schema": "l9.cto-integration-receipt/v1",
        "campaign": "c",
        "repo": "a/b",
        "base_ref": "main",
        "base_sha": "a" * 40,
        "candidate": "x",
        "heads": {"1": "b" * 40},
        "tree_sha": "c" * 40,
        "resolutions": [],
        "results": {
            "static": {"ok": True, "detail": ""},
            "suite": {"ok": True, "passed": 1, "failed": 0, "skipped": 0},
            "runtime": None,
        },
        "verdict": "pass",
        "created_at": "2026-12-01T00:00:00Z",
    }
    assert cto_integrate.validate_receipt(doc) == []  # written before the field existed
    for purpose in cto_integrate.PURPOSES:
        assert cto_integrate.validate_receipt({**doc, "purpose": purpose}) == []
    assert cto_integrate.validate_receipt({**doc, "purpose": "per_merge"})


def test_proven_head_mismatch_stops_the_build(h: Harness) -> None:
    h.pr(1, {"one.txt": "1\n"})
    path = h.train([1])
    doc = json.loads(path.read_text(encoding="utf-8"))
    doc["prs"][0]["proven_head"] = "e" * 40
    path.write_text(json.dumps(doc), encoding="utf-8")
    rc, out = h.build("--candidate", "moved")
    assert rc == 3 and out["reason"] == "head_moved"


def _runtime_script(tmp_path: Path, body: str) -> list[str]:
    script = tmp_path / "runtime.py"
    script.write_text(body, encoding="utf-8")
    return [PY, str(script)]


def test_runtime_env_and_odoo_counts(h: Harness, tmp_path: Path) -> None:
    h.pr(1, {"one.txt": "1\n"})
    cmd = _runtime_script(
        tmp_path,
        "import os, sys\n"
        "assert os.environ['ODOO_ENTERPRISE_PATH'] == '/ent'\n"
        "print('0 failed, 1 error(s) of 40 tests when loading database')\n"
        "sys.exit(1)\n",
    )
    h.train([1], runtime={"command": cmd, "env": {"ODOO_ENTERPRISE_PATH": "/ent"}, "timeout_s": 60})
    h.build("--candidate", "rt")
    rc, rep = h.run("rt")
    assert rc == 1
    assert h.receipt("rt")["results"]["runtime"] == {
        "ok": False,
        "run": 40,
        "failed": 0,
        "errors": 1,
    }
    assert "runtime_failed" in rep["reasons"]


def test_fixture_inputs_changed_is_reported_and_rebuild_needs_consent(
    h: Harness, tmp_path: Path
) -> None:
    h.pr(1, {"one.txt": "1\n"})
    marker = tmp_path / "rebuilt"
    cmd = _runtime_script(
        tmp_path,
        "import pathlib, sys\n"
        f"if not pathlib.Path({str(marker)!r}).exists():\n"
        "    print('fixture is incompatible with the current inputs: image changed')\n"
        "    sys.exit(1)\n"
        "print('0 failed, 0 error(s) of 12 tests')\n",
    )
    h.train([1], runtime={"command": cmd, "env": {}, "timeout_s": 60})
    h.build("--candidate", "fx")
    rebuild = f'{PY} -c "import pathlib; pathlib.Path({str(marker)!r}).touch()"'

    rc, rep = h.run("fx", "--rebuild-command", rebuild)
    assert rc == 1
    assert rep["reasons"] == ["fixture_inputs_changed"]
    assert rep["runtime"]["rebuild_command"]
    assert not marker.exists()  # never rebuilt without --allow-rebuild

    rc, rep = h.run("fx")
    assert rc == 1 and rep["runtime"]["rebuild_command"] is None
    assert rep["runtime"]["rebuild_hint"].startswith("UNKNOWN")

    rc, rep = h.run("fx", "--rebuild-command", rebuild, "--allow-rebuild")
    assert rc == 0, rep
    assert marker.exists()
    assert h.receipt("fx")["results"]["runtime"] == {
        "ok": True,
        "run": 12,
        "failed": 0,
        "errors": 0,
    }


def test_fixture_lock_excludes_concurrent_runs(h: Harness, tmp_path: Path) -> None:
    """Two processes on two candidates sharing one fixture never overlap at runtime."""
    h.pr(1, {"one.txt": "1\n"})
    log = tmp_path / "runtime.log"
    cmd = _runtime_script(
        tmp_path,
        "import os, sys, time\n"
        f"log = {str(log)!r}\n"
        "def note(tag):\n"
        "    with open(log, 'a') as fh:\n"
        "        fh.write(f'{tag} {time.monotonic()}\\n')\n"
        "note('start')\n"
        "time.sleep(1.5)\n"
        "note('end')\n"
        "print('0 failed, 0 error(s) of 1 tests')\n",
    )
    h.train([1], runtime={"command": cmd, "env": {}, "timeout_s": 60})
    assert h.build("--candidate", "pa", workdir=tmp_path / "clones" / "a")[0] == 0
    assert h.build("--candidate", "pb", workdir=tmp_path / "clones" / "b")[0] == 0
    procs = [
        subprocess.Popen(
            [
                PY,
                str(SCRIPT),
                "run",
                "--candidate",
                name,
                "--workspace",
                str(h.workspace),
                "--lock-dir",
                str(h.lock_dir),
                "--purpose",
                "campaign_close",
                "--fixture",
                "shared-fixture",
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        for name in ("pa", "pb")
    ]
    assert [p.wait(timeout=120) for p in procs] == [0, 0]
    events = [line.split() for line in log.read_text(encoding="utf-8").splitlines()]
    assert [e[0] for e in events] == ["start", "end", "start", "end"]
    assert float(events[1][1]) <= float(events[2][1])


def test_busy_fixture_fails_without_waiting(h: Harness) -> None:
    h.pr(1, {"one.txt": "1\n"})
    h.train([1], runtime={"command": [PY, "-c", "print(1)"], "env": {}, "timeout_s": 60})
    h.build("--candidate", "busy")
    holder = subprocess.Popen(
        [
            PY,
            "-c",
            "import sys, time; sys.path.insert(0, sys.argv[1]); import cto_integrate as c\n"
            "from pathlib import Path\n"
            "with c.exclusive_lock(Path(sys.argv[2]), 0) as got:\n"
            "    print('held' if got else 'missed', flush=True); time.sleep(30)\n",
            str(REPO / "ops" / "autonomy"),
            str(h.lock_dir / "fx-busy.lock"),
        ],
        stdout=subprocess.PIPE,
        text=True,
    )
    try:
        assert holder.stdout is not None and holder.stdout.readline().strip() == "held"
        rc, rep = h.run("busy", "--fixture", "fx-busy", "--fixture-wait", "0")
        assert rc == 1 and rep["reasons"] == ["fixture_busy"]
    finally:
        holder.kill()
        holder.wait()


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (
            "== 3 passed, 1 skipped, 2 warnings in 0.5s ==",
            {"run": 3, "passed": 3, "failed": 0, "errors": 0, "skipped": 1},
        ),
        (
            "== 1 failed, 4 passed, 2 errors in 2s ==",
            {"run": 7, "passed": 4, "failed": 1, "errors": 2, "skipped": 0},
        ),
        (
            "== no tests ran in 0.01s ==",
            {"run": 0, "passed": 0, "failed": 0, "errors": 0, "skipped": 0},
        ),
        (
            "x 0 failed, 0 error(s) of 9 tests\nlater 2 failed, 1 error(s) of 30 tests\n",
            {"run": 30, "passed": 27, "failed": 2, "errors": 1, "skipped": 0},
        ),
        ("nothing parseable", None),
    ],
)
def test_parse_counts(text: str, expected: dict[str, int] | None) -> None:
    assert cto_integrate.parse_counts(text) == expected


def test_resolution_kind_mapping() -> None:
    assert cto_integrate.resolution_kind("addons/x/__manifest__.py") == "version"
    assert cto_integrate.resolution_kind("addons/x/README.md") == "readme_version"
    assert cto_integrate.resolution_kind("addons/x/tests/__init__.py") == "tests_init"
    assert cto_integrate.resolution_kind("tests/__init__.py") == "tests_init"
    assert cto_integrate.resolution_kind("addons/x/models.py") is None


def test_invalid_train_is_rejected(h: Harness) -> None:
    path = h.train([1], order=[1, 2])
    rc, out = h.build("--train", str(path))
    assert rc == 2 and "order must list every PR" in out["error"]


def test_no_checks_declared_is_not_a_pass(h: Harness) -> None:
    h.pr(1, {"one.txt": "1\n"})
    h.train([1], static=[], suite=[])
    h.build("--candidate", "empty")
    rc, rep = h.run("empty")
    assert rc == 1 and rep["reasons"] == ["no_checks_declared"]


def test_outputs_never_grant_permission(h: Harness) -> None:
    assert os.path.isfile(cto_integrate.RECEIPT_SCHEMA_PATH)
    h.pr(1, {"one.txt": "1\n"})
    h.train([1])
    rc, out = h.build("--candidate", "g")
    assert out["grants_permission"] is False
    rc, rep = h.run("g")
    assert rep["grants_permission"] is False
    assert h.receipt("g")["grants_permission"] is False


def test_lock_file_is_private_to_its_owner(tmp_path: Path) -> None:
    lock = tmp_path / "locks" / "fx.lock"
    with cto_integrate.exclusive_lock(lock, 0) as got:
        assert got
    assert lock.stat().st_mode & 0o077 == 0


# --- G05: integration covers every open PR on the base ------------------------
#
# A candidate built from base + train PRs only missed open PRs the swarm did not
# write (S40, T15). `build --include-open-on-base` names every open non-train PR
# on the base and records whether it was included or excluded, and why.


def _open_prs(h: Harness, prs: list[dict[str, Any]]) -> Path:
    """A reviewed open-PR listing in the GitHub REST shape (GET /pulls)."""
    path = h.root / "open-prs.json"
    path.write_text(
        json.dumps(
            [
                {
                    "number": p["number"],
                    "title": p.get("title", f"PR {p['number']}"),
                    "draft": p.get("draft", False),
                    "head": {"sha": p["sha"], "ref": f"pr{p['number']}"},
                    "base": {"ref": "main"},
                    "html_url": f"https://github.com/acme/widget/pull/{p['number']}",
                }
                for p in prs
            ]
        ),
        encoding="utf-8",
    )
    return path


def _entry(out: dict[str, Any], number: int) -> dict[str, Any]:
    matches = [e for e in out["open_on_base"] if e["number"] == number]
    assert len(matches) == 1, out["open_on_base"]
    return matches[0]


def test_a_foreign_open_pr_on_the_base_is_listed_and_included(h: Harness) -> None:
    s1 = h.pr(1, {"one.txt": "1\n"})
    s2 = h.pr(2, {"foreign.txt": "f\n"})
    h.train([1])
    listing = _open_prs(h, [{"number": 1, "sha": s1}, {"number": 2, "sha": s2, "draft": True}])
    rc, out = h.build("--include-open-on-base", "--open-prs-file", str(listing))
    assert rc == 0, out
    assert out["status"] == "built"
    # The train stays the train: heads (what `check` compares) are unchanged.
    assert out["heads"] == {"1": s1}
    assert [e["number"] for e in out["open_on_base"]] == [2], "train PRs are not foreign"
    entry = _entry(out, 2)
    assert entry["decision"] == "included", entry
    assert entry["head"] == s2
    assert entry["draft"] is True
    assert entry["reason"]
    clone = Path(out["clone"])
    assert (clone / "foreign.txt").is_file(), "an included PR is merged into the candidate"
    assert _git(clone, "rev-parse", "HEAD^{tree}") == out["tree_sha"]

    rc, rep = h.run(out["candidate"])
    assert rc == 0, rep
    assert rep["open_on_base"] == out["open_on_base"]
    assert cto_integrate.validate_receipt(h.receipt(out["candidate"])) == []


def test_an_excluded_open_pr_carries_its_reason(h: Harness) -> None:
    s1 = h.pr(1, {"shared.txt": "one\nTRAIN\nthree\n"})
    s2 = h.pr(2, {"shared.txt": "one\nFOREIGN\nthree\n"})
    s3 = h.pr(3, {"held.txt": "h\n"})
    h.train([1])
    listing = _open_prs(
        h, [{"number": 1, "sha": s1}, {"number": 2, "sha": s2}, {"number": 3, "sha": s3}]
    )
    rc, out = h.build(
        "--include-open-on-base",
        "--open-prs-file",
        str(listing),
        "--exclude-open",
        "3:held by the operator",
    )
    assert rc == 0, out
    assert out["status"] == "built"
    conflicted = _entry(out, 2)
    assert conflicted["decision"] == "excluded"
    assert "conflict" in conflicted["reason"]
    assert conflicted["conflicts"] == ["shared.txt"]
    held = _entry(out, 3)
    assert held["decision"] == "excluded"
    assert held["reason"] == "excluded by --exclude-open: held by the operator"
    clone = Path(out["clone"])
    assert (clone / "shared.txt").read_text(encoding="utf-8") == "one\nTRAIN\nthree\n"
    assert not (clone / "held.txt").exists()


def test_open_pr_listing_that_cannot_be_read_fails_closed(h: Harness) -> None:
    h.pr(1, {"one.txt": "1\n"})
    h.train([1])
    bad = h.root / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    rc, out = h.build("--include-open-on-base", "--open-prs-file", str(bad))
    assert rc == 2, out
    assert "open PR listing" in out["error"]


def test_exclude_open_naming_a_train_pr_is_refused(h: Harness) -> None:
    s1 = h.pr(1, {"one.txt": "1\n"})
    h.train([1])
    listing = _open_prs(h, [{"number": 1, "sha": s1}])
    rc, out = h.build(
        "--include-open-on-base", "--open-prs-file", str(listing), "--exclude-open", "1:nope"
    )
    assert rc == 2, out
    assert "train PR" in out["error"]


def test_without_the_flag_the_candidate_is_base_plus_train_only(h: Harness) -> None:
    h.pr(1, {"one.txt": "1\n"})
    h.pr(2, {"foreign.txt": "f\n"})
    h.train([1])
    rc, out = h.build()
    assert rc == 0, out
    assert "open_on_base" not in out
    assert not (Path(out["clone"]) / "foreign.txt").exists()


# --- G05b: the receipt records the open PRs a candidate included --------------


def _receipt_doc(**extra: Any) -> dict[str, Any]:
    doc: dict[str, Any] = {
        "schema": "l9.cto-integration-receipt/v1",
        "campaign": "c",
        "repo": "a/b",
        "base_ref": "main",
        "base_sha": "a" * 40,
        "candidate": "x",
        "heads": {"1": "b" * 40},
        "tree_sha": "c" * 40,
        "resolutions": [],
        "results": {
            "static": {"ok": True, "detail": ""},
            "suite": {"ok": True, "passed": 1, "failed": 0, "skipped": 0},
            "runtime": None,
        },
        "verdict": "pass",
        "created_at": "2026-12-01T00:00:00Z",
    }
    doc.update(extra)
    return doc


def _open_entry(number: int, head: str, decision: str = "included") -> dict[str, Any]:
    return {"number": number, "head": head, "decision": decision, "reason": "r"}


def _built_with_open(h: Harness) -> tuple[str, str, str, dict[str, Any]]:
    s1 = h.pr(1, {"one.txt": "1\n"})
    s2 = h.pr(2, {"foreign.txt": "f\n"})
    s3 = h.pr(3, {"held.txt": "h\n"})
    h.train([1])
    listing = _open_prs(
        h, [{"number": 1, "sha": s1}, {"number": 2, "sha": s2}, {"number": 3, "sha": s3}]
    )
    rc, out = h.build(
        "--include-open-on-base", "--open-prs-file", str(listing), "--exclude-open", "3:held"
    )
    assert rc == 0, out
    rc, rep = h.run(out["candidate"])
    assert rc == 0, rep
    return s1, s2, s3, out


def test_a_receipt_built_with_open_prs_records_each_number_and_head(h: Harness) -> None:
    s1, s2, s3, out = _built_with_open(h)
    receipt = h.receipt(out["candidate"])
    assert cto_integrate.validate_receipt(receipt) == []
    assert receipt["heads"] == {"1": s1}, "the train's heads are unchanged"
    by_number = {e["number"]: e for e in receipt["open_on_base"]}
    assert set(by_number) == {2, 3}
    assert by_number[2]["decision"] == "included" and by_number[2]["head"] == s2
    assert by_number[3]["decision"] == "excluded" and by_number[3]["head"] == s3
    assert by_number[3]["reason"] == "excluded by --exclude-open: held"


def test_a_receipt_without_the_flag_carries_no_open_on_base(h: Harness) -> None:
    h.pr(1, {"one.txt": "1\n"})
    h.train([1])
    rc, out = h.build()
    assert rc == 0, out
    rc, rep = h.run(out["candidate"])
    assert rc == 0, rep
    receipt = h.receipt(out["candidate"])
    assert "open_on_base" not in receipt
    assert cto_integrate.validate_receipt(receipt) == []


def test_receipt_schema_accepts_open_on_base_entries() -> None:
    doc = _receipt_doc(
        open_on_base=[_open_entry(2, "d" * 40), _open_entry(3, "e" * 40, "excluded")]
    )
    assert cto_integrate.validate_receipt(doc) == []


@pytest.mark.parametrize(
    "entries",
    [
        [{"number": 2, "decision": "included", "reason": "r"}],  # no head
        [_open_entry(2, "d" * 7)],  # not an exact sha
        [_open_entry(2, "d" * 40, "maybe")],  # unknown decision
        [{**_open_entry(2, "d" * 40), "reason": ""}],  # no reason
        [_open_entry(2, "d" * 40), _open_entry(2, "e" * 40)],  # one PR twice
        [_open_entry(1, "d" * 40)],  # a train PR is not an open-on-base PR
    ],
    ids=["no-head", "short-sha", "bad-decision", "empty-reason", "duplicate", "train-pr"],
)
def test_receipt_schema_rejects_an_unprovable_open_on_base(entries: list[dict[str, Any]]) -> None:
    assert cto_integrate.validate_receipt(_receipt_doc(open_on_base=entries))


def test_check_verifies_included_open_heads_and_fails_closed_on_a_moved_head(h: Harness) -> None:
    s1, s2, _s3, out = _built_with_open(h)
    path = str(h.workspace / ".l9/cto-mode/integration" / f"{out['candidate']}.json")
    rc, chk = h.cli("check", "--receipt", path, "--heads", f"1={s1}", "--open-heads", f"2={s2}")
    assert rc == 0 and chk["ok"] is True, chk
    moved = "f" * 40
    rc, chk = h.cli("check", "--receipt", path, "--heads", f"1={s1}", "--open-heads", f"2={moved}")
    assert rc == 1 and any("open PR 2" in r for r in chk["reasons"]), chk
    rc, chk = h.cli("check", "--receipt", path, "--heads", f"1={moved}", "--open-heads", f"2={s2}")
    assert rc == 1, chk
    # An excluded PR is not an included head: naming it is a mismatch, not a pass.
    rc, chk = h.cli(
        "check", "--receipt", path, "--heads", f"1={s1}", "--open-heads", f"2={s2},3={moved}"
    )
    assert rc == 1, chk


# --- INTEGRATE-MERGED: a merged train PR is verified in place, never re-merged ---------------


def _squash_onto_main(h: Harness, files: dict[str, str]) -> str:
    """GitHub's squash merge: one new commit on main with the PR's changes."""
    _git(h.origin, "checkout", "-q", "main")
    return _commit(h.origin, files, "squash")


def test_a_merged_squash_pr_is_verified_without_a_merge_attempt(h: Harness) -> None:
    # PR 1 edits shared.txt; main then squash-merges it AND moves the same line again.
    # Re-merging the pre-squash head would conflict (the campaign-close keep-main case).
    h.pr(1, {"shared.txt": "one\nPR\nthree\n", "new.txt": "n\n"})
    squash = _squash_onto_main(h, {"shared.txt": "one\nPR\nthree\n", "new.txt": "n\n"})
    _commit(h.origin, {"shared.txt": "one\nLATER\nthree\n"}, "later main change")
    h.merged(
        1,
        squash,
        [
            {"filename": "shared.txt", "status": "modified"},
            {"filename": "new.txt", "status": "added"},
        ],
    )
    s2 = h.pr(2, {"two.txt": "2\n"})
    h.train([1, 2])
    rc, out = h.build("--candidate", "m1")
    assert rc == 0, out
    assert out["status"] == "built"
    [verdict] = out["merged_prs"]
    assert verdict == {
        "number": 1,
        "merge_commit": squash,
        "files_checked": 2,
        "verdict": "pass",
        "reasons": [],
    }
    clone = Path(out["clone"])
    log = _git(clone, "log", "--format=%s", "refs/l9/base..HEAD")
    assert "l9 integrate PR #1" not in log, "a merged PR is never merged again"
    assert "l9 integrate PR #2" in log and (clone / "two.txt").is_file()
    assert (clone / "shared.txt").read_text(encoding="utf-8") == "one\nLATER\nthree\n"
    assert out["heads"]["2"] == s2


def test_a_merged_pr_whose_commit_is_missing_from_main_fails(h: Harness) -> None:
    head = h.pr(1, {"one.txt": "1\n"})
    # GitHub says merged, but the named commit is not on main (e.g. merged into another base).
    h.merged(1, head, [{"filename": "one.txt", "status": "added"}])
    h.train([1])
    rc, out = h.build("--candidate", "m2")
    assert rc == 1, out
    assert out["status"] == "stopped" and out["reason"] == "merged_pr_not_on_base"
    assert out["failed"] == [1]
    [verdict] = out["merged_prs"]
    assert verdict["verdict"] == "fail"
    assert any("not an ancestor of the base" in r for r in verdict["reasons"])
    assert any("one.txt (absent on the base)" in r for r in verdict["reasons"])


def test_a_merged_pr_with_its_footprint_missing_fails(h: Harness) -> None:
    h.pr(1, {"gone.txt": "g\n"})
    squash = _squash_onto_main(h, {"gone.txt": "g\n"})
    _git(h.origin, "rm", "-q", "gone.txt")
    _git(h.origin, "commit", "-q", "-m", "drop it again")
    h.merged(
        1,
        squash,
        [{"filename": "gone.txt", "status": "added"}, {"filename": "a.txt", "status": "removed"}],
    )
    h.train([1])
    rc, out = h.build("--candidate", "m3")
    assert rc == 1, out
    [verdict] = out["merged_prs"]
    assert verdict["verdict"] == "fail"
    assert verdict["reasons"] == [
        "file footprint not on the base: a.txt (still present on the base), "
        "gone.txt (absent on the base)"
    ]


def test_merged_without_a_merge_commit_fails(h: Harness) -> None:
    h.pr(1, {"one.txt": "1\n"})
    h.merged(1, None, [])
    h.train([1])
    rc, out = h.build("--candidate", "m4")
    assert rc == 1 and out["merged_prs"][0]["reasons"] == [
        "GitHub reports it merged but names no merge commit"
    ]


def test_an_open_pr_is_unchanged(h: Harness) -> None:
    s1 = h.pr(1, {"one.txt": "1\n"})
    h.train([1])
    rc, out = h.build("--candidate", "m5")
    assert rc == 0, out
    assert out["merged_prs"] == []
    assert out["heads"] == {"1": s1}
    clone = Path(out["clone"])
    assert "l9 integrate PR #1" in _git(clone, "log", "--format=%s", "refs/l9/base..HEAD")


def test_unreadable_pr_states_stop_the_build(h: Harness) -> None:
    h.pr(1, {"one.txt": "1\n"})
    h.train([1])
    bad = h.root / "bad-states.json"
    bad.write_text("{}", encoding="utf-8")
    rc, out = h.build("--candidate", "m6", "--pr-states-file", str(bad))
    assert rc == 2, out
    assert "no pull state for #1" in json.dumps(out)
