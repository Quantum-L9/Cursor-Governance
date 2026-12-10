"""ops/config/merge-queue.json: the merge gate's only source of merge-queue state (MQ-c ruling).

The file names where a merge queue exists (one repository and one base per entry); it never
enables one. merge_gate.py reads no GitHub state for it. With the shipped empty list every
decision is unchanged; a listed repository turns the raw REST auto-merge PUT and the CLI merge
into denied enqueue routes; an unreadable or malformed file denies that merge and names itself.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import jsonschema
import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))

import merge_gate  # noqa: E402

CONFIG = REPO / "ops" / "config" / "merge-queue.json"
SCHEMA = REPO / "ops" / "config" / "merge-queue.schema.json"
CLI = " ".join(["gh", "pr", "merge"])
SHA = "b" * 40
LISTED = "Quantum-L9/Cursor-Governance"
PUT = f"gh api -X PUT repos/{LISTED}/pulls/12/ccr/auto_merge"


def _queues(tmp_path: Path, queues: list[dict[str, Any]] | None = None, raw: str | None = None):
    path = tmp_path / "merge-queue.json"
    if raw is None:
        raw = json.dumps({"schema": "l9.merge-queue.v1", "queues": queues or []})
    path.write_text(raw, encoding="utf-8")
    return path


@pytest.fixture(autouse=True)
def _isolated(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("L9_MERGE_AUTHORIZED", raising=False)
    monkeypatch.delenv("L9_STACK_PROBE_FILE", raising=False)
    monkeypatch.setattr(merge_gate.session_role, "is_child", lambda *_a, **_k: False)

    def no_live_read(*_a: Any, **_k: Any) -> Any:
        raise AssertionError("the merge gate must not read GitHub for queue state")

    monkeypatch.setattr(merge_gate, "_gh_json", no_live_read)


def _evaluate(command: str, *, origin: str = "") -> str | None:
    merge_gate._origin_repo = lambda _event: origin  # type: ignore[assignment]
    return merge_gate.evaluate("Bash", {"command": command}, event={"session_id": "the-cto"})


@pytest.fixture(autouse=True)
def _restore_origin() -> Any:
    original = merge_gate._origin_repo
    yield
    merge_gate._origin_repo = original


# --------------------------------------------------------------------------- the file itself
def test_shipped_file_lists_exactly_the_activated_queues_and_matches_its_schema() -> None:
    # MQ-d activation (decision OC: Cursor-Governance main; MQC-1: the file PR lands before
    # the ruleset rule), plus Quantum-L9/.github main ([M-90] DOTGITHUB-QUEUE-ACTIVATE: the
    # operator routes every .github merge through its queue). Exactly these entries: an empty
    # list, another repository, another base or any extra entry fails.
    payload = json.loads(CONFIG.read_text(encoding="utf-8"))
    jsonschema.validate(payload, json.loads(SCHEMA.read_text(encoding="utf-8")))
    assert payload["queues"] == [
        {"repo": LISTED, "base": "main"},
        {"repo": "Quantum-L9/.github", "base": "main"},
    ]
    assert merge_gate.load_merge_queues(CONFIG) == frozenset(
        {(LISTED.lower(), "main"), ("quantum-l9/.github", "main")}
    )
    assert merge_gate.MERGE_QUEUE_FILE == CONFIG


@pytest.mark.parametrize(
    ("payload", "valid"),
    [
        ({"schema": "l9.merge-queue.v1", "queues": []}, True),
        ({"schema": "l9.merge-queue.v1", "queues": [{"repo": LISTED, "base": "main"}]}, True),
        ({"schema": "l9.merge-queue.v1", "queues": [{"repo": LISTED}]}, False),
        (
            {"schema": "l9.merge-queue.v1", "queues": [{"repo": "Quantum-L9", "base": "main"}]},
            False,
        ),
        ({"schema": "l9.merge-queue.v1", "queues": [{"repo": LISTED, "base": "release/*"}]}, False),
        (
            {"schema": "l9.merge-queue.v1", "queues": [{"repo": LISTED, "base": "main", "on": 1}]},
            False,
        ),
        ({"schema": "l9.merge-queue.v1", "queues": [{"repo": LISTED, "base": ""}]}, False),
        ({"schema": "l9.merge-queue.v1"}, False),
        ({"queues": []}, True),
        ({"schema": "l9.merge-queue.v2", "queues": []}, False),
        ({"schema": "l9.merge-queue.v1", "queues": [], "enabled": True}, False),
        ({"schema": "l9.merge-queue.v1", "queues": {}}, False),
    ],
)
def test_loader_and_schema_agree(tmp_path: Path, payload: dict, valid: bool) -> None:
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    schema_ok = jsonschema.Draft202012Validator(schema).is_valid(payload)
    try:
        merge_gate.load_merge_queues(_queues(tmp_path, raw=json.dumps(payload)))
        loader_ok = True
    except merge_gate.QueueConfigError:
        loader_ok = False
    assert schema_ok is valid
    assert loader_ok is valid


def test_a_repeated_entry_is_malformed(tmp_path: Path) -> None:
    entry = {"repo": LISTED, "base": "main"}
    with pytest.raises(merge_gate.QueueConfigError, match="repeats"):
        merge_gate.load_merge_queues(_queues(tmp_path, [entry, {**entry, "repo": LISTED.lower()}]))


# --------------------------------------------------------------------------- the gate
@pytest.mark.parametrize("mode", ["disabled", "strict"])
@pytest.mark.parametrize("raw", ["{not json", json.dumps({"queues": "x"}), None])
def test_an_unreadable_or_malformed_file_denies_that_merge_and_names_the_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mode: str, raw: str | None
) -> None:
    path = tmp_path / "absent.json" if raw is None else _queues(tmp_path, raw=raw)
    monkeypatch.setenv("L9_MERGE_AUTHORITY_MODE", mode)
    monkeypatch.setenv(merge_gate.MERGE_QUEUE_FILE_ENV, str(path))
    for command in (f"{CLI} 12 --repo {LISTED} --merge --match-head-commit {SHA}", PUT):
        reason = _evaluate(command) or ""
        assert "MERGE_QUEUE_UNKNOWN" in reason, command
        assert str(path) in reason, command
    # A command that is not a merge never reads the file.
    assert _evaluate("git status") is None


@pytest.mark.parametrize("mode", ["disabled", "strict"])
def test_a_listed_repository_denies_the_put_and_the_cli_merge(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mode: str
) -> None:
    monkeypatch.setenv("L9_MERGE_AUTHORITY_MODE", mode)
    monkeypatch.setenv(
        merge_gate.MERGE_QUEUE_FILE_ENV, str(_queues(tmp_path, [{"repo": LISTED, "base": "main"}]))
    )
    for command in (
        f"{CLI} 12 --repo {LISTED.lower()} --merge --match-head-commit {SHA}",
        f"{CLI} https://github.com/{LISTED}/pull/12 --squash",
        PUT,
        f"curl --request PUT https://api.github.com/repos/{LISTED}/pulls/12/ccr/auto_merge",
    ):
        reason = _evaluate(command) or ""
        assert "MERGE_QUEUE_ROUTE_DENIED" in reason, command
        assert "stack_safe_merge.py" in reason and "--queue" in reason, command


def test_on_a_queue_base_the_breakglass_does_not_allow_the_put(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("L9_MERGE_AUTHORITY_MODE", "strict")
    monkeypatch.setenv("L9_MERGE_AUTHORIZED", "human enabled auto-merge")
    monkeypatch.setenv(
        merge_gate.MERGE_QUEUE_FILE_ENV, str(_queues(tmp_path, [{"repo": LISTED, "base": "main"}]))
    )
    reason = _evaluate(PUT) or ""
    assert "MERGE_QUEUE_ROUTE_DENIED" in reason
    assert "auto-merge" in reason


@pytest.mark.parametrize("mode", ["disabled", "strict"])
def test_an_unlisted_repository_keeps_todays_decision(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mode: str
) -> None:
    monkeypatch.setenv("L9_MERGE_AUTHORITY_MODE", mode)
    commands = (PUT, f"{CLI} 12 --repo {LISTED} --merge --match-head-commit {SHA}")
    monkeypatch.setenv(merge_gate.MERGE_QUEUE_FILE_ENV, str(_queues(tmp_path)))
    plain = [_evaluate(command) for command in commands]
    monkeypatch.setenv(
        merge_gate.MERGE_QUEUE_FILE_ENV,
        str(_queues(tmp_path, [{"repo": "Quantum-L9/other", "base": "main"}])),
    )
    assert [_evaluate(command) for command in commands] == plain
    assert all("MERGE_QUEUE" not in (reason or "") for reason in plain)


def test_a_repo_less_merge_uses_origin_and_denies_only_when_queues_are_listed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("L9_MERGE_AUTHORITY_MODE", "disabled")
    command = f"{CLI} 12 --merge"
    monkeypatch.setenv(merge_gate.MERGE_QUEUE_FILE_ENV, str(_queues(tmp_path)))
    assert _evaluate(command, origin="") is None
    monkeypatch.setenv(
        merge_gate.MERGE_QUEUE_FILE_ENV, str(_queues(tmp_path, [{"repo": LISTED, "base": "main"}]))
    )
    assert "MERGE_QUEUE_ROUTE_DENIED" in (_evaluate(command, origin=LISTED) or "")
    assert _evaluate(command, origin="Quantum-L9/other") is None
    reason = _evaluate(command, origin="") or ""
    assert "MERGE_QUEUE_UNKNOWN" in reason and "origin" in reason


def test_graphql_enqueue_is_denied_while_a_queue_is_listed_and_unchanged_otherwise(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # A GraphQL mutation names no repository or base. With no probe to resolve it, the gate
    # denies it whenever any queue is listed, and leaves it as today with an empty list.
    monkeypatch.setenv("L9_MERGE_AUTHORITY_MODE", "disabled")
    command = "gh api graphql -f query='mutation { enqueuePullRequest(input: {}) { x } }'"
    monkeypatch.setenv(merge_gate.MERGE_QUEUE_FILE_ENV, str(_queues(tmp_path)))
    assert _evaluate(command) is None
    monkeypatch.setenv(
        merge_gate.MERGE_QUEUE_FILE_ENV, str(_queues(tmp_path, [{"repo": LISTED, "base": "main"}]))
    )
    assert "MERGE_QUEUE_ROUTE_DENIED" in (_evaluate(command) or "")


def test_the_probe_base_decides_whether_a_listed_repository_is_a_queue_base(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("L9_MERGE_AUTHORITY_MODE", "disabled")
    probe = tmp_path / "probe.json"
    probe.write_text(json.dumps({f"{LISTED}#12": {"head": "x", "base": "main"}}), "utf-8")
    monkeypatch.setenv("L9_STACK_PROBE_FILE", str(probe))
    command = f"{CLI} 12 --repo {LISTED} --merge --match-head-commit {SHA}"
    monkeypatch.setenv(
        merge_gate.MERGE_QUEUE_FILE_ENV,
        str(_queues(tmp_path, [{"repo": LISTED, "base": "release"}])),
    )
    assert _evaluate(command) is None
    monkeypatch.setenv(
        merge_gate.MERGE_QUEUE_FILE_ENV, str(_queues(tmp_path, [{"repo": LISTED, "base": "main"}]))
    )
    assert "MERGE_QUEUE_ROUTE_DENIED" in (_evaluate(command) or "")
