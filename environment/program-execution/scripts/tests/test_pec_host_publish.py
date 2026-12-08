"""A verified container run publishes from the host (lane PEC-HOST-PUBLISH).

A PEC container mounts the host run directory at its HOME (``/pec/home``), so
every path the runner writes into ``runtime/LAUNCH.json`` is a container path
(``/pec/home/.l9/...``). ``make -f ops/make/program-execution.mk pec-publish``
run on the host then read those paths verbatim and failed with "launch pointer
names no target/blueprint", so a finished run could not be published without
re-running it.

The host publish re-roots the pointer: its own ``pec_workspace`` field names
the container ``.l9`` root (``<root>/programs/<cid>``), and the directory the
publish found the pointer in names the host one. A path under the container
root maps onto the host root; the integration worktree's git links, written
inside the container, are repaired to the host paths. A path that is neither
under that root nor present on the host is refused, never guessed. A pointer
whose paths are already this machine's (container-native publish,
``campaign.until: pr``) is used exactly as before.

The run is simulated by building the campaign under one directory (the
"container" home) and moving it to another (the host run directory), which is
what the bind mount amounts to as far as recorded absolute paths go.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import types
import unittest
import unittest.mock
from pathlib import Path

_TESTS_DIR = Path(__file__).resolve().parent
if str(_TESTS_DIR) not in sys.path:
    sys.path.insert(0, str(_TESTS_DIR))

from test_run_campaign import _load  # type: ignore[import-not-found]  # noqa: E402

PE_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = PE_ROOT / "scripts/run_campaign.py"
PUBLISH = PE_ROOT / "scripts/campaign_publish.py"
CID = "host-publish-v1"
BRANCH = f"campaign/{CID}"
GIT_ENV = {
    **os.environ,
    "GIT_AUTHOR_NAME": "t",
    "GIT_AUTHOR_EMAIL": "t@example.invalid",
    "GIT_COMMITTER_NAME": "t",
    "GIT_COMMITTER_EMAIL": "t@example.invalid",
    "GIT_CONFIG_GLOBAL": os.devnull,
    "GIT_CONFIG_NOSYSTEM": "1",
}


def _git(cwd: Path, *args: str) -> str:
    done = subprocess.run(
        ["git", "-C", str(cwd), *args],
        capture_output=True,
        text=True,
        env=GIT_ENV,
        check=True,
    )
    return done.stdout.strip()


def _build_campaign(home: Path, *, pointer: dict[str, str] | None = None) -> None:
    """A finished campaign under ``home/.l9``, every recorded path naming ``home``."""
    l9 = home / ".l9"
    target = l9 / "program-worktrees" / CID
    blueprint = l9 / "blueprints" / CID
    pec = l9 / "programs" / CID
    target.mkdir(parents=True)
    blueprint.mkdir(parents=True)
    (pec / "runtime").mkdir(parents=True)
    _git(target, "init", "-q", "-b", "main")
    (target / "README.md").write_text("base\n", encoding="utf-8")
    _git(target, "add", "README.md")
    _git(target, "commit", "-q", "-m", "base")
    _git(target, "branch", BRANCH)
    integration = pec / "integration" / BRANCH.replace("/", "__")
    integration.parent.mkdir(parents=True)
    _git(target, "worktree", "add", "-q", str(integration), BRANCH)
    launch = {
        "schema": "l9.program-execution.launch-pointer.v1",
        "campaign_id": CID,
        "pec_workspace": str(pec),
        "blueprint": str(blueprint),
        "target_worktree": str(target),
        "host_worktree": "/workspace",
    }
    launch.update(pointer or {})
    (pec / "runtime" / "LAUNCH.json").write_text(json.dumps(launch), encoding="utf-8")


class HostPublishTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.mod = _load("run_campaign_host_publish", SCRIPT)
        cls.publish = _load("campaign_publish_host_publish", PUBLISH)

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name).resolve()
        self.calls: list[dict] = []

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _container_run_on_host(self, name: str = "pec-run-1", **pointer: str) -> Path:
        """Build under a container home, then move it where the host keeps the run."""
        container_home = self.root / "pec" / "home"
        _build_campaign(container_home, pointer=pointer or None)
        run_dir = self.root / "runs" / name
        run_dir.parent.mkdir(parents=True, exist_ok=True)
        container_home.rename(run_dir)
        self.assertFalse(container_home.exists())
        return run_dir / ".l9"

    def _stub_publisher(self) -> types.SimpleNamespace:
        real = self.publish

        def publish_campaign(**kwargs):
            self.calls.append(kwargs)
            # The publisher's own resolver must accept the integration worktree
            # on the host: a stale container gitdir link is INTEGRATION_WORKTREE_FOREIGN.
            workspace = real.resolve_integration_worktree(
                real._run_child(), kwargs["pec_workspace"], kwargs["target"], BRANCH
            )
            return {"status": "published", "workspace": str(workspace)}

        return types.SimpleNamespace(
            publish_campaign=publish_campaign, PublicationError=real.PublicationError
        )

    def _publish(self, l9_root: Path | None, *args: str) -> tuple[int, str]:
        stub = self._stub_publisher()
        loader = self.mod._load_script

        def load_script(name, path):
            return stub if name == "campaign_publish" else loader(name, path)

        err: list[str] = []
        # CL16 (#1656) renames admit_operator_invocation to admit_invocation;
        # the authority check is not under test here, whichever name is live.
        admit = (
            "admit_invocation"
            if hasattr(self.mod, "admit_invocation")
            else "admit_operator_invocation"
        )
        with (
            unittest.mock.patch.object(self.mod, "_load_script", side_effect=load_script),
            unittest.mock.patch.object(self.mod, "all_required_tasks_completed", return_value=True),
            unittest.mock.patch.object(self.mod, admit, return_value=({"route": "t"}, {})),
            unittest.mock.patch.object(self.mod, "remote_lineage_ref", return_value="origin/main"),
            unittest.mock.patch.object(self.mod, "publication_stack", return_value=None),
            unittest.mock.patch("sys.stderr", new_callable=_Capture, sink=err),
            unittest.mock.patch("sys.stdout", new_callable=_Capture, sink=[]),
        ):
            root = ["--l9-root", str(l9_root)] if l9_root is not None else []
            code = self.mod.publish_command(["--campaign", CID, *root, *args])
        return code, "".join(err)

    # -- each run publishes through its own receipt -------------------------------------

    def _receipt(self, ws: Path, name: str, **fields: object) -> Path:
        """The per-run receipt pec_container writes in the shared WS."""
        path = ws / ".l9" / "pec-container" / "runs" / name / "receipt.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "schema": "l9.pec-container.receipt/v1",
            "container_name": name,
            "run_dir": str(self.root / "runs" / name),
            "status": "succeeded",
        }
        payload.update(fields)
        path.write_text(json.dumps(payload), encoding="utf-8")
        return path

    def test_two_runs_on_one_workspace_each_publish_their_own_receipt(self) -> None:
        ws = self.root / "ws"
        runs = ("pec-lane-20261208T000000Z-aaaaaa", "pec-lane-20261208T000000Z-bbbbbb")
        receipts = {}
        for name in runs:
            self._container_run_on_host(name)
            receipts[name] = self._receipt(ws, name)
        for name in reversed(runs):
            code, err = self._publish(None, "--pec-receipt", str(receipts[name]))
            self.assertEqual(code, 0, err)
            call = self.calls[-1]
            l9 = self.root / "runs" / name / ".l9"
            self.assertEqual(call["pec_workspace"], l9 / "programs" / CID)
            self.assertEqual(call["target"], l9 / "program-worktrees" / CID)
        self.assertEqual(len(self.calls), 2)

    def test_a_receipt_that_is_not_a_pec_container_receipt_is_refused(self) -> None:
        name = "pec-lane-20261208T000000Z-cccccc"
        self._container_run_on_host(name)
        ws = self.root / "ws"
        for bad in (
            {"schema": "something/else"},
            {"run_dir": ""},
            {"container_name": "pec-lane-other"},
        ):
            with self.subTest(bad=bad):
                code, err = self._publish(
                    None, "--pec-receipt", str(self._receipt(ws, name, **bad))
                )
                self.assertNotEqual(code, 0)
                self.assertIn("PEC_RECEIPT_INVALID", err)
        self.assertEqual(self.calls, [])

    def test_a_receipt_and_an_l9_root_together_are_refused(self) -> None:
        name = "pec-lane-20261208T000000Z-dddddd"
        l9 = self._container_run_on_host(name)
        receipt = self._receipt(self.root / "ws", name)
        code, err = self._publish(l9, "--pec-receipt", str(receipt))
        self.assertNotEqual(code, 0)
        self.assertEqual(self.calls, [])

    def test_the_make_target_forwards_the_receipt(self) -> None:
        fragment = PE_ROOT.parents[1] / "ops" / "make" / "program-execution.mk"
        done = subprocess.run(
            [
                "make",
                "-n",
                "-f",
                str(fragment),
                "pec-publish",
                f"CAMPAIGN={CID}",
                "PEC_RECEIPT=/runs/r/receipt.json",
                "PYTHON=python3",
            ],
            capture_output=True,
            text=True,
            check=False,
            cwd=PE_ROOT.parents[1],
        )
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn('--pec-receipt "/runs/r/receipt.json"', done.stdout)

    # -- a container-path LAUNCH.json publishes from the host ----------------------------

    def test_a_container_path_pointer_publishes_from_the_host(self) -> None:
        l9 = self._container_run_on_host()
        code, err = self._publish(l9)
        self.assertEqual(code, 0, err)
        (call,) = self.calls
        self.assertEqual(call["target"], l9 / "program-worktrees" / CID)
        self.assertEqual(call["blueprint"], l9 / "blueprints" / CID)
        self.assertEqual(call["pec_workspace"], l9 / "programs" / CID)
        # The integration worktree resolved on the host, at its host path.
        integration = l9 / "programs" / CID / "integration" / BRANCH.replace("/", "__")
        self.assertEqual(_git(integration, "rev-parse", "--abbrev-ref", "HEAD"), BRANCH)

    def test_an_old_pointer_with_only_legacy_container_keys_is_re_rooted(self) -> None:
        """Pointers written before this lane carry only container paths; they still publish."""
        l9 = self._container_run_on_host()
        pointer = l9 / "programs" / CID / "runtime" / "LAUNCH.json"
        launch = json.loads(pointer.read_text(encoding="utf-8"))
        launch["target_tree"] = launch.pop("target_worktree")
        pointer.write_text(json.dumps(launch), encoding="utf-8")
        code, err = self._publish(l9)
        self.assertEqual(code, 0, err)
        self.assertEqual(self.calls[0]["target"], l9 / "program-worktrees" / CID)

    # -- an unresolvable path is refused, never guessed ----------------------------------

    def test_a_path_outside_the_container_root_is_refused(self) -> None:
        l9 = self._container_run_on_host(blueprint="/pec/campaign/blueprint-elsewhere")
        code, err = self._publish(l9)
        self.assertNotEqual(code, 0)
        self.assertEqual(self.calls, [])
        self.assertIn("blueprint", err)
        self.assertIn("/pec/campaign/blueprint-elsewhere", err)
        self.assertIn("LAUNCH_PATH_UNRESOLVED", err)

    def test_a_re_rooted_path_missing_on_the_host_is_refused(self) -> None:
        l9 = self._container_run_on_host()
        (l9 / "blueprints" / CID).rmdir()
        code, err = self._publish(l9)
        self.assertNotEqual(code, 0)
        self.assertEqual(self.calls, [])
        self.assertIn("LAUNCH_PATH_UNRESOLVED", err)
        self.assertIn(str(l9 / "blueprints" / CID), err)

    def test_a_pointer_with_no_recorded_workspace_cannot_be_re_rooted(self) -> None:
        l9 = self._container_run_on_host(pec_workspace="")
        code, err = self._publish(l9)
        self.assertNotEqual(code, 0)
        self.assertEqual(self.calls, [])
        self.assertIn("LAUNCH_PATH_UNRESOLVED", err)

    # -- container-native publish is unchanged --------------------------------------------

    def test_container_native_publish_uses_the_pointer_unchanged(self) -> None:
        """`campaign.until: pr` inside the container: the pointer's paths are this machine's."""
        home = self.root / "home"
        _build_campaign(home)
        l9 = home / ".l9"
        integration = l9 / "programs" / CID / "integration" / BRANCH.replace("/", "__")
        link_before = (integration / ".git").read_text(encoding="utf-8")
        code, err = self._publish(l9)
        self.assertEqual(code, 0, err)
        (call,) = self.calls
        self.assertEqual(call["target"], l9 / "program-worktrees" / CID)
        self.assertEqual(call["blueprint"], l9 / "blueprints" / CID)
        # Nothing was repaired: the worktree link is byte-identical.
        self.assertEqual((integration / ".git").read_text(encoding="utf-8"), link_before)

    def test_the_pr_stage_and_host_publish_share_one_pointer_reader(self) -> None:
        """The runner's pr stage (default_make_pr) and per-task publish read LAUNCH.json alike."""
        import inspect

        for function in (self.mod.default_make_pr, self.mod.default_publish_task):
            self.assertIn("_launch_target(", inspect.getsource(function))


class _Capture:
    """A minimal text sink for stdout/stderr while publish_command runs."""

    def __init__(self, sink: list[str]) -> None:
        self.sink = sink

    def write(self, text: str) -> int:
        self.sink.append(text)
        return len(text)

    def flush(self) -> None:
        return None


if __name__ == "__main__":
    unittest.main()
