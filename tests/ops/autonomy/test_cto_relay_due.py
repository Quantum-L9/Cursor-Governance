"""RELAY-DUE: a campaign head an idle auditor has not picked up is named on the check-in.

CTO ASSIGN RELAY-DUE (campaign ci-core-analyze-01): `tick` listed heads awaiting audit
(AWAITING_AUDIT, `pending_audit`) but nothing said when one had waited long enough for the
CTO to re-send CTO AUDIT to an idle auditor, so a head an idle auditor never picked up waited
silently. `tick` now emits `RELAY-DUE <pr> head <sha> auditor <session>` for each head that
has waited past the threshold (MODE.yaml
`operating_protocol.audit_relay.relay_due_after_min`, default one check-in cadence) while an
auditor is idle. Detection only: the tick sends nothing. Every fixture is synthesised.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))

import cto_campaign  # noqa: E402

_spec = importlib.util.spec_from_file_location(
    "_cto_campaign_fixtures", Path(__file__).with_name("test_cto_campaign.py")
)
assert _spec and _spec.loader
_fx = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_fx)
ws = _fx.ws
gh = _fx.gh
GH = _fx.GH

HEAD = "a" * 40
AUDITOR = "session_auditor01"
CADENCE = 10  # the fixture campaign's check-in cadence, in minutes
T0 = datetime(2026, 12, 8, 10, 0, tzinfo=UTC)


def _reader(states: dict[tuple[int, str], str]) -> Any:
    return lambda repo, pr, head: states.get((pr, head), "MISSING")


def _open_campaign(ws: Path, gh: Any, *prs: int) -> None:
    _fx._init(ws)
    argv = ["pool", "set", "--agent", "a", "--session", "s"]
    for pr in prs:
        argv += ["--pr", str(pr)]
        gh.open(pr)
    assert _fx._cli(ws, *argv) == 0


def _children(status: str = "idle", bucket: str = "completed", **extra: Any) -> dict:
    row = {"id": AUDITOR, "status": status, "status_bucket": bucket, **extra}
    return {"data": [row]}


def _tick(ws: Path, *, at: datetime, children: Any = None, **kwargs: Any) -> dict[str, Any]:
    kwargs.setdefault("audit_reader", _reader({}))
    kwargs.setdefault("auditors", [AUDITOR])
    # These cases pin the default (one cadence); the shipped MODE.yaml value is tested apart.
    kwargs.setdefault("mode_path", ws / "MODE-without-the-key.yaml")
    return cto_campaign.tick(ws, children=children, now=at, **kwargs)


def _seed(ws: Path, gh: Any) -> None:
    """Open PR 7 and record when its head was first seen awaiting audit (T0)."""
    _open_campaign(ws, gh, 7)
    first = _tick(ws, at=T0, children=_children())
    assert first["relay_due"] == []  # it has not waited at all yet


def test_an_unaudited_head_past_the_threshold_with_an_idle_auditor_is_relay_due(
    ws: Path, gh: Any
) -> None:
    _seed(ws, gh)
    result = _tick(ws, at=T0 + timedelta(minutes=CADENCE + 1), children=_children())
    assert result["relay_due"] == [
        f"RELAY-DUE {GH}#7 head aaaaaaa auditor {AUDITOR} waited 11m "
        f"(threshold {CADENCE}m): re-send CTO AUDIT 7 {HEAD}"
    ]
    assert result["relay_due_entries"] == [
        {
            "pr": f"{GH}#7",
            "head": HEAD,
            "auditor": AUDITOR,
            "since": "2026-12-08T10:00:00Z",
            "threshold_min": CADENCE,
        }
    ]


@pytest.mark.parametrize("verdict", ["PASS", "FAIL"])
def test_an_audited_head_is_never_relay_due(ws: Path, gh: Any, verdict: str) -> None:
    _seed(ws, gh)
    result = _tick(
        ws,
        at=T0 + timedelta(hours=3),
        children=_children(),
        audit_reader=_reader({(7, HEAD): verdict}),
    )
    assert result["relay_due"] == [] and result["relay_due_entries"] == []


def test_a_head_under_the_threshold_is_not_relay_due(ws: Path, gh: Any) -> None:
    _seed(ws, gh)
    result = _tick(ws, at=T0 + timedelta(minutes=CADENCE - 1), children=_children())
    assert result["relay_due"] == []


@pytest.mark.parametrize(
    ("status", "bucket"),
    [("running", "working"), ("requires_action", "blocked")],
    ids=["working", "blocked"],
)
def test_a_busy_auditor_yields_nothing(ws: Path, gh: Any, status: str, bucket: str) -> None:
    _seed(ws, gh)
    result = _tick(ws, at=T0 + timedelta(hours=1), children=_children(status=status, bucket=bucket))
    assert result["relay_due"] == []


@pytest.mark.parametrize(
    "row", [{"status_bucket": "failed"}, {"connection_status": "disconnected"}]
)
def test_a_failed_auditor_is_not_idle(ws: Path, gh: Any, row: dict) -> None:
    _seed(ws, gh)
    children = {"data": [{"id": AUDITOR, "status": "idle", **row}]}
    result = _tick(ws, at=T0 + timedelta(hours=1), children=children)
    assert result["relay_due"] == []


def test_the_auditor_is_found_by_its_role_tag(ws: Path, gh: Any) -> None:
    _seed(ws, gh)
    children = _children(tags=["role:auditor"])
    result = _tick(ws, at=T0 + timedelta(minutes=30), children=children, auditors=[])
    assert len(result["relay_due"]) == 1 and AUDITOR in result["relay_due"][0]


def test_an_unreadable_auditor_state_is_said_not_silenced(ws: Path, gh: Any) -> None:
    _seed(ws, gh)
    result = _tick(ws, at=T0 + timedelta(minutes=30), children=None)
    assert result["relay_due"] == [
        f"RELAY-DUE-UNKNOWN {GH}#7 head aaaaaaa waited 30m (threshold {CADENCE}m): "
        "auditor state unreadable (no --children dump)"
    ]
    untagged = _tick(ws, at=T0 + timedelta(minutes=30), children=_children(), auditors=[])
    assert "no auditor named or tagged" in untagged["relay_due"][0]


def test_the_threshold_comes_from_mode_yaml(ws: Path, gh: Any, tmp_path: Path) -> None:
    mode = tmp_path / "MODE.yaml"
    mode.write_text(
        "operating_protocol:\n  audit_relay:\n    relay_due_after_min: 45\n", encoding="utf-8"
    )
    _seed(ws, gh)
    under = _tick(ws, at=T0 + timedelta(minutes=30), children=_children(), mode_path=mode)
    over = _tick(ws, at=T0 + timedelta(minutes=46), children=_children(), mode_path=mode)
    assert under["relay_due"] == []
    assert "(threshold 45m)" in over["relay_due"][0]


@pytest.mark.parametrize("value", ["", "0", "-5", "'ten'", "true"])
def test_a_missing_or_invalid_threshold_is_one_cadence(tmp_path: Path, value: str) -> None:
    mode = tmp_path / "MODE.yaml"
    body = f"    relay_due_after_min: {value}\n" if value else ""
    mode.write_text(f"operating_protocol:\n  audit_relay:\n{body or '    other: 1\n'}", "utf-8")
    assert cto_campaign.relay_due_threshold_min(CADENCE, mode) == CADENCE
    assert cto_campaign.relay_due_threshold_min(CADENCE, tmp_path / "absent.yaml") == CADENCE


def test_the_shipped_mode_yaml_gives_a_positive_threshold() -> None:
    assert cto_campaign.relay_due_threshold_min(CADENCE) > 0


def test_the_cli_takes_auditor_sessions(ws: Path, gh: Any, capsys: Any) -> None:
    _open_campaign(ws, gh, 7)
    children = ws / "children.json"
    children.write_text(json.dumps(_children()), encoding="utf-8")
    capsys.readouterr()  # drop what setting up the campaign printed
    argv = ["tick", "--json", "--children", str(children), "--auditor", AUDITOR]
    assert _fx._cli(ws, *argv) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["relay_due"] == []  # first sight of the head: it has not waited yet
    assert "relay_due_entries" in out


def test_mode_yaml_declares_the_relay_due_threshold() -> None:
    """CTO ANSWER: the key is declared in MODE.yaml, at one check-in interval (60 min)."""
    import yaml

    mode = yaml.safe_load(cto_campaign.MODE_PATH.read_text(encoding="utf-8"))
    assert mode["operating_protocol"]["audit_relay"]["relay_due_after_min"] == 60
    assert cto_campaign.relay_due_threshold_min(CADENCE) == 60


# --- auditor-contributed criteria (RELAY-DUE audit; session_01X2K62G6jmAuLWXbkvyD69v) ---
# AUDITOR-SECTION-BEGIN
# Spec D6 (fail visible): "When a head is past the threshold but the auditor's state cannot
# be read ..., the tick prints RELAY-DUE-UNKNOWN ..., never silence." A named auditor whose
# row is not in the --children dump (a mistyped id, a session the dump did not page in) has
# no readable state either; the head must not wait silently.


def test_audit_a_named_auditor_missing_from_the_dump_is_said_not_silenced(
    ws: Path, gh: Any
) -> None:
    _seed(ws, gh)
    later = T0 + timedelta(minutes=CADENCE + 1)
    other = {"data": [{"id": "session_someone_else", "status": "idle"}]}
    result = _tick(ws, at=later, children=other)
    assert any(line.startswith("RELAY-DUE-UNKNOWN") for line in result["relay_due"]), result[
        "relay_due"
    ]


# AUDITOR-SECTION-END
