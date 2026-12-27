#!/usr/bin/env python3
"""memory_prefetch must no-op outside a canonical Claude surface."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

CLAUDE_DIR = Path(__file__).resolve().parents[1]
ROOT = CLAUDE_DIR.parents[3]
PREFETCH = CLAUDE_DIR / "hooks" / "memory_prefetch.py"

_MARKERS = (
    "CURSOR_AGENT",
    "CLAUDECODE",
    "CLAUDE_CODE_REMOTE",
    "CLAUDE_CODE_ENTRYPOINT",
    "CLAUDE_CODE_SESSION_ID",
    "L9_GOVERNANCE_SURFACE",
)


def _run(env_extra: dict[str, str], stdin: str = "{}") -> subprocess.CompletedProcess[str]:
    env = {k: v for k, v in os.environ.items() if k not in _MARKERS}
    env.update(env_extra)
    return subprocess.run(
        [sys.executable, str(PREFETCH)],
        input=stdin,
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
        env=env,
    )


class PrefetchRuntimeGuardTests(unittest.TestCase):
    def test_unknown_no_session_id_skips_with_no_context(self) -> None:
        proc = _run({})
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stdout.strip(), "", "must emit no additionalContext")
        self.assertIn("skipped", proc.stderr)
        self.assertIn("canonical surface detector", proc.stderr)

    def test_cursor_wins_over_projected_claude_surface(self) -> None:
        proc = _run(
            {"CURSOR_AGENT": "1", "L9_GOVERNANCE_SURFACE": "claude-code"},
            stdin=json.dumps({"session_id": "cursor"}),
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stdout.strip(), "", "Cursor must receive no Claude hydrate context")
        self.assertIn("skipped", proc.stderr)

    def test_claude_marker_does_not_take_the_skip_branch(self) -> None:
        # Empty contract dir means main() may still exit 0 early, but the
        # canonical surface skip line must not be the reason.
        proc = _run({"CLAUDECODE": "1"}, stdin=json.dumps({"session_id": "t"}))
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertNotIn("canonical surface detector says this is not Claude", proc.stderr)

    def test_explicit_session_id_remains_a_repair_override(self) -> None:
        proc = subprocess.run(
            [sys.executable, str(PREFETCH), "--session-id", "repair-session"],
            input="{}",
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
            env={k: v for k, v in os.environ.items() if k not in _MARKERS},
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertNotIn("canonical surface detector says this is not Claude", proc.stderr)

    def test_session_start_hydrates_once_and_never_compiles_or_searches(self) -> None:
        """MEMORY_ON_V1: one bounded client hydrate; no search, conflicts or packet compile."""
        text = PREFETCH.read_text(encoding="utf-8")
        for forbidden in (
            "compile_and_format",
            "canonical_hydrate",
            ".search(",
            ".conflicts(",
            "classify_hydrate_state",
        ):
            self.assertNotIn(forbidden, text)
        self.assertEqual(text.count("client.hydrate("), 1)
        self.assertIn("client.health()", text)
        self.assertNotIn("_claude_runtime_marker_present", text)
        self.assertNotIn('agent_id="claude-code"', text)
        self.assertNotIn('or ["cursor-governance"]', text)

    def test_prefetch_agent_id_follows_canonical_surface(self) -> None:
        sys.path.insert(0, str(PREFETCH.parent))
        import memory_prefetch as prefetch

        self.assertEqual(prefetch.prefetch_agent_id({"CURSOR_AGENT": "1"}), "cursor")
        self.assertEqual(
            prefetch.prefetch_agent_id(
                {"CURSOR_AGENT": "1", "L9_GOVERNANCE_SURFACE": "claude-code"}
            ),
            "cursor",
        )
        # DERIVED from host markers, never configured (ops/memory/agent_identity.py).
        self.assertEqual(prefetch.prefetch_agent_id({"CLAUDECODE": "1"}), "claude-code")
        self.assertEqual(
            prefetch.prefetch_agent_id(
                {
                    "CLAUDECODE": "1",
                    "CLAUDE_CODE_REMOTE": "true",
                    "CLAUDE_CODE_ENTRYPOINT": "remote_mobile",
                }
            ),
            "claude-code",
        )
        # No host marker, no identity: a governance-surface string is not evidence.
        self.assertEqual(prefetch.prefetch_agent_id({"L9_GOVERNANCE_SURFACE": "claude-code"}), "")
        # An unrecognized remote entrypoint keeps the actor and leaves the
        # surface unknown. The assertion is the same object the writer stamps.
        remote = {"CLAUDECODE": "1", "CLAUDE_CODE_REMOTE": "true"}
        self.assertEqual(prefetch.prefetch_agent_id(remote), "claude-code")
        from ops.memory.agent_identity import resolve_surface_id
        from ops.memory.print_agent_assertion_env import build_runtime_identity_assertion

        self.assertEqual(resolve_surface_id(remote), "")
        dims = build_runtime_identity_assertion(remote)["resolved_dimensions"]
        self.assertEqual(dims["actor_identity"], "l9.actor-registry/global@1#claude-code")
        self.assertEqual(dims["surface_identity"], "unknown")
        self.assertNotIn("constellation_identity", dims)

    def test_a_degraded_read_is_shown_to_the_user(self) -> None:
        """Degraded memory health is a user-visible systemMessage."""
        sys.path.insert(0, str(PREFETCH.parent))
        import memory_prefetch as prefetch

        quiet = prefetch.hook_session_start_payload("ctx")
        self.assertNotIn("systemMessage", quiet, "a healthy session adds nothing")
        loud = prefetch.hook_session_start_payload(
            "ctx", prefetch._loud_status("DEGRADED at session start: x")
        )
        self.assertEqual(loud["systemMessage"], "L9 MEMORY — DEGRADED at session start: x")

    def test_additional_context_is_a_string_not_an_array(self) -> None:
        """SESSION_START_SPEC §3: ``additionalContext`` is a string.

        An array is not concatenated by the host — it is not injected at all,
        so the prefetch can hydrate successfully and still deliver nothing.
        The wire type is therefore asserted directly, since that is the
        property the host contract turns on.
        """
        sys.path.insert(0, str(PREFETCH.parent))
        import memory_prefetch as prefetch

        context = (
            "L9 memory: HEALTH-ONLY at SessionStart (no records read, nothing hydrated)\n"
            "transport=memory-control-plane/v1\n"
            "namespace=cursor-governance\n"
            "law=CANONICAL_LAW §8"
        )
        payload = prefetch.hook_session_start_payload(context)
        emitted = payload["hookSpecificOutput"]["additionalContext"]
        self.assertIsInstance(emitted, str)
        self.assertNotIsInstance(emitted, list)
        self.assertEqual(emitted, context)
        self.assertEqual(payload["hookSpecificOutput"]["hookEventName"], "SessionStart")

        # Assert the shape on the wire form too — that is what the host parses.
        rendered = json.dumps(payload, ensure_ascii=False, indent=2)
        reparsed = json.loads(rendered)
        self.assertIsInstance(reparsed["hookSpecificOutput"]["additionalContext"], str)
        self.assertEqual(reparsed["hookSpecificOutput"]["additionalContext"], context)

        # Readability of the *content* is still guaranteed: ensure_ascii=False
        # keeps the section sign literal rather than §-escaped.
        self.assertIn("CANONICAL_LAW §8", rendered)
        self.assertNotIn("\\u00a7", rendered)

    def test_false_packet_boolean_is_not_degraded(self) -> None:
        sys.path.insert(0, str(ROOT / "ops" / "scripts"))
        from classify_hydrate_state import classify

        markdown = '```json\n{"degraded": false, "hydrate_stats": {"close_gap": false}}\n```'
        self.assertEqual(classify(markdown), (False, ""))


class _RecordingClient:
    """Stands in for MemoryControlPlaneClient; records every operation called."""

    def __init__(
        self,
        calls: list[str],
        healthy: bool,
        sections: list[tuple[str, str]] | None = None,
        hydrate_kwargs: list[dict] | None = None,
        envelope: object | None = None,
        hydrate_status: str = "OK",
        health_status: str | None = None,
        dropped: object = ...,
    ) -> None:
        self.hydrate_status = hydrate_status
        #: ``None`` keeps the ``healthy`` mapping (OK / CANONICAL_UNAVAILABLE).
        self.health_status = health_status
        #: ``...`` leaves ``dropped_record_ids`` off the receipt entirely.
        self.dropped = dropped
        self.calls = calls
        self.healthy = healthy
        self.sections = sections or []
        self.hydrate_kwargs = hydrate_kwargs if hydrate_kwargs is not None else []
        self.binding = type("Binding", (), {"ok": True, "reasons": []})()
        #: ``None`` stands for "no envelope check" (the hydrate path under test);
        #: an envelope object is consulted exactly as the hook consults it.
        self.envelope = envelope

    def hydrate(self, task: str, **kwargs):
        """A fake hosted hydrate: the receipt carries ``self.sections``."""
        self.calls.append("hydrate")
        self.hydrate_kwargs.append({"task": task, **kwargs})
        status = type("Status", (), {"value": self.hydrate_status})()
        if self.hydrate_status != "OK":
            # The client's own spelling of a hosted receipt that failed validation.
            return type(
                "Outcome",
                (),
                {
                    "ok": False,
                    "status": status,
                    "error": "hosted hydrate receipt failed validation",
                    "receipt": None,
                },
            )()
        sections = tuple(
            type("Section", (), {"memory_class": cls, "content": content})()
            for cls, content in self.sections
        )
        fields: dict[str, object] = {"sections": sections}
        if self.dropped is not ...:
            fields["dropped_record_ids"] = self.dropped
        receipt = type("Receipt", (), fields)()
        return type("Outcome", (), {"ok": True, "status": status, "receipt": receipt})()

    def health(self):
        self.calls.append("health")
        value = self.health_status or ("OK" if self.healthy else "CANONICAL_UNAVAILABLE")
        ok = value == "OK"
        status = type("Status", (), {"value": value})()
        return type(
            "Outcome",
            (),
            {"ok": ok, "status": status, "error": None if ok else f"health {value}"},
        )()

    def __getattr__(self, name: str):
        def _record(*_args, **_kwargs):
            self.calls.append(name)
            raise AssertionError(f"SessionStart must not call memory.{name}")

        return _record


class HealthOnlySessionStartTests(unittest.TestCase):
    """MEMORY_ON_V1: the intercepted call list at SessionStart is ``health`` then, when
    healthy and a namespace resolves, exactly one bounded ``hydrate``."""

    def _run_main(
        self,
        *,
        healthy: bool,
        namespaces: list[str],
        sections: list[tuple[str, str]] | None = None,
        hydrate_kwargs: list[dict] | None = None,
        env: dict[str, str] | None = None,
        envelope: object | None = None,
        hydrate_status: str = "OK",
        health_status: str | None = None,
        dropped: object = ...,
    ):
        import contextlib
        import io
        import tempfile
        from unittest import mock

        sys.path.insert(0, str(PREFETCH.parent))
        import memory_prefetch as prefetch

        calls: list[str] = []
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "repo"
            (workspace / ".git").mkdir(parents=True)
            out = io.StringIO()
            event = json.dumps({"session_id": "chat-1", "transcript_path": ""})
            with (
                mock.patch.dict(
                    os.environ,
                    {
                        "CLAUDE_PROJECT_DIR": str(workspace),
                        "CLAUDECODE": "1",
                        # Deterministic carrier: the stub stands in for the hosted
                        # client unless a test names another carrier.
                        "L9_MEMORY_HOOK_CARRIER": "hosted",
                        **(env or {}),
                    },
                ),
                mock.patch.object(prefetch, "is_claude_gate_surface", return_value=True),
                mock.patch.object(
                    prefetch.mb,
                    "memory_client",
                    lambda *_a, **_k: _RecordingClient(
                        calls,
                        healthy,
                        sections,
                        hydrate_kwargs,
                        envelope,
                        hydrate_status,
                        health_status,
                        dropped,
                    ),
                ),
                mock.patch.object(prefetch.mb, "ensure_importable", lambda *_a, **_k: None),
                mock.patch.object(prefetch, "_local_namespaces", lambda _roots: list(namespaces)),
                mock.patch.object(sys, "argv", ["memory_prefetch.py"]),
                mock.patch.object(sys, "stdin", io.StringIO(event)),
                contextlib.redirect_stdout(out),
            ):
                self.assertEqual(prefetch.main(), 0)
                receipts = sorted((workspace / ".l9" / "memory" / "receipts").glob("*.json"))
                receipt = json.loads(receipts[0].read_text()) if receipts else {}
        return calls, json.loads(out.getvalue()), receipt

    def test_healthy_session_start_hydrates_once_and_injects_the_resume(self) -> None:
        kwargs: list[dict] = []
        calls, payload, receipt = self._run_main(
            healthy=True,
            namespaces=["repo-ns", "other-ns"],
            sections=[("decision", "Use the hosted carrier for hook reads.")],
            hydrate_kwargs=kwargs,
        )
        self.assertEqual(calls, ["health", "hydrate"])
        self.assertEqual(kwargs[0]["read_namespace_hints"], ["repo-ns", "other-ns"])
        self.assertEqual(kwargs[0]["max_records"], 40)
        self.assertEqual(kwargs[0]["token_budget"], 2000)
        context = payload["hookSpecificOutput"]["additionalContext"]
        self.assertIsInstance(context, str)
        self.assertIn("hydrate=hydrated", context)
        self.assertIn("### memory resume", context)
        self.assertIn("Use the hosted carrier for hook reads.", context)
        self.assertNotIn("systemMessage", payload)
        self.assertEqual(receipt["status"], "prefetched")
        self.assertEqual(receipt["session_hydrate"], "hydrated")

    def test_an_empty_hydrate_injects_nothing_and_stays_health_only(self) -> None:
        calls, payload, receipt = self._run_main(healthy=True, namespaces=["repo-ns"])
        self.assertEqual(calls, ["health", "hydrate"])
        context = payload["hookSpecificOutput"]["additionalContext"]
        self.assertIn("hydrate=empty", context)
        self.assertNotIn("### memory resume", context)
        self.assertEqual(receipt["status"], "health_only")

    def test_an_envelope_without_hydrate_skips_the_resume_without_a_call(self) -> None:
        """An envelope without hydrate (here a health-only one) skips the resume."""
        from ops.memory.hook_envelope import envelope_for

        envelope = envelope_for("manus-session-start")
        self.assertFalse(envelope.permits("hydrate"))
        calls, payload, receipt = self._run_main(
            healthy=True, namespaces=["repo-ns"], envelope=envelope
        )
        self.assertEqual(calls, ["health"])
        context = payload["hookSpecificOutput"]["additionalContext"]
        self.assertIn("hydrate=skipped (envelope does not admit hydrate)", context)
        self.assertNotIn("systemMessage", payload)
        self.assertEqual(receipt["status"], "health_only")

    def test_the_relay_carrier_skips_the_hydrate_without_a_call(self) -> None:
        """On relay a hook read answers from container scratch (MEMORY_ON_V1 forbids it)."""
        calls, payload, receipt = self._run_main(
            healthy=True,
            namespaces=["repo-ns"],
            sections=[("decision", "scratch record that must not be injected")],
            env={"L9_MEMORY_HOOK_CARRIER": "relay"},
        )
        self.assertEqual(calls, ["health"])
        context = payload["hookSpecificOutput"]["additionalContext"]
        self.assertIn("hydrate=skipped (relay carrier)", context)
        self.assertNotIn("scratch record", context)
        self.assertEqual(receipt["session_hydrate"], "skipped (relay carrier)")
        self.assertEqual(receipt["status"], "health_only")

    def test_session_start_resolves_the_carrier_once(self) -> None:
        """The resume skip and the carrier lines read one resolution (F-2216-1)."""
        from unittest import mock

        sys.path.insert(0, str(PREFETCH.parent))
        import memory_prefetch as prefetch

        real = prefetch._resolve_hook_carrier
        resolutions: list[object] = []

        def _counting():
            resolutions.append(real())
            return resolutions[-1]

        with mock.patch.object(prefetch, "_resolve_hook_carrier", _counting):
            _calls, payload, receipt = self._run_main(
                healthy=True, namespaces=["repo-ns"], env={"L9_MEMORY_HOOK_CARRIER": "relay"}
            )
        self.assertEqual(len(resolutions), 1)
        self.assertEqual(receipt["session_hydrate"], "skipped (relay carrier)")
        self.assertIn("hook_carrier=relay", payload["hookSpecificOutput"]["additionalContext"])

    def test_an_invalid_carrier_skips_the_hydrate_without_a_call(self) -> None:
        calls, payload, receipt = self._run_main(
            healthy=True, namespaces=["repo-ns"], env={"L9_MEMORY_HOOK_CARRIER": "bogus"}
        )
        self.assertNotIn("hydrate", calls)
        self.assertEqual(receipt["session_hydrate"], "skipped (invalid carrier)")

    def test_session_resume_on_relay_returns_the_skip_status(self) -> None:
        from unittest import mock

        sys.path.insert(0, str(PREFETCH.parent))
        import memory_prefetch as prefetch

        calls: list[str] = []
        client = _RecordingClient(calls, True, [("decision", "x")])
        with (
            mock.patch.dict(os.environ, {"L9_MEMORY_HOOK_CARRIER": "relay"}),
            mock.patch.object(prefetch.mb, "ensure_importable", lambda *_a, **_k: None),
        ):
            status, lines = prefetch._session_resume("s", ROOT, ["repo-ns"], client)
        self.assertEqual((status, lines), ("skipped (relay carrier)", []))
        self.assertEqual(calls, [])

    def test_an_invalid_hosted_receipt_is_reported_not_fatal(self) -> None:
        calls, payload, receipt = self._run_main(
            healthy=True, namespaces=["repo-ns"], hydrate_status="INVALID_RECEIPT"
        )
        self.assertEqual(calls, ["health", "hydrate"])
        context = payload["hookSpecificOutput"]["additionalContext"]
        self.assertIn("hydrate=INVALID_RECEIPT", context)
        self.assertNotIn("### memory resume", context)
        self.assertTrue(receipt["session_hydrate"].startswith("INVALID_RECEIPT"))
        self.assertEqual(receipt["status"], "health_only")

    def test_memory_disabled_skips_the_hydrate(self) -> None:
        calls, _payload, receipt = self._run_main(
            healthy=True, namespaces=["repo-ns"], env={"L9_MEMORY_ENABLED": "0"}
        )
        self.assertEqual(calls, ["health"])
        self.assertEqual(receipt["session_hydrate"], "skipped")

    def test_healthy_session_start_receipt_shape(self) -> None:
        calls, payload, receipt = self._run_main(healthy=True, namespaces=["repo-ns"])
        self.assertEqual(calls, ["health", "hydrate"])
        context = payload["hookSpecificOutput"]["additionalContext"]
        self.assertIn("health=OK", context)
        self.assertNotIn("facts_preview", context)
        self.assertNotIn("systemMessage", payload)
        self.assertEqual(receipt["status"], "health_only")
        self.assertEqual(receipt["memory_health"]["status"], "OK")
        self.assertNotIn("packet_ids", receipt)
        self.assertNotIn("hydrated_roots", receipt)
        self.assertTrue(receipt["roots"])

    def test_unhealthy_memory_is_degraded_and_loud_not_a_hydrate(self) -> None:
        calls, payload, receipt = self._run_main(healthy=False, namespaces=["repo-ns"])
        self.assertEqual(calls, ["health"])
        self.assertEqual(receipt["status"], "degraded")
        self.assertIn("CANONICAL_UNAVAILABLE", payload["systemMessage"])
        self.assertIn("Repository work is unaffected", payload["systemMessage"])

    def test_no_namespace_is_degraded_never_health_only(self) -> None:
        calls, _payload, receipt = self._run_main(healthy=True, namespaces=[])
        self.assertEqual(calls, ["health"])
        self.assertEqual(receipt["status"], "degraded")

    # -- State–Memory Integration M7: partial is not unavailable -----------------

    def test_a_partial_projection_still_hydrates_and_says_partial_not_down(self) -> None:
        """Canonical memory answered; only a projection is degraded (no fault)."""
        calls, payload, receipt = self._run_main(
            healthy=False,
            health_status="PARTIAL_PROJECTION_DEGRADED",
            namespaces=["repo-ns"],
            sections=[("decision", "A decision served by the canonical store.")],
        )
        self.assertEqual(calls, ["health", "hydrate"])
        self.assertEqual(receipt["status"], "prefetched")
        self.assertFalse(receipt["degraded"])
        self.assertEqual(receipt["memory_health"]["status"], "PARTIAL_PROJECTION_DEGRADED")
        context = payload["hookSpecificOutput"]["additionalContext"]
        self.assertIn("A decision served by the canonical store.", context)
        self.assertIn("PARTIAL at session start", payload["systemMessage"])
        self.assertNotIn("reads and writes may fail", payload["systemMessage"])

    def test_records_dropped_by_the_budget_are_reported(self) -> None:
        _calls, payload, _receipt = self._run_main(
            healthy=True,
            namespaces=["repo-ns"],
            sections=[("decision", "One served decision.")],
            dropped=("r1", "r2", "r3"),
        )
        context = payload["hookSpecificOutput"]["additionalContext"]
        self.assertIn("[partial: 3 matching record(s) not served", context)

    def test_unreported_coverage_is_said_unknown(self) -> None:
        _calls, payload, _receipt = self._run_main(
            healthy=True,
            namespaces=["repo-ns"],
            sections=[("decision", "One served decision.")],
            dropped=None,
        )
        context = payload["hookSpecificOutput"]["additionalContext"]
        self.assertIn("[coverage unknown:", context)

    def test_a_complete_resume_carries_no_partial_note(self) -> None:
        _calls, payload, _receipt = self._run_main(
            healthy=True,
            namespaces=["repo-ns"],
            sections=[("decision", "One served decision.")],
            dropped=(),
        )
        context = payload["hookSpecificOutput"]["additionalContext"]
        self.assertNotIn("[partial:", context)
        self.assertNotIn("[coverage unknown:", context)

    def test_boilerplate_session_closes_are_counted_not_injected(self) -> None:
        generic = (
            "session s{n} session_end:other: Continue work in .github | next: Resume from the "
            "canonical continuation and the user request | continuation=relayed | "
            "transcript=none | project=project"
        )
        real = (
            "session s9 session_end:other: Repair the Gate pin | next: Resume from the canonical "
            "continuation and the user request | continuation=relayed | transcript=none | "
            "project=Gate"
        )
        extra = generic.format(n=8) + " | head=abc1234"
        meta = "\n\n".join([generic.format(n=1), real, generic.format(n=2), extra])
        _calls, payload, _receipt = self._run_main(
            healthy=True,
            namespaces=["repo-ns"],
            sections=[("decision", "One served decision."), ("meta", meta)],
            dropped=(),
        )
        context = payload["hookSpecificOutput"]["additionalContext"]
        self.assertIn("One served decision.", context)
        self.assertIn(real, context)
        self.assertIn(extra, context, "a record that carries anything more is kept")
        self.assertNotIn("session s1 ", context)
        self.assertIn("[2 session-close record(s) left out", context)

    # -- State–Memory Integration M4 (CC-22 Q5a): legacy continuation is history --

    _SECTIONS = [
        ("decision", "Founder decision: memory complements State."),
        ("episodic", "PICKUP: PR #1 published; next=merge it"),
        ("meta", "session s1 session_end:other: next: Resume from the continuation"),
    ]

    def test_with_state_on_legacy_continuation_is_labelled_historical(self) -> None:
        _calls, payload, _receipt = self._run_main(
            healthy=True,
            namespaces=["repo-ns"],
            sections=self._SECTIONS,
            env={"L9_CTO_STATE_BACKEND": "1"},
        )
        context = payload["hookSpecificOutput"]["additionalContext"]
        self.assertIn("[episodic — historical; State holds current work", context)
        self.assertIn("[meta — historical; State holds current work", context)
        self.assertIn("[decision]\nFounder decision", context)  # knowledge is unlabelled
        self.assertIn("PICKUP: PR #1 published", context)  # kept as evidence, not dropped

    def test_with_state_off_the_resume_is_unchanged(self) -> None:
        _calls, payload, _receipt = self._run_main(
            healthy=True,
            namespaces=["repo-ns"],
            sections=self._SECTIONS,
            env={"L9_CTO_STATE_BACKEND": "0"},
        )
        context = payload["hookSpecificOutput"]["additionalContext"]
        self.assertIn("[episodic]\nPICKUP", context)
        self.assertNotIn("historical; State holds", context)


if __name__ == "__main__":
    unittest.main()
