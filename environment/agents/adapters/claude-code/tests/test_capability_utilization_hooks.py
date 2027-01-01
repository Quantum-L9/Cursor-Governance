"""The two capability-utilization hooks, run as the host runs them: JSON on stdin.

L9-SCU-OPERATIONAL-CONSUMPTION-01. The decisions are tested in
``tests/ops/autonomy/test_capability_evidence.py``; this proves the adapters' wire
shape, that they use the repository's real vault inventory, and that a fault in
them never holds a tool call or a stop.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HOOKS = Path(__file__).resolve().parents[1] / "hooks"
SETTINGS = Path(__file__).resolve().parents[1] / "settings.template.json"
SESSION = "sess-scu-hook"


def _run(hook: str, payload: object, home: Path, **env: str) -> subprocess.CompletedProcess[str]:
    environ = {k: v for k, v in os.environ.items() if not k.startswith("L9_P")}
    environ.update({"HOME": str(home), **env})
    return subprocess.run(
        [sys.executable, str(HOOKS / hook)],
        input=payload if isinstance(payload, str) else json.dumps(payload),
        capture_output=True,
        text=True,
        env=environ,
        timeout=30,
        check=False,
    )


def _transcript(home: Path, *records: dict) -> str:
    path = home / "transcript.jsonl"
    path.write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")
    return str(path)


def _bash(tool_id: str, command: str) -> dict:
    block = {"type": "tool_use", "id": tool_id, "name": "Bash", "input": {"command": command}}
    return {"type": "assistant", "sessionId": SESSION, "message": {"content": [block]}}


def _result(tool_id: str, text: str, error: bool = False) -> dict:
    block = {"type": "tool_result", "tool_use_id": tool_id, "content": text, "is_error": error}
    return {"type": "user", "sessionId": SESSION, "message": {"content": [block]}}


def _ask(question: str, transcript: str = "", **extra: str) -> dict:
    return {
        "hook_event_name": "PreToolUse",
        "tool_name": "AskUserQuestion",
        "session_id": SESSION,
        "transcript_path": transcript,
        "cwd": "/work",
        "tool_input": {"questions": [{"question": question}]},
        **extra,
    }


class CapabilityUtilizationHookTests(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)

    def _log(self) -> list[dict]:
        path = self.home / ".claude" / "l9" / "skill-usage.jsonl"
        if not path.is_file():
            return []
        return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]

    def _stop_payload(self, transcript: str) -> dict:
        # The host always sends ``cwd``. Without it the hook reads the folder the tests
        # run from, and a fresh publication receipt there changes its answer.
        return {
            "hook_event_name": "Stop",
            "session_id": SESSION,
            "transcript_path": transcript,
            "cwd": str(self.home),
        }

    def test_credential_request_is_denied_on_the_real_inventory(self) -> None:
        result = _run(
            "capability_utilization_pretool.py",
            _ask("Please provide the GITHUB_TOKEN so I can read the checks."),
            self.home,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        output = json.loads(result.stdout)["hookSpecificOutput"]
        self.assertEqual(output["hookEventName"], "PreToolUse")
        self.assertEqual(output["permissionDecision"], "deny")
        self.assertIn("capability_bind.py --check GITHUB_TOKEN", output["permissionDecisionReason"])
        self.assertEqual([r["decision"] for r in self._log()], ["deny"])

    def test_request_after_an_unavailable_check_passes_and_is_recorded(self) -> None:
        transcript = _transcript(
            self.home,
            _bash("t1", "python3 ops/secrets/capability_bind.py --check GITHUB_TOKEN"),
            _result("t1", "GITHUB_TOKEN: unbound source=unbound", error=True),
        )
        result = _run(
            "capability_utilization_pretool.py",
            _ask("Please provide the GITHUB_TOKEN.", transcript),
            self.home,
        )
        self.assertEqual((result.returncode, result.stdout), (0, ""), result.stderr)
        rows = self._log()
        self.assertEqual(
            [(r["event"], r["subject"], r["outcome"]) for r in rows],
            [("capability_invocation", "GITHUB_TOKEN", "unavailable")],
        )
        self.assertNotIn("value", json.dumps(rows))

    def test_a_subagent_shares_the_parent_sessions_evidence(self) -> None:
        transcript = _transcript(
            self.home,
            _bash("t1", "python3 ops/secrets/capability_bind.py --for-host api.github.com"),
            _result("t1", "api.github.com GITHUB_TOKEN: bound source=env"),
        )
        result = _run(
            "capability_utilization_pretool.py",
            _ask("Please provide the GITHUB_TOKEN.", transcript, agent_id="agent-3"),
            self.home,
        )
        self.assertEqual((result.returncode, result.stdout), (0, ""), result.stderr)

    def test_program_execution_worker_is_exempt(self) -> None:
        result = _run(
            "capability_utilization_pretool.py",
            _ask("Please provide the GITHUB_TOKEN."),
            self.home,
            L9_PE_WORKER="1",
        )
        self.assertEqual((result.returncode, result.stdout), (0, ""), result.stderr)

    def test_other_tools_and_bad_input_pass_untouched(self) -> None:
        for payload in ("not json", "[]", {"tool_name": "Bash", "session_id": SESSION}):
            with self.subTest(payload=payload):
                result = _run("capability_utilization_pretool.py", payload, self.home)
                self.assertEqual((result.returncode, result.stdout), (0, ""))
        self.assertEqual(self._log(), [])

    def test_stop_records_use_and_only_records_when_switched_off(self) -> None:
        text = {"type": "text", "text": "Please provide the SONAR_TOKEN so I can continue."}
        transcript = _transcript(
            self.home,
            {"type": "user", "sessionId": SESSION, "message": {"content": "go"}},
            _bash("t1", 'python3 ops/scripts/topology_query.py find "router"'),
            _result("t1", "Quantum-L9/x @ abc: 2 match(es)\nsearched: Quantum-L9/x"),
            {"type": "assistant", "sessionId": SESSION, "message": {"content": [text]}},
        )
        payload = self._stop_payload(transcript)
        result = _run(
            "capability_utilization_stop.py", payload, self.home, L9_CAPABILITY_STOP_ENFORCE="0"
        )
        self.assertEqual((result.returncode, result.stdout), (0, ""), result.stderr)
        rows = self._log()
        self.assertEqual(
            [(r["event"], r.get("outcome") or r.get("decision")) for r in rows],
            [("capability_invocation", "succeeded"), ("enforcement_decision", "unchecked")],
        )
        enforced = _run("capability_utilization_stop.py", payload, self.home)
        self.assertEqual(enforced.stdout, "", "an obligation already reported is not raised again")

    def test_stop_records_a_live_graph_read_under_its_own_capability(self) -> None:
        graph = "python3 ops/autonomy/topology_ceg.py"
        transcript = _transcript(
            self.home,
            {"type": "user", "sessionId": SESSION, "message": {"content": "go"}},
            _bash("t1", f"{graph} dependents example-org/widget-lib"),
            _result("t1", json.dumps({"status": "NOT_OBSERVED", "dependents": []}, indent=2)),
            _bash("t2", f"{graph} feed --ceg /src/ceg --work /tmp/work"),
            _result("t2", json.dumps({"status": "OK"})),
            {
                "type": "assistant",
                "sessionId": SESSION,
                "message": {"content": [{"type": "text", "text": "Nothing observed."}]},
            },
        )
        payload = self._stop_payload(transcript)
        result = _run("capability_utilization_stop.py", payload, self.home)
        self.assertEqual((result.returncode, result.stdout), (0, ""), result.stderr)
        self.assertEqual(
            [(r["capability"], r["action"], r["subject"], r["outcome"]) for r in self._log()],
            [("graph", "dependents", "example-org/widget-lib", "not_observed")],
        )

    def test_stop_block_shape(self) -> None:
        text = {"type": "text", "text": "Could you paste the SONAR_TOKEN here?"}
        transcript = _transcript(
            self.home,
            {"type": "user", "sessionId": SESSION, "message": {"content": "go"}},
            {"type": "assistant", "sessionId": SESSION, "message": {"content": [text]}},
        )
        payload = self._stop_payload(transcript)
        result = _run("capability_utilization_stop.py", payload, self.home)
        decision = json.loads(result.stdout)
        self.assertEqual(decision["decision"], "block")
        self.assertIn("capability_bind.py --check SONAR_TOKEN", decision["reason"])

    def test_both_hooks_are_registered_as_observers_for_every_mode(self) -> None:
        hooks = json.loads(SETTINGS.read_text(encoding="utf-8"))["hooks"]
        pre = [g for g in hooks["PreToolUse"] if g.get("matcher") == "AskUserQuestion|Write"]
        self.assertEqual(len(pre), 1)
        self.assertIn("--class observer capability_utilization_pretool.py", str(pre[0]))
        stop = [h["command"] for g in hooks["Stop"] for h in g["hooks"]]
        self.assertTrue(
            any(c.endswith("--class observer capability_utilization_stop.py'") for c in stop)
        )


if __name__ == "__main__":
    unittest.main()
