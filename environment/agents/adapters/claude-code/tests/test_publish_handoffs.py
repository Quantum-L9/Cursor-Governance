#!/usr/bin/env python3
"""GV2-06: the publish writes both post-publish handoffs; the Stop hooks find them current.

Diagnosis this pins: ``memory_writeback.py`` and ``governance_handoff_writeback.py``
load ``.l9/memory/handoff.json`` / ``governance-handoff.json`` with
``pr_number`` = the ``number`` in ``.l9/pr/pr-summary.json``; the contracts
(``ops/memory/session_handoff.py``, ``ops/memory/governance_handoff.py``) raise
"pr_number N is not this publication (#M)" for any other number, so a handoff
written for the previous PR was demanded again after every publish.

``_publish_handoffs`` in ``ops/scripts/open_pr_after_gate.sh`` runs the real
generator (``ops/autonomy/session_debt.py handoff``) for the PR just published.
These tests run that function from the script itself, then run both real hooks.
"""

from __future__ import annotations

import importlib.util
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import types
import unittest
import unittest.mock as mock
from contextlib import redirect_stdout
from pathlib import Path

import pytest

CLAUDE_DIR = Path(__file__).resolve().parent.parent
HOOKS = CLAUDE_DIR / "hooks"
MEM = CLAUDE_DIR / "memory"
REPO_ROOT = CLAUDE_DIR.parents[3]
SCRIPT = REPO_ROOT / "ops" / "scripts" / "open_pr_after_gate.sh"
for _p in (str(MEM), str(HOOKS)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import memory_state as st  # noqa: E402

SESSION = "sess-publish-handoffs"
REPO = "Org/website-bot"


@pytest.fixture(autouse=True)
def _publish_path_writes_on(monkeypatch: pytest.MonkeyPatch) -> None:
    """Setup only (MEM-G12, CTO answer MEM-Q11): keep the switch-on behaviour.

    Automatic publish-path Memory writes are default off since MEM16
    (CANONICAL_LAW §8.18). These tests verify what the hook does when they run,
    so they set ``L9_MEMORY_PR_PUBLISH_WRITES=1``. The default-off witness is
    ``test_memory_writeback_announcement.py``.
    """
    monkeypatch.setenv("L9_MEMORY_PR_PUBLISH_WRITES", "1")


def _load(name: str, rel: str, deps: dict | None = None) -> types.ModuleType:
    spec = importlib.util.spec_from_file_location(name, REPO_ROOT / rel)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    with mock.patch.dict(sys.modules, {**(deps or {}), name: module}):
        spec.loader.exec_module(module)
    return module


# The tree under test, never the SSOT copy the hooks' ensure_importable() adds.
SESSION_HANDOFF = _load("ops.memory.session_handoff", "ops/memory/session_handoff.py")
GOVERNANCE = _load(
    "ops.memory.governance_handoff",
    "ops/memory/governance_handoff.py",
    {"ops.memory.session_handoff": SESSION_HANDOFF},
)
CONTRACT_MODULES = {
    "ops.memory.session_handoff": SESSION_HANDOFF,
    "ops.memory.governance_handoff": GOVERNANCE,
}


def _function(name: str) -> str:
    text = SCRIPT.read_text(encoding="utf-8")
    match = re.search(rf"^{name}\(\) \{{\n.*?^\}}\n", text, re.M | re.S)
    assert match, f"{name} not defined in open_pr_after_gate.sh"
    return match.group(0)


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), *args], check=True, capture_output=True, text=True
    ).stdout.strip()


class _Outcome:
    ok = True
    status = "OK"
    error = None
    receipt = types.SimpleNamespace(record_id="rec-gov", receipt_id=None)


class PublishHandoffsTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        base = Path(self._tmp.name).resolve()
        self.repo = base / "website-bot"
        self.repo.mkdir()
        _git(self.repo, "init", "-q", "-b", "feat/x")
        _git(self.repo, "config", "user.email", "t@example.com")
        _git(self.repo, "config", "user.name", "t")
        (self.repo / ".gitignore").write_text(".l9/\n", encoding="utf-8")
        _git(self.repo, "add", ".gitignore")
        _git(self.repo, "commit", "-q", "-m", "init")
        self.head = _git(self.repo, "rev-parse", "HEAD")
        self.gov = base / "gov"
        self.gov.mkdir()
        self.skip_log = base / "hook-skips.log"
        self.gov_writes: list[dict] = []
        self.closes: list[dict] = []

    # -- fixtures -------------------------------------------------------------
    def _env(self) -> dict[str, str]:
        return {
            "CLAUDE_PROJECT_DIR": str(self.repo),
            "CLAUDECODE": "1",
            "CLAUDE_CODE_REMOTE": "false",
            "CLAUDE_CODE_ENTRYPOINT": "cli",
            "CURSOR_AGENT": "",
            "L9_HOOK_SKIP_LOG": str(self.skip_log),
            "L9_SESSION_DEBT_ROOTS": str(self.repo),
        }

    def _prefetch(self) -> None:
        with mock.patch.dict(os.environ, self._env()):
            st.write_receipt(
                st.load_contract(),
                st.resolve_receipt_id(event={"session_id": SESSION}),
                {"status": "prefetched", "degraded": False, "hydrated_roots": [str(self.repo)]},
            )

    def _summary(self, number: int, intent_title: str | None = None) -> None:
        pr = self.repo / ".l9" / "pr"
        pr.mkdir(parents=True, exist_ok=True)
        time.sleep(0.01)  # the publish receipt post-dates this session's prefetch
        (pr / "pr-summary.json").write_text(
            json.dumps(
                {
                    "repo": REPO,
                    "number": number,
                    "head_sha": self.head,
                    "base": "main",
                    "head": "feat/x",
                    "title": f"commit-derived title #{number}",
                    "url": f"https://example.test/pr/{number}",
                }
            ),
            encoding="utf-8",
        )
        if intent_title is not None:
            (pr / "pr-intent.json").write_text(
                json.dumps({"schema": "l9.pr_intent.v1", "head": self.head, "title": intent_title}),
                encoding="utf-8",
            )

    def _run_function(
        self, number: int, script_dir: Path | None = None
    ) -> subprocess.CompletedProcess:
        body = (
            "set -euo pipefail\n"
            f'SCRIPT_DIR="{script_dir or SCRIPT.parent}"\n'
            f"{_function('_publish_handoffs')}\n"
            f'_publish_handoffs "{sys.executable}" "{self.repo}" "{number}"\n'
            'echo "PUBLISH-CONTINUES rc=$?"\n'
        )
        env = {**os.environ, "L9_SESSION_DEBT_ROOTS": str(self.repo)}
        return subprocess.run(
            ["bash", "-c", body],
            capture_output=True,
            text=True,
            check=False,
            timeout=180,
            env=env,
        )

    def _publish(self, number: int, intent_title: str | None = None) -> str:
        self._summary(number, intent_title)
        proc = self._run_function(number)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("PUBLISH-CONTINUES rc=0", proc.stdout)
        self.assertIn(f"Handoffs written for PR #{number}", proc.stdout, proc.stdout)
        return proc.stdout

    def _memory_stop(self) -> dict:
        """The hook's stdout: an announcement, or {"decision": "block"} for a demand."""

        def _close(**kwargs):
            self.closes.append(kwargs)
            return {
                "status": "closed_canonically",
                "group_id": "website-bot",
                "writes": [],
                "continuation": {"record_id": "rec-cont"},
            }

        stub = types.ModuleType("ops.graphiti.hydration.close_session")
        stub.close_session = _close
        with (
            mock.patch.dict(
                sys.modules, {"ops.graphiti.hydration.close_session": stub, **CONTRACT_MODULES}
            ),
            mock.patch.dict(os.environ, self._env(), clear=False),
        ):
            sys.modules.pop("memory_writeback", None)
            import memory_writeback as wb  # noqa: PLC0415

            out = io.StringIO()
            with (
                mock.patch.object(wb.pp, "publish_report", lambda *a, **k: "report: stubbed"),
                mock.patch.object(sys, "stdin", io.StringIO(json.dumps({"session_id": SESSION}))),
                redirect_stdout(out),
            ):
                self.assertEqual(wb.main(), 0)
        text = out.getvalue().strip()
        return json.loads(text) if text else {}

    def _assert_no_demand(self, output: dict) -> None:
        self.assertNotIn("decision", output, output.get("reason"))

    def _governance_stop(self) -> dict:
        test = self

        class _Client:
            def write(self, content, **kwargs):
                test.gov_writes.append({"content": content, **kwargs})
                return _Outcome()

        with (
            mock.patch.dict(sys.modules, CONTRACT_MODULES),
            mock.patch.dict(os.environ, self._env(), clear=False),
        ):
            sys.modules.pop("governance_handoff_writeback", None)
            import governance_handoff_writeback as gw  # noqa: PLC0415

            with (
                mock.patch.object(gw.mb, "memory_client", lambda *a, **k: _Client()),
                mock.patch.object(gw.mb, "find_governance_root", lambda: self.gov),
                mock.patch.object(gw.mb, "ensure_importable", lambda *a, **k: self.gov),
                mock.patch.object(gw, "_observe_bootstrap", lambda: None),
                mock.patch.object(gw.pp, "publish_report", lambda *a, **k: "report: stubbed"),
                mock.patch.object(sys, "stdin", io.StringIO(json.dumps({"session_id": SESSION}))),
                redirect_stdout(io.StringIO()),
            ):
                self.assertEqual(gw.main(), 0)
            path = st.receipt_path(st.load_contract(), f"{SESSION}{gw.RECEIPT_SUFFIX}")
            return json.loads(path.read_text(encoding="utf-8"))

    def _assert_governance_captured(self, receipt: dict, number: int) -> None:
        """Ran on the first Stop (not merely armed) with the brief captured.

        The generated brief reports no friction and nothing is observed, so the
        hook's contract is NOTHING TO REPORT with no record; NOT CAPTURED would
        mean it found no usable brief for this PR.
        """
        self.assertEqual(receipt["status"], "ran")
        self.assertEqual(receipt["publications"], [f"{REPO}#{number}@{self.head[:12]}"])
        self.assertIn("NOTHING TO REPORT", receipt["announcement"])
        self.assertNotIn("NOT CAPTURED", receipt["announcement"])

    def _assert_handoffs_name(self, number: int) -> None:
        repo_brief = SESSION_HANDOFF.load(self.repo, pr_number=number)
        governance_brief = GOVERNANCE.load(self.repo, pr_number=number)
        self.assertEqual(repo_brief["pr_number"], number)
        self.assertEqual(governance_brief["pr_number"], number)

    # -- acceptance -------------------------------------------------------------
    def test_publish_writes_both_handoffs_that_pass_their_contracts(self) -> None:
        self._publish(41, intent_title="Ship the checkout flow")
        self._assert_handoffs_name(41)
        brief = SESSION_HANDOFF.load(self.repo, pr_number=41)
        self.assertEqual(brief["objective"], "Ship the checkout flow")
        self.assertIn(f"{REPO}#41", brief["status"])
        self.assertIn(self.head[:12], brief["status"])

    def test_intent_for_another_head_is_not_used(self) -> None:
        self._summary(41)
        (self.repo / ".l9" / "pr" / "pr-intent.json").write_text(
            json.dumps({"schema": "l9.pr_intent.v1", "head": "0" * 40, "title": "stale"}),
            encoding="utf-8",
        )
        proc = self._run_function(41)
        self.assertIn("Handoffs written for PR #41", proc.stdout, proc.stdout + proc.stderr)
        self.assertEqual(
            SESSION_HANDOFF.load(self.repo, pr_number=41)["objective"],
            "commit-derived title #41",
        )

    def test_stop_hooks_issue_no_demand_after_the_publish(self) -> None:
        self._prefetch()
        self._publish(41)
        output = self._memory_stop()
        self._assert_no_demand(output)
        self.assertIn("L9 MEMORY HANDOFF — WRITTEN", output["systemMessage"])
        self.assertEqual(len(self.closes), 1)
        self.assertEqual(self.closes[0]["handoff"]["pr_number"], 41)
        receipt = self._governance_stop()
        self._assert_governance_captured(receipt, 41)

    def test_a_second_publish_regenerates_both_and_is_not_demanded(self) -> None:
        self._prefetch()
        self._publish(41)
        self._assert_no_demand(self._memory_stop())
        self._governance_stop()
        self._publish(57)
        self._assert_handoffs_name(57)
        with self.assertRaises(SESSION_HANDOFF.HandoffError):
            SESSION_HANDOFF.load(self.repo, pr_number=41)
        self._assert_no_demand(self._memory_stop())
        self.assertEqual(
            [c["publication"].split("@")[0] for c in self.closes],
            [
                f"{REPO}#41",
                f"{REPO}#57",
            ],
        )
        self._assert_governance_captured(self._governance_stop(), 57)

    def test_without_the_publish_step_the_hook_still_demands(self) -> None:
        """The baseline the diagnosis names: a handoff for another PR is rejected."""
        self._prefetch()
        self._publish(41)
        self._summary(57)  # a publish that did not regenerate the handoffs
        output = self._memory_stop()
        self.assertEqual(output.get("decision"), "block")
        self.assertIn("is not this publication (#57)", output["reason"])

    def test_a_failing_generator_never_changes_the_publish_exit_code(self) -> None:
        fake = Path(self._tmp.name) / "fake" / "scripts"
        (fake.parent / "autonomy").mkdir(parents=True)
        fake.mkdir()
        (fake.parent / "autonomy" / "session_debt.py").write_text(
            "import sys\nprint('generator exploded', file=sys.stderr)\nsys.exit(3)\n",
            encoding="utf-8",
        )
        self._summary(41)
        proc = self._run_function(41, script_dir=fake)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("PUBLISH-CONTINUES rc=0", proc.stdout)
        self.assertIn("WARN: post-publish handoffs not written", proc.stdout)
        self.assertIn("generator exploded", proc.stdout)
        self.assertFalse((self.repo / ".l9" / "memory" / "handoff.json").exists())

    def test_a_missing_summary_is_reported_and_never_fails_the_publish(self) -> None:
        proc = self._run_function(41)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("PUBLISH-CONTINUES rc=0", proc.stdout)
        self.assertIn("WARN: post-publish handoffs not written", proc.stdout)

    def test_the_publish_block_calls_the_generator_after_the_summary(self) -> None:
        text = SCRIPT.read_text(encoding="utf-8")
        summary = text.index('"$_pr_summary_py"')
        call = text.index('_publish_handoffs "${compose_python:-python3}" "$WS" "$pr_number"')
        subscribe = text.index('echo "--- subscribe (GitHub notifications')
        self.assertLess(summary, call)
        self.assertLess(call, subscribe)


if __name__ == "__main__":
    unittest.main()
