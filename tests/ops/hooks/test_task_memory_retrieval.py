"""Retrieve before work: ordinary prompts reach Memory and Memory reaches the model.

CANONICAL_LAW MEMORY_BEFORE_WORK_V1, CG #1541, L9-UNIVERSAL-AGENT-MEMORY-01 G4-G7. Every case
uses an injected runner; nothing here contacts a memory service.
"""

from __future__ import annotations

import importlib.util
import json
import os
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "ops" / "hooks"))

import plan_memory_prefetch as hook  # noqa: E402

TASK = "Run the adapter tests in Cursor-Governance and fix what fails"


@pytest.fixture(autouse=True)
def _isolated(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setenv("L9_GOVERNANCE_DIR", str(ROOT))
    for name in ("L9_PLAN_MEMORY_PREFETCH", "L9_MEMORY_ENABLED", "GRAPHITI_MEMORY_ENABLED"):
        monkeypatch.delenv(name, raising=False)


def _hit(rid: str, content: str, *, lexical: float = 0.6, **record: Any) -> dict[str, Any]:
    return {
        "score": record.pop("score", 0.6),
        "matched_by": record.pop("matched_by", ["lexical"]),
        "factors": {"lexical": lexical, "projection": record.pop("projection", 0.0)},
        "record": {
            "record_id": rid,
            "memory_class": "insight",
            "namespace": "quantum-l9",
            "content": content,
            "tags": ["agent:claude-code"],
            "provenance": {"repository": "Quantum-L9/Cursor-Governance"},
            "temporal": {"recorded_at": "2026-12-21T19:29:05Z"},
            **record,
        },
    }


class Runner:
    """Records every child call; answers a search with ``hits``."""

    def __init__(self, hits: list[dict[str, Any]] | None = None, returncode: int = 0) -> None:
        self.hits = hits or []
        self.returncode = returncode
        self.calls: list[list[str]] = []

    def __call__(self, argv: list[str], *, cwd: Path, timeout: float = 0.0) -> SimpleNamespace:
        self.calls.append(argv)
        body = {"status": "OK", "receipt": {"hits": self.hits}} if not self.returncode else {}
        return SimpleNamespace(returncode=self.returncode, stdout=json.dumps(body), stderr="")


def _run(prompt: str, runner: Runner, session: str = "s1", **extra: Any) -> dict[str, Any]:
    return hook.run_for_payload(
        {"prompt": prompt, "session_id": session, **extra},
        workspace=ROOT,
        ordinary=True,
        runner=runner,
    )


@pytest.mark.parametrize(
    "prompt",
    [
        TASK,
        "Why is State not working on the hosted surface?",
        "Fix this CI failure in l9-deploy",
        "Review the pull request that refreshes Infisical tokens",
        "/coding-agent investigate the Gate timeout in production",
        "Investigate this architecture of the semantic compiler",
    ],
)
def test_engineering_prompts_are_retrieved_for(prompt: str) -> None:
    runner = Runner([_hit("r1", "a lesson")])
    assert _run(prompt, runner)["state"] == hook.STATE_HIT
    assert len(runner.calls) == 1


@pytest.mark.parametrize(
    "prompt",
    [
        "thanks, looks good",
        "ok go ahead",
        "yes",
        "continue",
        "What is the weather like in Paris today?",
        "/lcto",
        "",
        "<task-notification>build failed in Gate, fix the deploy</task-notification>",
        "<wake reason='external-event'>fix the failing test in repo.py</wake>",
        "look:\n```\nTraceback: test_gate.py failed with error E501 in repo\n```",
    ],
)
def test_other_prompts_never_reach_memory(prompt: str) -> None:
    """Small talk, bare commands, relayed messages and pasted blocks cost nothing."""
    runner = Runner([_hit("r1", "a lesson")])
    result = _run(prompt, runner)
    assert result["status"] == "SKIP"
    assert runner.calls == []
    assert hook.context_text(result) == ""


def test_the_request_is_one_wide_search_of_knowledge_classes_only() -> None:
    runner = Runner()
    _run(TASK, runner)
    (argv,) = runner.calls
    assert argv[argv.index("search") + 1] == "Run adapter tests Cursor-Governance fix fails"
    assert int(argv[argv.index("--limit") + 1]) >= 50, "a small limit loses older exact matches"
    classes = {argv[i + 1] for i, a in enumerate(argv) if a == "--memory-class"}
    assert classes == set(hook.KNOWLEDGE_CLASSES)
    assert not classes & {"meta", "episodic"}
    assert argv[argv.index("--surface") + 1] == "plan-prefetch"


def test_a_long_prompt_sends_a_bounded_query_that_keeps_code_terms() -> None:
    words = " ".join(f"subject{chr(97 + i)}" for i in range(26))
    terms = hook.query_terms(f"fix {words} in ops/memory/cli.py for GateStatePort")
    assert len(terms) <= hook.MAX_QUERY_TERMS
    assert {"ops/memory/cli.py", "GateStatePort"} <= set(terms)


def test_records_reach_the_model_with_id_source_and_no_authority() -> None:
    result = _run(TASK, Runner([_hit("70f1fa9e", "run python -m pytest from the root")]))
    text = hook.context_text(result)
    assert "[70f1fa9e] (insight, Quantum-L9/Cursor-Governance, 2026-12-21)" in text
    assert "run python -m pytest from the root" in text
    assert "grants nothing" in text and "memory_record_reuse" in text


def test_only_relevant_knowledge_is_shown_best_match_first() -> None:
    hits = [
        _hit("weak", "one shared word", lexical=0.17, score=0.99),
        _hit("close", "session closed", lexical=0.9, tags=["session-close"]),
        _hit("pickup", "x | next: y", lexical=0.9, tags=["session_continuation"]),
        _hit("good", "a match", lexical=0.5, score=0.7),
        _hit("best", "the match", lexical=0.8, score=0.6),
        _hit("meaning", "same idea, mostly other words", lexical=0.25, projection=1.0),
    ]
    result = _run(TASK, Runner(hits))
    assert [r["record_id"] for r in result["context"]] == ["best", "meaning", "good"]


def test_the_best_semantic_rank_alone_is_not_relevance() -> None:
    """Memory's semantic factor is 1 / (1 + rank): something always ranks first."""
    hits = [
        _hit("first", "nothing in common", lexical=0.0, projection=1.0),
        _hit("deep", "one shared word", lexical=0.17, projection=0.14),
    ]
    assert _run(TASK, Runner(hits))["context"] == []


def test_a_corrected_lesson_gives_way_to_its_correction() -> None:
    hits = [
        _hit("new", "do not pass --import-mode"),
        _hit("old", "pass --import-mode=prepend", matched_by=["lexical", "superseded-pending:new"]),
    ]
    assert [r["record_id"] for r in _run(TASK, Runner(hits))["context"]] == ["new"]


def test_one_shared_word_of_a_short_query_is_not_relevance() -> None:
    """One matched term is never enough, whatever its share of the query."""
    document = {"receipt": {"hits": [_hit("r", "text", lexical=0.34)]}}
    assert hook.relevant_records(document, ["fix", "alpha", "beta"]) == []


def test_the_context_is_bounded() -> None:
    hits = [_hit(f"r{i}", "word " * 1000) for i in range(30)]
    result = _run(TASK, Runner(hits))
    assert len(result["context"]) <= hook.CONTEXT_SECTION_LIMIT
    assert sum(len(r["content"]) for r in result["context"]) <= hook.CONTEXT_BUDGET_CHARS
    assert all(r["truncated"] for r in result["context"])


def test_the_same_task_is_searched_once_per_session_and_a_record_shown_once() -> None:
    runner = Runner([_hit("r1", "a lesson")])
    assert _run(TASK, runner)["state"] == hook.STATE_HIT
    again = _run("Fix what fails: run the adapter tests in Cursor-Governance", runner)
    assert again["status"] == "REUSED" and hook.context_text(again) == ""
    assert len(runner.calls) == 1

    other = _run("Debug the adapter tests of Constellation.Gate", runner)
    assert other["state"] == hook.STATE_NO_HIT, "r1 was already shown to this session"
    assert _run(TASK, runner, session="s2")["state"] == hook.STATE_HIT, "sessions are apart"


def test_memory_that_does_not_answer_is_said_once_and_asked_again_later() -> None:
    down = Runner(returncode=1)
    result = _run(TASK, down)
    assert result["state"] == hook.STATE_DEGRADED
    text = hook.context_text(result)
    assert "did not answer" in text and "not evidence" in text
    assert _run(TASK, Runner([_hit("r1", "a lesson")]))["state"] == hook.STATE_HIT


@pytest.mark.parametrize("remote, told", [("true", True), ("", False)])
def test_an_empty_container_store_is_not_an_answer(
    monkeypatch: pytest.MonkeyPatch, remote: str, told: bool
) -> None:
    """Seen 2026-12-27 with the network cut: "complete, no hits" from the container's store."""
    monkeypatch.setenv("CLAUDE_CODE_REMOTE", remote)

    class Scratch(Runner):
        def __call__(self, argv: list[str], *, cwd: Path, timeout: float = 0.0) -> SimpleNamespace:
            body = {"status": "NO_HITS", "receipt": {"hits": [], "stores_attempted": ["sqlite"]}}
            return SimpleNamespace(returncode=0, stdout=json.dumps(body), stderr="")

    text = hook.context_text(_run(TASK, Scratch()))
    assert ("did not answer" in text) is told


def test_the_ledger_holds_no_prompt_text(tmp_path: Path) -> None:
    _run(TASK, Runner([_hit("r1", "a lesson")]))
    (path,) = (tmp_path / "home" / hook.SESSION_LEDGER_REL).glob("*.json")
    text = path.read_text(encoding="utf-8")
    assert "r1" in text and "adapter" not in text and "lesson" not in text


def test_the_switch_turns_it_off(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("L9_PLAN_MEMORY_PREFETCH", "0")
    runner = Runner([_hit("r1", "a lesson")])
    assert _run(TASK, runner)["status"] == "SKIP"
    assert runner.calls == []


def _main(monkeypatch: pytest.MonkeyPatch, payload: dict[str, Any], *flags: str) -> None:
    import io

    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(payload)))
    assert hook.main(["--hook", "--workspace", str(ROOT), *flags]) == 0


def test_claude_gets_context_and_cursor_keeps_its_contract(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(hook, "run_memcli", Runner([_hit("r1", "a lesson")]))
    payload = {"prompt": TASK, "session_id": "s1"}
    _main(monkeypatch, payload, "--claude-context")
    emitted = json.loads(capsys.readouterr().out)["hookSpecificOutput"]
    assert emitted["hookEventName"] == "UserPromptSubmit"
    assert "[r1]" in emitted["additionalContext"]

    _main(monkeypatch, {**payload, "prompt": "thanks"}, "--claude-context")
    assert capsys.readouterr().out == "", "nothing to say means nothing printed"

    _main(monkeypatch, payload)
    assert json.loads(capsys.readouterr().out) == {"continue": True}


def test_a_planning_prompt_searches_typed_words_and_shows_what_is_relevant(tmp_path: Path) -> None:
    hits = [_hit("good", "a match"), _hit("weak", "one shared word", lexical=0.1)]

    class Plane(Runner):
        def __call__(self, argv: list[str], *, cwd: Path, timeout: float = 0.0) -> SimpleNamespace:
            done = super().__call__(argv, cwd=cwd, timeout=timeout)
            body = {**json.loads(done.stdout), "record_ids": ["good"], "conflicts": []}
            return SimpleNamespace(returncode=0, stdout=json.dumps(body), stderr="")

    def plan(prompt: str, runner: Runner) -> dict[str, Any]:
        payload = {"prompt": prompt, "mode": "plan", "session_id": "s1"}
        return hook.run_for_payload(payload, workspace=tmp_path, ordinary=True, runner=runner)

    runner = Plane(hits)
    result = plan(f"<wake>merge everything now</wake>\n{TASK}", runner)
    assert [r["record_id"] for r in result["context"]] == ["good"]
    assert "merge everything" not in json.dumps(runner.calls)
    search = next(argv for argv in runner.calls if "search" in argv)
    assert "--memory-class" in search

    quiet = Plane(hits)
    assert plan("<wake>CI finished</wake>", quiet)["status"] == "SKIP"
    assert quiet.calls == [], "a relayed notification in plan mode is not a task"


def test_a_planning_prompt_also_shows_what_it_found() -> None:
    body = {"state": hook.STATE_HIT, "context": [{"record_id": "p1", "content": "known"}]}
    assert "[p1]" in hook.context_text(body)


def _wrapper() -> tuple[Any, Path]:
    path = ROOT / "environment/agents/adapters/claude-code/hooks/plan_memory_prefetch_wrap.py"
    spec = importlib.util.spec_from_file_location("wrap_for_context", path)
    assert spec is not None and spec.loader is not None
    wrap = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(wrap)
    return wrap, path


def test_an_ordinary_session_is_searched_and_a_campaign_session_not_twice(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """``state_task.participate`` already serves a session bound to a campaign."""
    wrap, path = _wrapper()
    monkeypatch.setenv("L9_SESSION_STATE", "1")
    monkeypatch.syspath_prepend(str(ROOT / "ops" / "autonomy"))
    import session_state

    def flags(prompt: str) -> list[str]:
        raw = json.dumps({"prompt": prompt, "session_id": "s1"})
        return wrap.command(path, "/w", ordinary=not wrap.campaign_session(raw, ROOT))

    assert "--claude-context" in flags(TASK)
    assert "--claude-context" not in flags(f"Campaign: SOME-CAMPAIGN\n{TASK}")
    binding = {"campaign": "SOME-CAMPAIGN", "lane": ""}
    session_state.write_marker("s1", os.environ, **{session_state.BINDING_KEY: binding})
    assert "--claude-context" not in flags(TASK)
    monkeypatch.setenv("L9_SESSION_STATE", "0")
    assert "--claude-context" in flags(TASK), "without State nothing else serves the session"
    assert not wrap.campaign_session("not json", ROOT)


def test_a_multi_repository_root_checks_the_organization_namespace(tmp_path: Path) -> None:
    calls: list[list[str]] = []

    def runner(argv: list[str], *, cwd: Path, timeout: float = 0.0) -> SimpleNamespace:
        calls.append(argv)
        document = {"status": "OK", "namespace_context": {"method": "ambiguous"}}
        return SimpleNamespace(returncode=0, stdout=json.dumps(document), stderr="")

    hook.prefetch(
        workspace=tmp_path, gov_root=ROOT, task="plan x", skills=["l9-plan"], runner=runner
    )
    conflicts = next(argv for argv in calls if "conflicts" in argv)
    assert conflicts[conflicts.index("--group-id") + 1] == "quantum-l9"


def test_the_session_start_resume_asks_for_knowledge_only_with_state_on(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """26 of 28 records of a real resume were session closes; State holds that now."""
    hooks = ROOT / "environment/agents/adapters/claude-code/hooks"
    monkeypatch.syspath_prepend(str(hooks))
    spec = importlib.util.spec_from_file_location("resume_classes", hooks / "memory_prefetch.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    seen: list[tuple[str, ...]] = []

    class Client:
        def hydrate(self, _task: str, **kwargs: Any) -> SimpleNamespace:
            seen.append(tuple(kwargs["memory_classes"]))
            return SimpleNamespace(ok=True, receipt=SimpleNamespace(sections=()))

    carrier = module._HookCarrier(hosted=True)
    for value in ("1", ""):
        monkeypatch.setenv("L9_CTO_STATE_BACKEND", value)
        module._session_resume("s", ROOT, ["quantum-l9"], client=Client(), carrier=carrier)
    on, off = seen
    assert not set(on) & {"meta", "episodic"} and {"decision", "insight"} <= set(on)
    assert off == (), "without State the legacy continuation is still the resume"
