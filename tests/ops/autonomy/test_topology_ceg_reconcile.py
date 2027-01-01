"""``feed`` and ``send`` with ``--reconcile`` (CG-FEED-WITHDRAWAL), against a fake graph.

What may start, what is kept and when it counts as complete. Which evidence ends is the lowering's
decision, so it is stubbed here and real in ``test_topology_ceg_on_neo4j.py``.
"""

from __future__ import annotations

import json
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "ops" / "autonomy"))

import planner_ceg  # noqa: E402
import topology_ceg  # noqa: E402
from topology_ceg import Reconcile  # noqa: E402

A, B = "repo:Quantum-L9/alpha", "repo:Quantum-L9/beta"
CMD = "capability:command:1"
NOON = datetime(2026, 12, 30, 12, tzinfo=UTC)


def write(path: Path, rows: list[dict[str, Any]]) -> None:
    path.write_text("".join(json.dumps(r) + "\n" for r in [{"_l9_meta": {}}, *rows]), "utf-8")


def write_run(
    out: Path,
    day: int,
    *,
    ends: tuple[str, ...] = (),
    names: tuple[str, ...] = (A, B),
    reconciled: bool = True,
) -> Path:
    """A run directory in the form the lowering writes, each packet with evidence of its own."""
    out.mkdir(parents=True, exist_ok=True)
    at = f"2026-12-{day}T07:00:00Z"
    full = [{"repository_id": name, "observed_at": at, "packet_id": f"p{day}"} for name in names]
    slim = [{"repository_id": name} for name in names]
    provides = [
        {"from_id": name, "to_id": CMD, "evidence_ref": f"{day}:{name}", "evidence_version": day}
        for name in names
    ]
    batches = [
        {"entity_type": "repositories", "batch": slim if reconciled else full},
        {
            "entity_type": "capabilities",
            "batch": [{"capability_id": CMD, "capability_kind": "command"}],
        },
        {"entity_type": "provides", "batch": provides},
        *([{"entity_type": "repositories", "batch": full}] if reconciled else []),
    ]
    withdrawn = [
        {"evidence_ref": ref, "from_id": ref.split(":", 1)[1], "to_id": CMD, "op": "withdraw"}
        for ref in ends
    ]
    described = [{"repository_id": name} for name in names]
    head = {
        "schema": topology_ceg.RUN_SCHEMA,
        "tenant": "l9-ops",
        "inputs": [
            {"publication": {"run_id": str(day), "published_at": at}, "repositories": described}
        ],
    }
    digests = [
        {"batch": i, "entity_type": p["entity_type"], "sha256": topology_ceg._digest(p)}
        for i, p in enumerate(batches)
    ]
    write(out / "manifest.jsonl", [head, *digests, {"content_sha256": f"sha256:{day}"}])
    write(out / "batches.jsonl", batches)
    if reconciled:
        rows = [{"entity_type": "provides", "batch": withdrawn}] if withdrawn else []
        write(out / "withdrawals.jsonl", rows)
        write(out / "accepted.jsonl", [{"observations": {}}])
        write(out / "reconciliation.jsonl", [{"outcome": "superseded"} for _ in withdrawn])
    return out


class FakeCeg:
    """Evidence by reference, live or ended, acknowledged row by row as CEG does."""

    def __init__(self) -> None:
        self.live: dict[str, bool] = {}
        self.calls: list[dict[str, Any]] = []
        self.fail_at: int | None = None
        self.outcome: str | None = None
        self.silent = False
        self.said_of_repositories: dict[str, Any] = {}

    def call(self, action: str, payload: dict[str, Any]) -> dict[str, Any]:
        if action == "match":
            names = {ref.split(":", 1)[1] for ref, live in self.live.items() if live}
            return {"candidates": [{"candidate": {"repository_id": n}} for n in sorted(names)]}
        if len(self.calls) == self.fail_at:
            raise TimeoutError
        self.calls.append(payload)
        answer: dict[str, Any] = {"status": "success", "synced_count": len(payload["batch"])}
        if payload["entity_type"] == "repositories":
            answer |= self.said_of_repositories
        if payload["entity_type"] == "provides" and not self.silent:
            answer["relationship_rows"] = [{"outcome": self._row(r)} for r in payload["batch"]]
        return answer

    def _row(self, row: dict[str, Any]) -> str:
        ref = row["evidence_ref"]
        known = self.live.get(ref)
        if row.get("op") != "withdraw":
            self.live[ref] = True
            return "created" if known is None else "replayed"
        if self.outcome:
            return self.outcome
        if known is None:
            return "withdrawal_evidence_not_found"
        self.live[ref] = False
        return "withdrawn" if known else "withdrawal_not_newer"


class Feed:
    def __init__(self, root: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        self.ceg, self.root = FakeCeg(), root
        self.next: dict[str, Any] = {"day": 29}
        self.options: list[str] = []
        self.runs: list[dict[str, Any]] = []
        self.artifacts: dict[int, list[str]] = {}
        index = {"units": 2, "bundle_root": "/packets"}
        monkeypatch.setattr(topology_ceg, "write_index", lambda _out: index)
        monkeypatch.setattr(topology_ceg, "lower", self._lower)
        query = topology_ceg.topology_query
        monkeypatch.setattr(query, "_publishing_runs", lambda: self.runs)
        monkeypatch.setattr(
            query,
            "_artifacts",
            lambda run: [{"name": n, "id": i} for i, n in enumerate(self.artifacts[run])],
        )
        for name in ("send_reconciled", "verify"):
            whole = getattr(topology_ceg, name)
            monkeypatch.setattr(topology_ceg, name, self._through(whole))

    def _through(self, whole: Any) -> Any:
        def through(*given: Any, **named: Any) -> Any:
            # ``feed`` passes its own port explicitly; the fake stands in for it.
            given = given[:1] + given[2:] if len(given) > 1 and callable(given[1]) else given
            return whole(*given, lambda: self.ceg, **named)

        return through

    def _lower(self, _ceg: Path, work: Path, _root: str, options: Any = ()) -> Path:
        self.options = list(options)
        return write_run(work / "run", **self.next)

    def __call__(
        self, work: str, *, live: bool = True, env: str = "staging", **how: Any
    ) -> tuple[dict[str, Any], Path]:
        where = self.root / work
        reconcile = Reconcile(env, **how)
        out = topology_ceg.feed(self.root, where, live=live, now=lambda: NOON, reconcile=reconcile)
        return out, where / "run"


@pytest.fixture
def feed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Feed:
    return Feed(tmp_path, monkeypatch)


def state(run: Path) -> Any:
    return json.loads((run / "reconcile.json").read_text("utf-8"))["state"]


def first_then(feed: Feed) -> Path:
    """One finished run, and the next one to be lowered, which ends it."""
    document, run = feed("one", empty_graph=True)
    assert (document["status"], state(run)) == ("OK", "complete")
    feed.next = {"day": 30, "ends": (f"29:{A}", f"29:{B}")}
    feed.ceg.calls.clear()
    return run


# ------------------------------------------------------------------ today's form


def test_without_the_option_the_lowering_is_called_as_before(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: list[list[str]] = []

    def run(command: list[str], **_: Any) -> subprocess.CompletedProcess[str]:
        seen.append(command)
        return subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.setattr(topology_ceg.subprocess, "run", run)
    topology_ceg.lower(tmp_path, tmp_path, "/packets")
    (command,) = seen
    assert command[2:] == [
        *("--root", str(tmp_path), "--index", str(tmp_path / "index.jsonl")),
        *("--bundle-root", "/packets", "--out", str(tmp_path / "run"), "--evidence-tag", "feed"),
    ]


def test_a_reconciled_run_is_not_sent_in_todays_form(tmp_path: Path) -> None:
    """It would leave the withdrawals out and nobody would know."""
    with pytest.raises(topology_ceg.RunRefused, match="in that order"):
        topology_ceg.send(write_run(tmp_path, 29))


# ------------------------------------------------------------------ order, state and repair


def test_withdrawals_follow_the_batches_and_complete_comes_last(feed: Feed) -> None:
    previous = first_then(feed)
    document, run = feed("two", previous=previous)
    sent = [(p["entity_type"], p["batch"][0].get("op")) for p in feed.ceg.calls]
    assert sent == [
        ("repositories", None),
        ("capabilities", None),
        ("provides", None),
        ("repositories", None),
        ("provides", "withdraw"),
    ]
    assert (document["status"], document["withdrawals"], document["withdrawn"]) == ("OK", 2, 2)
    assert document["facts"] == {"superseded": 2, "retired": 0, "unconfirmed": 0}
    assert document["state"] == state(run) == "complete"
    assert feed.options[0] == "--reconcile" and feed.options[-1] == "--previous-complete"


@pytest.mark.parametrize("stop", range(5))
def test_a_stopped_run_blocks_the_next_one_until_it_is_sent_again(feed: Feed, stop: int) -> None:
    previous = first_then(feed)
    feed.ceg.fail_at = stop
    document, run = feed("two", previous=previous)
    assert (document["status"], document["stopped_at"]) == ("CEG_UNAVAILABLE", "send")
    assert document["next"] == topology_ceg.SEND_AGAIN
    assert document["state"] == state(run) == "sending"
    feed.ceg.fail_at = None
    for how in ({"previous": run}, {"previous": previous}):  # also by skipping over it, in place
        refused, _ = feed("two" if how["previous"] == previous else "three", **how)
        assert (refused["status"], refused["stopped_at"]) == ("REFUSED", "earlier run")
        assert "again, whole" in refused["detail"]
    again = topology_ceg.send_reconciled(run, "staging", live=True)
    assert (again["status"], state(run)) == ("OK", "complete")
    assert sorted(ref for ref, live in feed.ceg.live.items() if live) == [f"30:{A}", f"30:{B}"]
    feed.next = {"day": 30}
    assert feed("three", previous=run)[0]["status"] == "OK"


def test_a_dry_run_is_kept_but_follows_nothing(feed: Feed) -> None:
    document, run = feed("one", live=False, empty_graph=True)
    assert (document["status"], state(run), feed.ceg.calls) == ("DRY_RUN", "lowered", [])
    assert feed("two", previous=run)[0]["status"] == "REFUSED"
    # The half that sends holds no packets: it needs the run directory only.
    assert topology_ceg.send_reconciled(run, "staging", live=True)["state"] == "complete"


@pytest.mark.parametrize(
    "outcome",
    ["withdrawal_evidence_not_found", "withdrawal_not_owner", "stale_evidence_version", "new"],
)
def test_a_withdrawal_that_is_not_applied_leaves_the_run_open(feed: Feed, outcome: str) -> None:
    previous = first_then(feed)
    feed.ceg.outcome = outcome
    document, run = feed("two", previous=previous)
    assert (document["status"], document["not_applied"]) == ("INCOMPLETE", {outcome: 2})
    assert (state(run), document["next"]) == ("sending", topology_ceg.LOWER_AGAIN)


def test_an_answer_without_its_row_outcomes_is_no_acceptance(feed: Feed) -> None:
    feed.ceg.silent = True
    document, run = feed("one", empty_graph=True)
    assert document["status"] != "OK" and state(run) == "sending"


@pytest.mark.parametrize(
    "said",
    [
        {"synced_count": 1, "stale_count": 1},
        {"unmatched_count": 1},  # CEG counts such a row as synced as well
        {"synced_count": 0, "stale_count": 0},
        {"synced_count": None},
    ],
)
def test_a_node_row_that_is_not_stored_leaves_the_run_open(
    feed: Feed, said: dict[str, Any]
) -> None:
    feed.ceg.said_of_repositories = said
    document, run = feed("one", empty_graph=True)
    assert document["status"] not in ("OK", "DRY_RUN") and state(run) == "sending"


# ------------------------------------------------------------------ the earlier run


@pytest.mark.parametrize("how", [{}, {"empty_graph": True, "sent": (Path("x"),)}])
def test_the_earlier_run_is_named_in_exactly_one_way(feed: Feed, how: dict[str, Any]) -> None:
    document, _ = feed("one", **how)
    assert (document["status"], feed.ceg.calls) == ("REFUSED", [])
    assert "never taken for a first one" in document["detail"]


@pytest.mark.parametrize("gone", ["reconcile.json", "accepted.jsonl", "batches.jsonl"])
def test_an_earlier_run_that_lacks_a_file_is_refused(feed: Feed, gone: str) -> None:
    previous = first_then(feed)
    (previous / gone).unlink()
    document, _ = feed("two", previous=previous)
    assert (document["status"], feed.ceg.calls) == ("REFUSED", [])
    assert "never taken for a first one" in document["detail"]


def test_an_earlier_run_of_another_environment_or_changed_is_refused(feed: Feed) -> None:
    previous = first_then(feed)
    assert "another environment" in feed("two", env="prod", previous=previous)[0]["detail"]
    with pytest.raises(topology_ceg.RunRefused, match="another environment"):
        topology_ceg.send_reconciled(previous, "prod", live=True)
    write(previous / "accepted.jsonl", [])
    assert "restore it" in feed("two", previous=previous)[0]["detail"]
    assert feed.ceg.calls == []


def test_the_new_run_never_overwrites_the_one_it_follows(feed: Feed) -> None:
    previous = first_then(feed)
    document, _ = feed("one", previous=previous)
    assert "keep it elsewhere" in document["detail"] and state(previous) == "complete"


def test_every_named_run_is_joined_into_one_earlier_run(feed: Feed) -> None:
    sent = (
        write_run(feed.root / "b", 21, reconciled=False),
        write_run(feed.root / "a", 20, reconciled=False),
    )
    for run in sent:
        feed.ceg.live |= dict.fromkeys((f"{20 + (run.name == 'b')}:{n}" for n in (A, B)), True)
    feed.next = {"day": 30, "ends": tuple(feed.ceg.live)}
    document, _ = feed("one", sent=(*sent, sent[0]))
    assert (document["status"], document["withdrawn"]) == ("OK", 4)
    assert "--previous-complete" not in feed.options
    joined = Path(feed.options[feed.options.index("--previous") + 1])
    assert not (joined / "accepted.jsonl").exists()
    rows = topology_ceg._lines(joined / "batches.jsonl")
    assert json.loads((joined / "batches.jsonl").read_text().splitlines()[0]) == {"_l9_meta": {}}
    by_type = {row["entity_type"]: row["batch"] for row in rows}
    assert {row["packet_id"] for row in by_type["repositories"]} == {"p21"}  # the newest
    assert len(by_type["provides"]) == 4  # every evidence once


# ------------------------------------------------------------------ the two silent cases


def test_a_missing_repository_is_red_before_anything_is_sent(
    feed: Feed, capsys: pytest.CaptureFixture[str]
) -> None:
    previous = first_then(feed)
    feed.next = {"day": 30, "names": (A,)}
    document, run = feed("two", previous=previous)
    assert (document["status"], document["stopped_at"], feed.ceg.calls) == ("REFUSED", "lower", [])
    assert "1 repositories" in document["detail"] and "beta" not in json.dumps(document)
    assert json.loads((feed.root / "two" / "absent.json").read_text()) == [B]
    assert not (run / "reconcile.json").exists()  # so it can not be sent on its own either
    with pytest.raises(topology_ceg.RunRefused):
        topology_ceg.send_reconciled(run, "staging", live=True)

    said, run = feed("two", previous=previous, absent=("Quantum-L9/beta",))
    assert (said["status"], (feed.root / "two" / "absent.json").exists()) == ("OK", False)
    feed.next = {"day": 30, "names": (A,)}
    assert feed("three", previous=run)[0]["status"] == "OK"  # said once


def published(run: int, unit: str) -> str:
    return f"topology-publication-{run}-1-{unit}"


def packet(run: int, unit: str) -> str:
    return f"accepted-topology-packet-{run}-1-abc-{unit}"


@pytest.mark.parametrize(
    ("runs", "red"),
    [
        # Newest first. The packet was stored and no record: the unit answers with an older one.
        ([(3, "failure", [packet(3, "u")]), (2, "success", [published(2, "u")])], [3]),
        # The record was stored too: the unit answers with the failed run's packet.
        ([(3, "cancelled", [packet(3, "u"), published(3, "u")])], [3]),
        # A later run published every one of its units: settled.
        ([(4, "success", [published(4, "u")]), (3, "failure", [packet(3, "u")])], []),
        # A later run published another unit only.
        ([(4, "success", [published(4, "v")]), (3, "failure", [packet(3, "u")])], [3]),
        # It failed before it had stored anything.
        ([(3, "failure", []), (2, "success", [published(2, "u")])], []),
    ],
)
def test_a_publishing_run_that_failed_half_way_is_red(
    feed: Feed, runs: list[tuple[int, str, list[str]]], red: list[int]
) -> None:
    feed.runs = [{"id": run, "conclusion": how} for run, how, _ in runs]
    feed.artifacts = {run: stored for run, _, stored in runs}
    document, _ = feed("one", empty_graph=True)
    assert document.get("failed_publishing_runs", []) == red
    assert document["status"] == ("REFUSED" if red else "OK")
    assert bool(feed.ceg.calls) != bool(red)


# ------------------------------------------------------------------ the command


def command(capsys: pytest.CaptureFixture[str], *argv: str) -> tuple[int, dict[str, Any]]:
    code = topology_ceg.main(list(argv))
    return code, json.loads(capsys.readouterr().out)


def test_the_command_refuses_half_an_option_and_the_wrong_gate(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("GATE_URL", raising=False)
    monkeypatch.delenv("L9_GATE_ENVIRONMENT", raising=False)
    where = ("feed", "--ceg", str(tmp_path), "--work", str(tmp_path / "work"))
    code, said = command(capsys, *where, "--empty-graph")
    assert (code, said["status"]) == (1, "REFUSED") and "need --reconcile" in said["detail"]
    code, said = command(capsys, *where, "--reconcile", "staging", "--empty-graph")
    assert code == 1 and "speaks to prod" in said["detail"]
    run = write_run(tmp_path / "run", 29)
    topology_ceg._begin(run, "staging")
    code, said = command(capsys, "send", "--run", str(run), "--reconcile", "staging", "--live")
    assert code == 1 and "speaks to prod" in said["detail"]
    monkeypatch.setenv("L9_GATE_ENVIRONMENT", "staging")
    code, said = command(capsys, "send", "--run", str(run), "--reconcile", "staging")
    assert (code, said["status"], said["state"]) == (0, "DRY_RUN", "lowered")


def test_no_output_of_a_reconciled_feed_names_a_repository_or_a_file(feed: Feed) -> None:
    previous = first_then(feed)
    documents = [feed("two", previous=previous)[0]]
    feed.ceg.outcome = "withdrawal_not_owner"
    feed.next = {"day": 30, "ends": (f"29:{A}",)}
    documents.append(feed("three", previous=previous)[0])
    documents.append(feed("four", previous=feed.root / "alpha")[0])
    text = json.dumps(documents)
    assert not [word for word in ("Quantum-L9", "alpha", str(feed.root)) if word in text]
    assert planner_ceg.REFUSED in text
