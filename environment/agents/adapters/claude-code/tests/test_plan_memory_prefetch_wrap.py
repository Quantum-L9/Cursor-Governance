"""plan_memory_prefetch_wrap.translate: Claude's planning signals reach the shared prefetch.

The shared detector (ops/hooks/plan_memory_prefetch.py ``planning_requested``) knows
Cursor's ``mode`` fields, Cursor's route receipt and a ``/l9-plan`` prefix. Claude sends
``permission_mode`` and its prompt router writes no receipt, so an ordinary Claude
planning prompt was skipped (Codex P1 on #2128). The wrapper marks the event
``mode: plan`` from Claude's own signals and fails open on anything it cannot read.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[5]
WRAP = REPO / "environment/agents/adapters/claude-code/hooks/plan_memory_prefetch_wrap.py"
DETECTOR = REPO / "ops/hooks/plan_memory_prefetch.py"


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


wrap = _load(WRAP, "plan_memory_prefetch_wrap_under_test")


def _router_root(tmp_path: Path, body: str) -> Path:
    router = tmp_path / "ops" / "skill_routing" / "route_prompt.py"
    router.parent.mkdir(parents=True)
    router.write_text(
        "def load_registry(root):\n    return {}\n\n"
        "def route_user_prompt(prompt, registry):\n" + body,
        encoding="utf-8",
    )
    return tmp_path


def _mode(raw: str) -> str | None:
    return json.loads(raw).get("mode")


def test_permission_mode_plan_marks_the_event_planning() -> None:
    raw = json.dumps({"prompt": "fix the typo", "permission_mode": "plan"})
    assert _mode(wrap.translate(raw, None)) == "plan"


def test_a_router_choice_of_a_planning_skill_marks_the_event(tmp_path: Path) -> None:
    root = _router_root(tmp_path, "    return {'primary': 'l9-plan-simple', 'supporting': []}\n")
    raw = json.dumps({"prompt": "Please write a plan for adding a retry policy"})
    assert _mode(wrap.translate(raw, root)) == "plan"


def test_a_planning_skill_among_supporting_counts(tmp_path: Path) -> None:
    root = _router_root(
        tmp_path, "    return {'primary': 'l9-gap-analysis', 'supporting': ['l9-plan']}\n"
    )
    assert _mode(wrap.translate(json.dumps({"prompt": "assess then plan"}), root)) == "plan"


def test_a_non_planning_route_leaves_the_event_unchanged(tmp_path: Path) -> None:
    root = _router_root(tmp_path, "    return {'primary': 'l9-code-analysis', 'supporting': []}\n")
    raw = json.dumps({"prompt": "explain this module"})
    assert wrap.translate(raw, root) == raw


def test_a_failing_router_leaves_the_event_unchanged(tmp_path: Path) -> None:
    root = _router_root(tmp_path, "    raise RuntimeError('registry unreadable')\n")
    raw = json.dumps({"prompt": "Please write a plan"})
    assert wrap.translate(raw, root) == raw


def test_malformed_or_empty_input_passes_through() -> None:
    assert wrap.translate("not json", None) == "not json"
    assert wrap.translate("", None) == ""
    assert wrap.translate("[1, 2]", None) == "[1, 2]"


def test_an_existing_cursor_mode_is_kept() -> None:
    raw = json.dumps({"prompt": "x", "mode": "planning"})
    assert wrap.translate(raw, None) == raw


def test_the_reported_claude_prompt_now_reaches_the_shared_detector() -> None:
    """Integration: the real router and the real detector, on Codex's example."""
    raw = json.dumps({"prompt": "Please write a plan for adding a retry policy"})
    translated = json.loads(wrap.translate(raw, REPO))
    sys.path.insert(0, str(DETECTOR.parent))
    detector = _load(DETECTOR, "plan_memory_prefetch_detector_under_test")
    assert detector.planning_requested(translated, route={}) is True
    assert detector.planning_requested(json.loads(raw), route={}) is False
