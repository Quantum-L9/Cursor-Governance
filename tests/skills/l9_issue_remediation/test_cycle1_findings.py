"""Regression tests for the fifteen findings of ORG-ISSUE-CONVERGENCE-01 cycle 1.

Each test drives the pack's scripts as an agent does: a subprocess, files, and ``gh``.
``gh`` is a recorded fake first on PATH, so a script that uses another transport, a token
or an unlisted route fails here. docs/specs/OIC-R1-skill-repair.md maps finding to test.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[3]
PACK = REPO / "skills" / "l9-issue-remediation"
SCRIPTS = PACK / "scripts"
ACCEPT = REPO / "skills" / "l9-pr-remediation" / "scripts" / "accept_issue_handoff.py"
SESSION_ROLE = REPO / "ops" / "autonomy" / "session_role.py"

APP = "acme/app"
TIP = "a" * 40
MERGE = "b" * 40
HEAD = "c" * 40
KEY = "ab" * 32
TRACKERS = Path(__file__).parent / "fixtures" / "nightly_trackers.json"
MARKER = f"<!-- l9-remediation-item/v1 kind=run key={KEY} -->"
WORKFLOW = ".github/workflows/feedback.yml"
PUBLISHER = "l9-nightly-dispatch[bot]"

FAKE_GH = """#!{python}
import json, os, sys
from pathlib import Path
home = Path(os.environ["FAKE_GH"])
args, method, path, stdin = sys.argv[1:], "GET", "", None
if args[:1] != ["api"]:
    sys.exit("fake gh: only `gh api` works on this surface: " + " ".join(args))
rest = iter(args[1:])
for arg in rest:
    if arg == "-X":
        method = next(rest)
    elif arg in ("-H", "--input"):
        next(rest)
        if arg == "--input":
            stdin = json.loads(sys.stdin.read())
    elif not arg.startswith("-"):
        path = arg
with (home / "calls.jsonl").open("a") as log:
    log.write(json.dumps({{"method": method, "path": path, "body": stdin, "argv": args}}) + "\\n")
table = json.loads((home / "routes.json").read_text())
base = path.split("?")[0]
if method == "PATCH":
    table["GET " + base].update(stdin)
    (home / "routes.json").write_text(json.dumps(table))
    answer = table["GET " + base]
elif method == "POST":
    answer = {{"html_url": "https://github.com/posted"}}
else:
    answer = table.get("GET " + path, table.get("GET " + base))
if answer is None or (isinstance(answer, dict) and "refuse" in answer):
    sys.exit("gh: " + (answer or {{"refuse": "Not Found (HTTP 404) " + path}})["refuse"])
if isinstance(answer, list):
    query = dict(part.split("=", 1) for part in path.partition("?")[2].split("&") if "=" in part)
    size, page = min(int(query.get("per_page", 30)), 100), int(query.get("page", 1))
    answer = answer[(page - 1) * size : page * size]
print(json.dumps(answer))
"""


class Run:
    """One run of the pack in a scratch directory, with a scripted GitHub."""

    def __init__(self, tmp: Path) -> None:
        self.dir = tmp / "run"
        self.gh = tmp / "gh"
        self.home = tmp / "home"
        for path in (self.dir, self.gh / "bin", self.home):
            path.mkdir(parents=True)
        tool = self.gh / "bin" / "gh"
        tool.write_text(FAKE_GH.format(python=sys.executable), encoding="utf-8")
        tool.chmod(0o755)
        self.routes({})
        self.env = {
            "PATH": f"{self.gh / 'bin'}:{os.environ['PATH']}",
            "HOME": str(self.home),
            "FAKE_GH": str(self.gh),
            "CLAUDE_CODE_SESSION_ID": "session-under-test",
        }

    def routes(self, table: dict[str, Any]) -> None:
        full = {f"GET {path}": answer for path, answer in table.items()}
        (self.gh / "routes.json").write_text(json.dumps(full), encoding="utf-8")

    def calls(self, method: str = "") -> list[dict]:
        log = self.gh / "calls.jsonl"
        rows = [json.loads(r) for r in log.read_text().splitlines()] if log.exists() else []
        return [row for row in rows if not method or row["method"] == method]

    def __call__(
        self, script: str | Path, *args: str, cwd: Path | None = None
    ) -> subprocess.CompletedProcess[str]:
        path = script if isinstance(script, Path) else SCRIPTS / script
        return subprocess.run(
            [sys.executable, str(path), *args],
            cwd=cwd or self.dir,
            env=self.env,
            capture_output=True,
            text=True,
            check=False,
            timeout=60,
        )

    def ok(self, script: str | Path, *args: str, code: int = 0) -> dict:
        done = self(script, *args)
        assert done.returncode == code, done.stdout + done.stderr
        assert done.stdout.strip(), f"no answer: {done.stderr}"
        answer: dict = json.loads(done.stdout.strip().splitlines()[-1])
        return answer

    def write(self, name: str, payload: object) -> str:
        (self.dir / name).write_text(json.dumps(payload), encoding="utf-8")
        return name

    def read(self, name: str) -> dict:
        loaded: dict = json.loads((self.dir / name).read_text(encoding="utf-8"))
        return loaded

    def ingest(self, *issues: dict, code: int = 0, repo: str = APP) -> dict:
        self.routes({f"repos/{repo}/issues": list(issues), **self.comments(*issues, repo=repo)})
        return self.ok("issue_ingest.py", "--repo", repo, "--output", "issues.json", code=code)

    @staticmethod
    def comments(*issues: dict, repo: str = APP) -> dict[str, Any]:
        return {f"repos/{repo}/issues/{row['number']}/comments": [] for row in issues}

    def settle(self, *args: str, code: int = 0, record: dict | None = None) -> dict:
        """post_merge.py with the run's record; by default it ties #5 to the pull request."""
        given = self.write("record.json", {f"{APP}#5": LANDED} if record is None else record)
        # An older script takes no record: it then fails on what it closes, not on the option.
        record_args = ("--actions", given) if self.offers("post_merge.py", "--actions") else ()
        return self.ok("post_merge.py", *POST_MERGE, *record_args, *args, code=code)

    def converge(self, records: dict, *args: str, code: int = 0) -> dict:
        given = self.write("verification.json", records)
        argv = ["--issues", "issues.json", "--verification", given, "--output", "plan.json"]
        self.ok("converge_run.py", *argv, *args, code=code)
        assert (self.dir / "plan.receipt.json").exists(), "no disposition is recorded per issue"
        return self.read("plan.receipt.json")

    def offers(self, script: str, option: str) -> bool:
        """True when the script documents the option, so a test can say it is missing."""
        return option in self(script, "--help").stdout


@pytest.fixture
def run(tmp_path: Path) -> Run:
    return Run(tmp_path)


def _issue(
    number: int, title: str = "Defect", body: str = "`src/a.py` fails", by: str = "someone"
) -> dict:
    return {
        "number": number,
        "title": title,
        "body": body,
        "labels": [],
        "state": "open",
        "user": {"login": by},
    }


def _registry(number: int = 84) -> dict:
    return {**_issue(number, "L9 CTO lane registry"), "labels": [{"name": "l9-cto-registry"}]}


def _tracker(number: int = 110) -> dict:
    return _issue(
        number,
        "Nightly findings (Core central scan)",
        "<!-- l9-nightly-findings -->\n- New: 1\n\n### New\n\n"
        "- [#118](https://x.invalid/118) `py/bad-tag-filter` (high) in `src/rules.py`\n\n"
        "### Still open\n\n"
        f"- [#11](https://x.invalid/11) `actions/untrusted-checkout/medium` in `{WORKFLOW}`\n\n"
        "### Advisory (not counted)\n\n"
        "- [#4](https://x.invalid/4) `B310` (warning) in `src/http.py`\n",
    )


def _record(path: str = "src/a.py", verdict: str = "exists", **extra: object) -> dict:
    return {
        "verdict": verdict,
        "tip_sha": TIP,
        "inspected_paths": [path],
        "existing_paths": [path],
        "observed": {"defect": "reproduced"},
        **extra,
    }


def _resolved(path: str = "src/a.py") -> dict:
    evidence = {"qualifying_evidence": True, "current_code_confirmed": True}
    return _record(path, "already-fixed", **evidence)


def _by_id(rows: list[dict]) -> dict[str, dict]:
    return {row["id"]: row for row in rows}


# --- 1: workflow and CI-pipeline issues have a route ----------------------------


def test_finding_01_a_workflow_mention_is_never_drained_unverified(run: Run) -> None:
    """Shaped like l9-semantic-compiler-engine#242: it only names a workflow."""
    run.ingest(_issue(242, "CI run failure", f"- Workflow: `{WORKFLOW}`\n\n{MARKER}\n", PUBLISHER))
    receipt = run.converge({}, code=2)
    assert receipt["status"] == "INCOMPLETE_CONVERGE"
    assert receipt["dispositions"][0]["disposition"] == "UNVERIFIED"


def test_finding_01_a_source_cause_behind_a_ci_failure_is_patched(run: Run) -> None:
    run.ingest(_issue(242, "CI run failure", f"- Workflow: `{WORKFLOW}`\n\n{MARKER}\n", PUBLISHER))
    run.write("verification.json", {f"{APP}#242": _record("src/rules.py")})
    run.ok("converge_run.py", *PLAN, code=2)
    member = run.read("plan.json")["clusters"][0]["members"][0]
    assert (member["ownership"], member["next_action"]) == ("CODEBASE", "patch")


def _handoff(run: Run, **live: object) -> tuple[dict, dict]:
    """Verify #110's workflow finding and hand it over. Returns records and GitHub routes."""
    run.ingest(_tracker())
    records = {
        f"{APP}#110/11": _record(WORKFLOW),
        f"{APP}#110/118": _resolved("src/rules.py"),
    }
    receipt = run.converge(records, code=2)
    assert _by_id(receipt["findings"])[f"{APP}#110/11"]["disposition"] == "HANDOFF_OWED"
    gate = run.ok("open_issues_gate.py", "--intent", "converge", "--issues", "plan.json")
    assert gate["reason"] == "workflow_handoff_ready"
    routes = {
        f"repos/{APP}": {"default_branch": "main"},
        f"repos/{APP}/commits/main": {"sha": TIP},
        f"repos/{APP}/pulls": [],
        **live,
    }
    run.routes(routes)
    return records, gate


def test_finding_01_a_workflow_defect_is_handed_off_and_accepted(run: Run) -> None:
    records, gate = _handoff(run)
    answer = run.ok(ACCEPT, "--handoff", gate["handoff"])
    assert answer["states"] == {f"{APP}#110/11": "ACCEPTED"}
    (item,) = json.loads(Path(answer["receipt"]).read_text())["items"]
    order = item["work_order"]
    assert order["edit_paths"] == [WORKFLOW]
    assert order["pull_request_carries"] == f"Refs {APP}#110"
    assert order.get("publish").endswith("make pr")
    receipt = run.converge(records, "--handoff-receipt", answer["receipt"])
    assert receipt["status"] == "COMPLETE"
    assert _by_id(receipt["findings"])[f"{APP}#110/11"]["disposition"] == "HANDED_OFF"
    assert run.calls("POST") == run.calls("PATCH") == []


def test_finding_01_an_ordinary_workflow_issue_also_waits_for_acceptance(run: Run) -> None:
    run.ingest(_issue(5, body=f"`{WORKFLOW}` checks out an untrusted ref"))
    records = {f"{APP}#5": _record(WORKFLOW)}
    receipt = run.converge(records, code=2)
    assert receipt["dispositions"][0]["disposition"] == "HANDOFF_OWED"
    assert run.read("plan.json")["completeness"]["reason"] == "handoff_not_accepted"
    (item,) = run.read("plan.json")["pr_handoff_items"]
    assert item.get("issue_reference") == f"Fixes {APP}#5"
    answer = {"id": f"{APP}#5", "state": "ACCEPTED", "revision": TIP, "reason": "ok", "next": ""}
    given = {
        "schema": "l9.pr-remediation.issue-handoff-receipt/v1",
        "handoff_sha256": "0" * 64,
        "items": [answer],
    }
    accepted = run.converge(records, "--handoff-receipt", run.write("receipt.json", given))
    assert accepted["dispositions"][0]["disposition"] == "HANDED_OFF"


def test_finding_01_handoff_failure_states_are_named(run: Run) -> None:
    moved = "d" * 40
    contents = f"repos/{APP}/contents/{WORKFLOW}"
    records, gate = _handoff(
        run,
        **{
            f"repos/{APP}/commits/main": {"sha": moved},
            f"{contents}?ref={TIP}": {"sha": "1"},
            f"{contents}?ref={moved}": {"sha": "2"},
        },
    )
    answer = run.ok(ACCEPT, "--handoff", gate["handoff"], code=2)
    (item,) = json.loads(Path(answer["receipt"]).read_text())["items"]
    assert item["state"] == "REFUSED"
    assert item["reason"].startswith("STALE_PATH")
    receipt = run.converge(records, "--handoff-receipt", answer["receipt"], code=2)
    assert receipt["status"] == "INCOMPLETE_CONVERGE"

    run.routes({})
    assert set(run.ok(ACCEPT, "--handoff", gate["handoff"], code=2)["states"].values()) == {
        "UNREAD"
    }
    document = json.loads(Path(gate["handoff"]).read_text())
    document["items"][0]["paths"] = [".github/CODEOWNERS"]
    protected = run.write("protected.json", document)
    answer = run.ok(ACCEPT, "--handoff", protected, code=2)
    (item,) = json.loads(Path(answer["receipt"]).read_text())["items"]
    assert item["reason"].startswith("PROTECTED_PATH")


def test_finding_01_an_acceptance_of_another_revision_does_not_count(run: Run) -> None:
    records, gate = _handoff(run)
    receipt_path = run.ok(ACCEPT, "--handoff", gate["handoff"])["receipt"]
    records[f"{APP}#110/11"]["tip_sha"] = "e" * 40
    assert run.converge(records, "--handoff-receipt", receipt_path, code=2)["status"] != "COMPLETE"


# --- 2: counted tracker findings have their own rows ----------------------------


def test_finding_02_each_counted_finding_has_a_row(run: Run) -> None:
    """UNVERIFIED is recorded, and it holds the run as an unverified issue does."""
    run.ingest(_tracker())
    receipt = run.converge({}, code=2)
    (tracker,) = receipt["dispositions"]
    assert tracker["disposition"] == "STANDING_TRACKER"
    rows = _by_id(receipt["findings"])
    assert set(rows) == {f"{APP}#110/118", f"{APP}#110/11"}, "advisory findings are not counted"
    assert {row["disposition"] for row in rows.values()} == {"UNVERIFIED"}
    assert rows[f"{APP}#110/118"]["rule"] == "py/bad-tag-filter"
    completeness = run.read("plan.json")["completeness"]
    assert receipt["status"] == completeness["status"] == "INCOMPLETE_CONVERGE"
    assert completeness["reason"] == "unverified"
    assert set(completeness["outstanding"]) == set(rows)


def test_finding_02_a_verified_source_finding_is_owed_a_fix(run: Run) -> None:
    run.ingest(_tracker())
    finding = f"{APP}#110/118"
    records = {finding: _record("src/rules.py"), f"{APP}#110/11": _resolved(WORKFLOW)}
    receipt = run.converge(records, code=2)
    assert _by_id(receipt["findings"])[finding]["disposition"] == "FIX_OWED"
    landed = run.write("actions.json", {finding: {"landed_pr": f"{APP}#7"}})
    receipt = run.converge(records, "--actions", landed)
    assert _by_id(receipt["findings"])[finding]["disposition"] == "FIX_PUBLISHED"


def test_finding_02_only_full_evidence_satisfies_a_resolved_finding(run: Run) -> None:
    run.ingest(_tracker())
    first, second = f"{APP}#110/118", f"{APP}#110/11"
    weak = _record("src/rules.py", "already-fixed", qualifying_evidence=True)
    receipt = run.converge({first: weak, second: _resolved(WORKFLOW)}, code=2)
    rows = _by_id(receipt["findings"])
    assert rows[first]["disposition"] == "UNVERIFIED"
    assert rows[second]["disposition"] == "ALREADY_SATISFIED"
    receipt = run.converge({first: _resolved("src/rules.py"), second: _resolved(WORKFLOW)})
    assert receipt["status"] == "COMPLETE"


# --- 3: a human blocker is recorded, never waited on ----------------------------

BLOCKER = {
    "name": "PostHog key has no owner",
    "owner": "founder",
    "unblock_action": "name the project that holds the key",
}


def test_finding_03_a_blocker_is_recorded_and_the_run_goes_on(run: Run) -> None:
    human = _issue(5, "Where does the key live?", "needs product decision")
    run.ingest(human, _issue(6))
    records = {f"{APP}#5": _record(blocker=BLOCKER), f"{APP}#6": _record("src/b.py")}
    receipt = run.converge(records, code=2)
    assert receipt["blocked"] == [{"id": f"{APP}#5", **BLOCKER, "missing": []}]
    rows = _by_id(receipt["dispositions"])
    assert rows[f"{APP}#5"]["disposition"] == "BLOCKED"
    assert rows[f"{APP}#6"]["disposition"] == "FIX_OWED"
    run.ingest(human)
    assert run.converge({f"{APP}#5": _record(blocker=BLOCKER)})["status"] == "COMPLETE"


def test_finding_03_an_unnamed_blocker_is_not_a_finished_run(run: Run) -> None:
    run.ingest(_issue(5, "Where does the key live?", "needs product decision"))
    receipt = run.converge({f"{APP}#5": _record()}, code=2)
    assert receipt["blocked"][0]["missing"] == ["name", "owner", "unblock_action"]
    assert run.read("plan.json")["completeness"]["reason"] == "blocker_unnamed"


def test_finding_03_a_label_alone_blocks_nothing(run: Run) -> None:
    run.ingest({**_issue(5), "labels": [{"name": "needs-decision"}]})
    receipt = run.converge({}, code=2)
    assert receipt["dispositions"][0]["disposition"] == "UNVERIFIED"
    assert receipt["blocked"] == []


def test_finding_03_the_skill_never_tells_a_run_to_wait() -> None:
    command = REPO / "commands" / "issues.md"
    texts = [PACK / "SKILL.md", command, *(PACK / "references").glob("*.md")]
    for path in texts:
        text = " ".join(path.read_text(encoding="utf-8").split()).lower()
        for phrase in ("resume after the letter", "then resume", "resume after the answer"):
            assert phrase not in text, (path.name, phrase)
    assert "--issues converge-actions.json --pr {url}" in command.read_text(encoding="utf-8")


# --- 4: bot-managed issues ------------------------------------------------------


@pytest.mark.parametrize(
    ("body", "by", "managed"),
    [
        (f"text\n\n{MARKER}\n", PUBLISHER, True),
        (f"{MARKER}\r\ntext", PUBLISHER, True),
        (MARKER.replace("kind=run", "kind=security"), PUBLISHER, True),
        (f"```\nlog\n\n(truncated)\n\n{MARKER}\n", PUBLISHER, True),
        (f"text\n\n{MARKER}\n", "someone", False),
        (f"text\n\n{MARKER}\n", "github-actions[bot]", False),
        (f"The marker `{MARKER}` is doubled.", PUBLISHER, False),
        (f"> {MARKER}", PUBLISHER, False),
        (f"```\n{MARKER}\n```", PUBLISHER, False),
        (f"````\n```\n{MARKER}\n```\n````\ntext", PUBLISHER, False),
        (f"````\n```\ntext\n{MARKER}\n````\ntext", PUBLISHER, False),
        (MARKER.replace(KEY, KEY[:-1]), PUBLISHER, False),
        (MARKER.replace("kind=run", "kind=other"), PUBLISHER, False),
    ],
    ids=[
        "last-line",
        "crlf",
        "security",
        "cut-inside-a-fence",
        "a-person",
        "another-bot",
        "inline",
        "quoted",
        "fenced",
        "nested-fence",
        "shorter-fence-does-not-close",
        "short-key",
        "kind",
    ],
)
def test_finding_04_the_marker_is_recognised_at_ingest(
    run: Run, body: str, by: str, managed: bool
) -> None:
    run.ingest(_issue(9, body=body, by=by))
    assert bool(run.read("issues.json")["issues"][0].get("bot_managed")) is managed


@pytest.mark.parametrize(
    ("repo", "managed"), [("Quantum-L9/l9-deploy", True), ("Quantum-L9/l9-ci-core", False)]
)
def test_finding_04_the_second_publisher_counts_only_in_its_repository(
    run: Run, repo: str, managed: bool
) -> None:
    run.ingest(_issue(9, body=MARKER, by="github-actions[bot]"), repo=repo)
    assert bool(run.read("issues.json")["issues"][0].get("bot_managed")) is managed


def test_finding_04_a_bot_managed_issue_awaits_its_publisher(run: Run) -> None:
    run.ingest(_issue(9, body=f"`src/a.py`\n\n{MARKER}", by=PUBLISHER))
    receipt = run.converge({f"{APP}#9": _resolved()})
    assert receipt["dispositions"][0]["disposition"] == "AWAITING_PUBLISHER_CLOSE"


def _protected() -> list[Any]:
    return [
        pytest.param(_issue(9, body=MARKER, by=PUBLISHER), "BOT_MANAGED", id="bot-managed"),
        pytest.param(_tracker(9), "STANDING_TRACKER", id="nightly"),
        pytest.param(_registry(9), "STANDING_TRACKER", id="registry"),
        pytest.param(_issue(9), "", id="plain-issue"),
        pytest.param({**_issue(9), "pull_request": {"url": "x"}}, "NOT_AN_ISSUE", id="pr"),
    ]


def _close(run: Run, *extra: str) -> subprocess.CompletedProcess[str]:
    return run(
        "close_resolved_issue.py",
        *("--issue", f"{APP}#9", "--cluster-id", "c", "--ownership", "CODEBASE"),
        *("--owning-repo", APP, "--change", "x", "--resume", "none"),
        *("--merged-pr", f"https://github.com/{APP}/pull/7"),
        *("--current-code-confirmation", json.dumps(_confirmation(9))),
        *extra,
    )


@pytest.mark.parametrize(("issue", "reason"), _protected())
def test_finding_04_neither_closer_touches_a_protected_issue(
    run: Run, issue: dict, reason: str
) -> None:
    """F-2350-1 and F-2350-6a: whatever names it, and in the dry run as in the live run."""
    run.routes(_merged_routes(9, issue))
    dry = _close(run, "--dry-run")
    assert run.calls("PATCH") == run.calls("POST") == []
    if not reason:
        assert dry.returncode == 0, dry.stderr
        assert _close(run).returncode == 0
        assert len(run.calls("PATCH")) == 1
        return
    live = _close(run)
    assert dry.returncode == live.returncode != 0
    assert dry.stderr == live.stderr
    assert reason in live.stderr
    code = 0 if reason == "BOT_MANAGED" else 2
    (row,) = run.settle("--apply", code=code, record={f"{APP}#9": LANDED})["issues"]
    if reason == "BOT_MANAGED":
        assert row["state"] == "AWAITING_PUBLISHER_CLOSE"
    else:
        assert (row["state"], reason in row["reason"]) == ("NOT_CLOSED", True)
    assert run.calls("PATCH") == run.calls("POST") == []


def test_finding_04_a_marker_in_a_comment_is_not_a_marker(run: Run) -> None:
    routes = _merged_routes(9, _issue(9, by=PUBLISHER))
    routes[f"repos/{APP}/issues/9/comments"] = [{"body": MARKER}]
    run.routes(routes)
    (row,) = run.settle(record={f"{APP}#9": LANDED})["issues"]
    assert row["state"] == "WOULD_CLOSE"


def test_finding_04_its_pull_request_references_and_does_not_close_it(run: Run) -> None:
    issue = _issue(9, body=MARKER, by=PUBLISHER)
    run.routes({f"repos/{APP}/pulls": [], f"repos/{APP}/issues/9": issue})
    landing = run.ok("pr_landing.py", "--issue", f"{APP}#9")
    assert landing.get("issue_reference") == f"Refs {APP}#9"


# --- 5: the verification record has a schema ------------------------------------


def test_finding_05_the_template_is_valid_empty_and_complete(run: Run) -> None:
    run.ingest(_issue(5), _tracker())
    made = run.ok("converge_run.py", "--issues", "issues.json", "--template", "verification")
    records = json.loads(Path(made["output"]).read_text())
    assert set(records) == {f"{APP}#5", f"{APP}#110/118", f"{APP}#110/11"}
    assert {row["verdict"] for row in records.values()} == {"unverified"}
    receipt = run.converge(records, code=2)
    assert receipt["status"] == "INCOMPLETE_CONVERGE"


@pytest.mark.parametrize(
    "record",
    [
        {**_record(), "requires_workflow_edit": False},
        {"verdict": "exists"},
        {**_record(), "verdict": "maybe"},
        {**_record(), "observed": {}},
        {**_record(), "tip_sha": "main"},
        {**_record(), "blocker": {"name": "x"}},
    ],
    ids=["unknown-key", "no-evidence", "verdict", "no-facts", "tip", "partial-blocker"],
)
def test_finding_05_an_invalid_record_is_refused_by_name(run: Run, record: dict) -> None:
    run.ingest(_issue(5))
    given = run.write("bad.json", {f"{APP}#5": record})
    done = run("converge_run.py", "--issues", "issues.json", "--verification", given)
    assert "BLOCKED: INVALID_VERIFICATION:" in done.stderr
    assert "Traceback" not in done.stderr


def test_finding_05_the_pack_validator_agrees_with_jsonschema(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    jsonschema = pytest.importorskip("jsonschema")
    monkeypatch.syspath_prepend(str(SCRIPTS))
    import pack_io

    schema = pack_io.load_schema("verification")
    reference = jsonschema.Draft202012Validator(schema)
    samples: list[object] = [
        {},
        [],
        {"x": _record()},
        {"x": {"verdict": "unverified"}},
        {"x": {"verdict": "exists"}},
        {"x": {**_record(), "extra": 1}},
        {"x": {**_record(), "inspected_paths": [""]}},
        {"x": {**_record(), "paths_exist": 1}},
        {"x": {**_record(), "blocker": BLOCKER}},
        {"x": {**_record(), "blocker": {"name": "x"}}},
    ]
    for path in (PACK / "schemas").glob("*.json"):
        jsonschema.Draft202012Validator.check_schema(json.loads(path.read_text()))
    for sample in samples:
        assert (not pack_io.schema_errors(sample, schema)) is reference.is_valid(sample), sample
    with pytest.raises(SystemExit, match="UNSUPPORTED_SCHEMA_KEYWORD"):
        pack_io.schema_errors(1, {"maximum": 3})


# --- 6: outputs live in a run directory -----------------------------------------


def test_finding_06_the_default_output_is_a_run_directory(run: Run, tmp_path: Path) -> None:
    clone = tmp_path / "clone"
    (clone / ".git").mkdir(parents=True)
    (clone / "CANONICAL_LAW.md").write_text("law", encoding="utf-8")
    run.routes({f"repos/{APP}/issues": []})
    done = run("issue_ingest.py", "--repo", APP, cwd=clone)
    assert done.returncode == 0, done.stderr
    written = Path(json.loads(done.stdout)["output"])
    assert written.is_file()
    assert run.home in written.parents
    assert sorted(path.name for path in clone.iterdir()) == [".git", "CANONICAL_LAW.md"]


def test_finding_06_a_path_in_a_governance_clone_is_refused(run: Run, tmp_path: Path) -> None:
    clone = tmp_path / "clone"
    (clone / ".git").mkdir(parents=True)
    (clone / "CANONICAL_LAW.md").write_text("law", encoding="utf-8")
    run.routes({f"repos/{APP}/issues": []})
    done = run("issue_ingest.py", "--repo", APP, "--output", "issues.json", cwd=clone)
    assert "OUTPUT_IN_GOVERNANCE_CLONE" in done.stderr
    assert not (clone / "issues.json").exists()
    run.env["L9_ISSUE_RUN_DIR"] = str(clone / "run")
    done = run("issue_ingest.py", "--repo", APP)
    assert "RUN_DIR_IN_WORK_TREE" in done.stderr


# --- 7: links --------------------------------------------------------------------


def _ingest_linked(run: Run, *issues: dict) -> tuple[dict, dict[str, dict]]:
    run.routes(
        {
            f"repos/{APP}/issues": list(issues),
            **run.comments(*issues),
            "repos/Quantum-L9/x/issues/1": {"refuse": "not enabled for this session (HTTP 403)"},
        }
    )
    args = ("--repo", APP, "--fetch-linked", "--output", "issues.json")
    return run.ok("issue_ingest.py", *args), _by_id(run.read("issues.json")["issues"])


@pytest.mark.parametrize("suffix", ["", f"\n{MARKER}"], ids=["tracker", "bot-managed"])
def test_finding_07_links_of_quoting_issues_are_not_followed(run: Run, suffix: str) -> None:
    issue = _tracker() if not suffix else _issue(9, by=PUBLISHER)
    issue["body"] += f"\nsee Quantum-L9/x#1{suffix}"
    answer, _ = _ingest_linked(run, issue)
    assert (answer["complete"], answer["unreadable_links"]) == (True, 0)
    assert not [call for call in run.calls() if "Quantum-L9" in call["path"]]


def test_finding_07_an_unreadable_link_marks_only_its_issue(run: Run) -> None:
    answer, rows = _ingest_linked(run, _issue(5, body="see Quantum-L9/x#1"), _issue(6))
    assert (answer["complete"], answer["partial"]) == (True, False)
    assert rows[f"{APP}#5"]["linkage"] == "UNREADABLE"
    assert "linkage" not in rows[f"{APP}#6"]
    receipt = run.converge({}, code=2)
    assert "403" in receipt["unreadable_links"][f"{APP}#5"]["Quantum-L9/x#1"]


# --- 8 and 11: landing -----------------------------------------------------------


def _pull(number: int, body: str, **extra: object) -> dict:
    return {
        "number": number,
        "title": "Fix",
        "body": body,
        "state": "open",
        "html_url": f"https://github.com/{APP}/pull/{number}",
        "head": {"ref": "fix/x", "sha": HEAD},
        **extra,
    }


def test_finding_08_landing_reads_the_open_pull_requests(run: Run) -> None:
    run.routes({f"repos/{APP}/pulls": [_pull(7, "Fixes #5")], f"repos/{APP}/issues/5": _issue(5)})
    landing = run.ok("pr_landing.py", "--issue", f"{APP}#5")
    assert (landing["action"], landing.get("pr"), landing.get("head")) == (
        "push_existing",
        7,
        "fix/x",
    )


@pytest.mark.parametrize(
    ("given", "name"),
    [("[{", "INVALID_JSON"), ("missing.json", "INPUT_MISSING"), ('{"a": 1}', "INVALID_OPEN_PRS")],
)
def test_finding_08_bad_input_is_a_named_error(run: Run, given: str, name: str) -> None:
    done = run("pr_landing.py", "--issue", f"{APP}#5", "--open-prs-json", given)
    assert f"BLOCKED: {name}:" in done.stderr
    assert "Traceback" not in done.stderr


def test_finding_08_a_file_is_still_an_offline_input(run: Run) -> None:
    given = run.write("prs.json", [])
    landing = run.ok("pr_landing.py", "--issue", f"{APP}#5", "--open-prs-json", given)
    assert landing["action"] == "first_pr"
    assert run.calls() == []


def test_finding_11_the_publish_step_follows_the_registered_role(run: Run) -> None:
    def publish() -> str:
        offline = ("--issue", f"{APP}#5", "--open-prs-json", "[]")
        return str(run.ok("pr_landing.py", *offline).get("publish"))

    run.env["L9_SESSION_ROLE_DIR"] = str(run.home / "roles")
    assert publish() == "PR_REMEDIATE=0 make pr"
    assert run(SESSION_ROLE, "register-child", "--cto-session", "session_cto").returncode == 0
    assert publish() == "PR_REMEDIATE=1 make pr"
    (record,) = (run.home / "roles").glob("*.json")
    record.write_text("{", encoding="utf-8")
    assert publish() == "PR_REMEDIATE=1 make pr", "an unreadable role is no ordinary session"


# --- 9: every input shape has a schema and a template ----------------------------


PLAN = ("--issues", "issues.json", "--verification", "verification.json", "--output", "plan.json")


def _covering(run: Run) -> str:
    """The corrective rows of cycle 1, as a file: both packs take this input."""
    row = {"repo": APP, "number": 7, "state": "OPEN", "title": "Fix", "body": "Fixes #5"}
    return run.write("prs.json", [{**row, "head_sha": HEAD}])


def test_finding_09_a_misspelled_actions_file_is_refused(run: Run) -> None:
    """On main the typo is accepted, and the plan is written as if it said something."""
    run.ingest(_issue(5))
    run.write("verification.json", {f"{APP}#5": _record()})
    bad = run.write("bad.json", {f"{APP}#5": {"landed": "typo"}})
    done = run("converge_run.py", *PLAN, "--actions", bad)
    assert not (run.dir / "plan.json").exists()
    assert "BLOCKED: INVALID_ACTIONS:" in done.stderr


def test_finding_09_a_corrective_row_without_usable_fields_is_refused(run: Run) -> None:
    """On main the row is ignored, and the gate answers as if none had been given."""
    run.ingest(_issue(5))
    argv = ("--intent", "converge", "--issues", "issues.json", "--created-prs", "1")
    bad = run.write("bad.json", [{"pr": 7}])
    gate = run.ok("open_issues_gate.py", *argv, "--corrective-prs", bad, code=2)
    assert "INVALID_CORRECTIVE_PRS" in gate["reason"]


def test_finding_09_the_actions_template_completes_a_run(run: Run) -> None:
    assert run.offers("converge_run.py", "--template"), "the actions file has no template"
    run.ingest(_issue(5))
    records = {f"{APP}#5": _record()}
    run.converge(records, code=2)
    argv = ("--issues", "issues.json", "--verification", "verification.json")
    made = run.ok("converge_run.py", *argv, "--template", "actions")
    actions = json.loads(Path(made["output"]).read_text())
    (row_id,) = actions
    run.converge(records, "--actions", made["output"], code=2)
    actions[row_id]["landed_pr"] = f"https://github.com/{APP}/pull/7"
    assert run.converge(records, "--actions", run.write("a.json", actions))["status"] == "COMPLETE"


def test_finding_09_the_corrective_template_reads_the_pull_request(run: Run) -> None:
    assert run.offers("open_issues_gate.py", "--template"), "the corrective rows have no template"
    run.routes({f"repos/{APP}/pulls/7": _pull(7, "Fixes #5")})
    argv = ("--intent", "converge", "--template", "corrective-prs", "--pr", f"{APP}#7")
    made = run.ok("open_issues_gate.py", *argv)
    (row,) = json.loads(Path(made["output"]).read_text())
    assert (row["number"], row["state"], row["head_sha"]) == (7, "OPEN", HEAD)


# --- 10: comments go through gh api ----------------------------------------------

COMMENT = (
    *("--issue", f"{APP}#5", "--cluster-id", "c", "--ownership", "CODEBASE"),
    *("--owning-repo", APP, "--change", "x", "--resume", "none"),
)


def test_finding_10_a_comment_needs_no_token(run: Run) -> None:
    run.env["GH_TOKEN"] = "placeholder"
    run.routes({f"repos/{APP}/issues/5/comments": []})
    assert run.ok("post_issue_comment.py", *COMMENT)["duplicate"] is False
    (post,) = run.calls("POST")
    assert post["path"] == f"repos/{APP}/issues/5/comments"
    assert "User-Agent: Quantum-L9-l9-issue-remediation" in post["argv"]
    assert post["body"]["body"].count("Generated by [Claude Code]") == 1
    run.routes({f"repos/{APP}/issues/5/comments": [post["body"]]})
    assert run.ok("post_issue_comment.py", *COMMENT)["duplicate"] is True
    assert len(run.calls("POST")) == 1


def test_finding_10_dry_run_reaches_nothing(run: Run) -> None:
    assert run("post_issue_comment.py", *COMMENT, "--dry-run").returncode == 0
    assert run.calls() == []


# --- 12: the gate reads what the pack writes --------------------------------------


@pytest.mark.parametrize("name", ["issues.json", "plan.json"])
def test_finding_12_the_gate_accepts_both_pack_outputs(run: Run, name: str) -> None:
    """On main: issues.json gives automatable_issues_remain, plan.json inventory_incomplete."""
    run.ingest(_issue(5), _tracker())
    run.write("verification.json", {f"{APP}#5": _record()})
    run.ok("converge_run.py", *PLAN, code=2)
    argv = ("--intent", "converge", "--issues", name, "--created-prs", "1")
    done = run("open_issues_gate.py", *argv, "--corrective-prs", _covering(run))
    gate = json.loads(done.stdout)
    assert gate["reason"] == "corrective_prs_awaiting_landing"
    assert done.returncode == 0
    (item,) = json.loads(Path(gate["handoff"]).read_text())["items"]
    assert (item["pr"], item["head_sha"], item["issues"]) == (7, HEAD, [f"{APP}#5"])


def test_finding_12_an_uncovered_unverified_issue_still_blocks(run: Run) -> None:
    """On main an unverified issue is skipped as soon as a labelled one is covered."""
    run.ingest({**_issue(5), "labels": [{"name": "bug"}]}, _issue(6))
    argv = ("--intent", "converge", "--issues", "issues.json", "--created-prs", "1")
    done = run("open_issues_gate.py", *argv, "--corrective-prs", _covering(run))
    assert json.loads(done.stdout)["chain"] is False
    assert done.returncode == 2


# --- 13: published is not merged, and the merge is followed up ---------------------


def _confirmation(number: int) -> dict:
    return {
        "issue": f"{APP}#{number}",
        "default_branch_sha": TIP,
        "inspected_paths": ["src/a.py"],
        "defect_gone": True,
        "observed": {"read": "src/a.py"},
    }


MERGED_AT = "2026-12-20T12:00:00Z"


def _merged_routes(
    number: int, issue: dict, *, tip_blob: str = "1", text: str = ""
) -> dict[str, Any]:
    def tree(blob: str) -> dict:
        return {"truncated": False, "tree": [{"path": "src/a.py", "type": "blob", "sha": blob}]}

    merged = {"state": "closed", "merged_at": MERGED_AT, "merge_commit_sha": MERGE}
    pull = _pull(7, text or f"Fixes #{number}", **merged)
    return {
        f"repos/{APP}": {"default_branch": "main"},
        f"repos/{APP}/commits/main": {"sha": TIP},
        f"repos/{APP}/pulls/7": pull,
        f"repos/{APP}/pulls/7/commits": [{"commit": {"message": "fix"}}],
        f"repos/{APP}/pulls/7/files": [{"filename": "src/a.py"}],
        f"repos/{APP}/compare/{MERGE}...{TIP}": {"status": "ahead"},
        f"repos/{APP}/git/trees/{MERGE}": tree("1"),
        f"repos/{APP}/git/trees/{TIP}": tree(tip_blob),
        f"repos/{APP}/contents/src/a.py": {"path": "src/a.py"},
        f"repos/{APP}/issues/{number}": issue,
        f"repos/{APP}/issues/{number}/comments": [],
    }


POST_MERGE = ("--merged-pr", f"https://github.com/{APP}/pull/7", "--output", "pm.json")
LANDED = {"landed_pr": f"https://github.com/{APP}/pull/7"}


def test_finding_13_a_published_fix_is_not_fixed(run: Run) -> None:
    run.ingest(_issue(5))
    records = {f"{APP}#5": _record()}
    run.converge(records, code=2)
    landed = run.write("a.json", {f"{APP}#5": LANDED})
    receipt = run.converge(records, "--actions", landed)
    assert receipt["dispositions"][0]["disposition"] == "FIX_PUBLISHED"
    # A string that claims the merge is no input at all: only a read pull request counts.
    claimed = run.write("b.json", {f"{APP}#5": {**LANDED, "merged_pr": f"{APP}#7"}})
    done = run("converge_run.py", *PLAN, "--actions", claimed)
    assert "BLOCKED: INVALID_ACTIONS:" in done.stderr
    run.routes(_merged_routes(5, _issue(5)))
    run.settle()
    receipt = run.converge(records, "--actions", landed, "--post-merge", "pm.json", code=2)
    row = receipt["dispositions"][0]
    assert row["disposition"] == "MERGED_NOT_CLOSED", "a preview settles nothing"
    run.settle("--apply")
    receipt = run.converge(records, "--actions", landed, "--post-merge", "pm.json")
    assert receipt["dispositions"][0]["disposition"] == "FIXED"


def test_finding_13_post_merge_confirms_then_closes(run: Run) -> None:
    run.routes(_merged_routes(5, _issue(5)))
    preview = run.settle()
    assert preview["issues"][0]["state"] == "WOULD_CLOSE"
    assert run.calls("POST") == run.calls("PATCH") == []
    (row,) = run.settle("--apply")["issues"]
    assert (row["state"], row["tip"]) == ("CLOSED", TIP)
    body = run.calls("POST")[0]["body"]["body"]
    assert TIP in body
    assert "src/a.py" in body
    assert run.calls("PATCH")[0]["body"]["state"] == "closed"


@pytest.mark.parametrize(
    "text",
    [
        f"Refs {APP}#110",
        "Refs #12",
        "Refs #5 (first part only)",
        "refs https://github.com/{}/issues/5",
    ],
    ids=["tracker", "pull-request", "partial", "url"],
)
def test_finding_13_a_reference_never_closes_anything(run: Run, text: str) -> None:
    """With a record of #5 or without one, a pull request that only references closes nothing."""
    run.routes(_merged_routes(5, _issue(5), text=text.format(APP)))
    result = run.settle("--apply", code=2)
    assert result["issues"][0]["state"] == "NOT_CLOSED"
    assert "NOT_NAMED" in result["issues"][0]["reason"]
    result = run.settle("--apply", code=2, record={})
    assert result["outcome"] == "NOTHING_RECORDED"
    assert [row["state"] for row in result["issues"]] == ["NAMED_ONLY"]
    assert run.calls("PATCH") == run.calls("POST") == []


@pytest.mark.parametrize("word", ["Fix", "fixes", "Fixed", "close", "Closes:", "resolved"])
def test_finding_13_every_closing_keyword_is_a_candidate(run: Run, word: str) -> None:
    run.routes(_merged_routes(5, _issue(5), text=f"{word} #5\nRefs #5\nRefs #6"))
    rows = run.settle()["issues"]
    states = {row["issue"]: row["state"] for row in rows}
    assert states == {f"{APP}#5": "WOULD_CLOSE", f"{APP}#6": "NAMED_ONLY"}


def test_finding_13_an_issue_the_merge_closed_still_gets_its_evidence(run: Run) -> None:
    run.routes(_merged_routes(5, {**_issue(5), "state": "closed"}))
    (row,) = run.settle("--apply")["issues"]
    assert row["state"] == "CLOSED_AT_MERGE"
    assert len(run.calls("POST")) == 1
    assert run.calls("PATCH") == []


@pytest.mark.parametrize(
    ("issue", "blob", "state", "reason"),
    [
        (_issue(5), "2", "NOT_CLOSED", "FIX_CHANGED_SINCE_MERGE"),
        (_issue(5, body="stays open until released"), "1", "NOT_CLOSED", "done criteria"),
    ],
    ids=["changed-since", "held"],
)
def test_finding_13_an_unconfirmed_issue_stays_open(
    run: Run, issue: dict, blob: str, state: str, reason: str
) -> None:
    run.routes(_merged_routes(5, issue, tip_blob=blob))
    (row,) = run.settle("--apply", code=2)["issues"]
    assert row["state"] == state
    assert reason in row.get("reason", "")
    assert run.calls("POST") == run.calls("PATCH") == []


def test_finding_13_a_merge_outside_the_default_branch_confirms_nothing(run: Run) -> None:
    routes = _merged_routes(5, _issue(5))
    routes[f"repos/{APP}/compare/{MERGE}...{TIP}"] = {"status": "diverged"}
    run.routes(routes)
    (row,) = run.settle("--apply", code=2)["issues"]
    assert "MERGE_NOT_ON_DEFAULT_BRANCH" in row["reason"]
    assert run.calls("PATCH") == []


def test_finding_13_an_unmerged_pull_request_settles_nothing(run: Run) -> None:
    run.routes({**_merged_routes(5, _issue(5)), f"repos/{APP}/pulls/7": _pull(7, "Fixes #5")})
    given = run.write("record.json", {f"{APP}#5": LANDED})
    done = run("post_merge.py", *POST_MERGE, "--actions", given, "--apply")
    assert "BLOCKED: NOT_MERGED:" in done.stderr


@pytest.mark.parametrize(
    ("live", "state", "reason"),
    [
        ({}, "ACCEPTED", "open at the handed head"),
        ({"head": {"ref": "fix/x", "sha": "d" * 40}}, "REFUSED", "STALE_HEAD"),
        ({"state": "closed"}, "REFUSED", "PR_CLOSED"),
        ({"state": "closed", "merged_at": "x"}, "MERGED", "already merged"),
    ],
    ids=["open", "moved", "closed", "merged"],
)
def test_finding_13_the_pr_handoff_is_answered_with_a_receipt(
    run: Run, live: dict, state: str, reason: str
) -> None:
    run.ingest(_issue(5))
    run.routes({f"repos/{APP}/pulls/7": _pull(7, "Fixes #5")})
    argv = ("--intent", "converge", "--issues", "issues.json", "--pr", f"{APP}#7")
    gate = run.ok("open_issues_gate.py", *argv)
    assert str(ACCEPT) in gate["next"]
    run.routes({f"repos/{APP}/pulls/7": _pull(7, "Fixes #5", **live)})
    code = 2 if state == "REFUSED" else 0
    answer = run.ok(ACCEPT, "--handoff", gate["handoff"], code=code)
    (item,) = json.loads(Path(answer["receipt"]).read_text())["items"]
    assert item["state"] == state
    assert reason in item["reason"]
    if state == "ACCEPTED":
        assert item["audit"] == "no_handoff"
        assert "pr_fleet.py plan" in item["next"]


@pytest.mark.parametrize("reference", [f"Refs {APP}#110", "no issue named"])
def test_finding_13_no_open_pull_request_is_left_out_silently(run: Run, reference: str) -> None:
    run.ingest(_tracker())
    run.converge({}, code=2)
    run.routes({f"repos/{APP}/pulls/7": _pull(7, reference)})
    argv = ("--intent", "converge", "--issues", "plan.json", "--pr", f"{APP}#7")
    gate = run.ok("open_issues_gate.py", *argv)
    if reference.startswith("Refs"):
        (item,) = json.loads(Path(gate["handoff"]).read_text())["items"]
        assert item["issues"] == [f"{APP}#110"]
    else:
        assert gate["handoff_refused"] == {"NAMES_NO_ISSUE": [f"{APP}#7"]}


# --- second audit: the status never contradicts the receipt beside it ----------------


@pytest.mark.parametrize("bot", [False, True], ids=["ordinary", "bot-managed"])
@pytest.mark.parametrize(
    "verdict",
    ["already-fixed", "duplicate", "superseded", "not-reproducible", "does-not-exist"],
)
def test_audit_07_a_resolved_verdict_without_evidence_holds_the_run(
    run: Run, verdict: str, bot: bool
) -> None:
    """The verification template with the verdict and the inspection filled in, no more."""
    text = f"`src/a.py`\n\n{MARKER}" if bot else "`src/a.py` fails"
    run.ingest(_issue(5, body=text, by=PUBLISHER if bot else "someone"))
    flags = {"qualifying_evidence": False, "current_code_confirmed": False}
    receipt = run.converge({f"{APP}#5": _record(verdict=verdict, **flags)}, code=2)
    assert receipt["status"] == "INCOMPLETE_CONVERGE"
    assert receipt["dispositions"][0]["disposition"] == "UNVERIFIED"
    assert run.read("plan.json")["completeness"]["outstanding"] == [f"{APP}#5"]


def test_audit_07_the_same_verdict_with_evidence_completes(run: Run) -> None:
    run.ingest(_issue(5))
    plan = {f"{APP}#5": _resolved()}
    run.converge(plan, code=2)
    done = run.write("a.json", {f"{APP}#5": {"closed": True}})
    receipt = run.converge(plan, "--actions", done)
    assert receipt["dispositions"][0]["disposition"] == "ALREADY_SATISFIED"


def _audited_tracker(stated: int, *, alerts: int = 0, listed: str = "") -> dict:
    """A tracker body as l9-ci-core `tools/nightly_sink.py` writes it."""
    return _issue(
        77,
        "Nightly findings (Core central scan)",
        "<!-- l9-nightly-findings -->\n"
        f"- All counted tools, open in code scanning: **{alerts}** (previous night 0)\n"
        f"- pip-audit, known vulnerabilities: **{stated}** in 40 audited packages\n\n"
        "## pip-audit (full resolved lock)\n\n"
        f"- Known vulnerabilities: **{stated}** · New: 0 · Fixed: 1 · Waived: 1\n\n"
        f"### Known vulnerabilities\n\n{listed}\n"
        "### Fixed since the previous night\n\n- `old==1.0:GHSA-old`\n\n"
        "### Waived (central finding-waiver ledger)\n\n"
        "- `held==1.0` [GHSA-held](https://osv.dev/vulnerability/GHSA-held); fixed in: none"
        " published — waiver `W-1`\n",
    )


VULNERABLE = (
    "- `aiohttp==3.9.1` [GHSA-aaaa](https://osv.dev/vulnerability/GHSA-aaaa)"
    " (CVE-2024-1); fixed in: 3.9.2\n"
)


def test_audit_08_a_known_vulnerability_has_a_row(run: Run) -> None:
    run.ingest(_audited_tracker(1, listed=VULNERABLE))
    receipt = run.converge({}, code=2)
    (row,) = receipt["findings"]
    assert (row["rule"], row["path"]) == ("GHSA-aaaa", "aiohttp==3.9.1")
    assert row["disposition"] == "UNVERIFIED"
    assert {hold["reason"] for hold in receipt["holds"]} == {"unverified"}
    receipt = run.converge({row["id"]: _record("pyproject.toml")}, code=2)
    assert receipt["findings"][0]["disposition"] == "FIX_OWED"


@pytest.mark.parametrize(
    ("stated", "alerts", "listed", "unread"),
    [(3, 0, VULNERABLE, 2), (1, 0, "- something new: aiohttp\n", 1), (0, 4, "", 4)],
    ids=["cut-listing", "unknown-shape", "alerts"],
)
def test_audit_08_a_finding_the_tracker_states_but_nobody_read_holds_the_run(
    run: Run, stated: int, alerts: int, listed: str, unread: int
) -> None:
    run.ingest(_audited_tracker(stated, alerts=alerts, listed=listed))
    records = {f"{APP}#77/GHSA-aaaa@aiohttp==3.9.1": _resolved("pyproject.toml")}
    receipt = run.converge(records if listed == VULNERABLE else {}, code=2)
    (hold,) = receipt["holds"]
    assert (hold["id"], hold["reason"]) == (f"{APP}#77", "findings_unread")
    assert hold["detail"].startswith(f"{unread} ")
    assert receipt["dispositions"][0]["disposition"] == "TRACKER_UNREAD"


@pytest.mark.parametrize(
    ("tracker", "alerts", "packages"),
    [
        ("Quantum-L9/l9-node-template#77", {"1", "2"}, {"anyio==4.13.0"}),
        ("Quantum-L9/Gate_SDK#107", {"8", "9"}, {"docutils==0.23"}),
    ],
)
def test_audit_08_live_trackers_are_read_in_full(
    run: Run, tracker: str, alerts: set[str], packages: set[str]
) -> None:
    """Bodies read on 2026-12-24, cut to two lines a listing with the totals to match."""
    issue = json.loads(TRACKERS.read_text(encoding="utf-8"))[tracker]
    run.ingest(issue, repo=tracker.split("#")[0])
    receipt = run.converge({}, code=2)
    rows = receipt["findings"]
    assert {row["alert_id"] for row in rows if row["alert_id"]} == alerts
    assert {row["path"] for row in rows if not row["alert_id"]} == packages
    assert len(rows) == 4
    assert receipt["dispositions"][0]["disposition"] == "STANDING_TRACKER"
    assert {hold["reason"] for hold in receipt["holds"]} == {"unverified"}


def test_audit_08_waived_alerts_are_not_counted(run: Run) -> None:
    waived = "### Waived\n\n- [#9](https://x.invalid/9) `r` (high) in `src/a.py` — waiver `W-2`\n"
    issue = _audited_tracker(0)
    run.ingest({**issue, "body": issue["body"] + waived})
    assert run.converge({})["findings"] == []


FENCE = "`" * 3


@pytest.mark.parametrize(
    "text",
    [
        "Fixes #5",
        f"{FENCE}\nFixes #5\n{FENCE}",
        "Example:\n\n    Fixes #5",
        f"- item\n\n  {FENCE}\n  x\n\n  Fixes #5\n  {FENCE}",
        "<pre>Fixes #5</pre>",
        "<code>Fixes #5</code>",
        "- a\n  > Fixes #5",
        "<!-- Fixes #5 -->",
    ],
    ids=["prose", "fence", "indented", "list-fence", "pre", "code", "list-quote", "comment"],
)
def test_audit_15_text_alone_closes_nothing(run: Run, text: str) -> None:
    """Whatever the markup, only the run's record makes an issue a candidate."""
    run.routes(_merged_routes(5, _issue(5), text=text))
    for record in ({}, {f"{APP}#6": LANDED}, {f"{APP}#5": {"landed_pr": f"{APP}#8"}}):
        result = run.settle("--apply", code=2, record=record)
        rows = {row["issue"]: row["state"] for row in result["issues"]}
        assert rows[f"{APP}#5"] == "NAMED_ONLY"
        assert not [call for call in run.calls() if "issues/5" in call["path"]], "not even read"
    assert run.calls("PATCH") == run.calls("POST") == []


def test_audit_15_a_pull_request_nobody_recorded_is_not_a_success(run: Run) -> None:
    run.routes(_merged_routes(5, _issue(5), text="A small fix\n#5 is unrelated"))
    result = run.settle("--apply", code=2, record={})
    assert (result["outcome"], result["issues"]) == ("NAMES_NO_ISSUE", [])


@pytest.mark.parametrize("confirmed", [False, True])
@pytest.mark.parametrize(
    "events",
    [[("reopened", "2026-12-21T00:00:00Z")], []],
    ids=["after-the-merge", "time-unknown"],
)
def test_audit_10_an_issue_reopened_after_the_merge_is_left_alone(
    run: Run, events: list[tuple[str, str]], confirmed: bool
) -> None:
    run.ingest(_issue(5))
    landed = run.write("a.json", {f"{APP}#5": LANDED})
    routes = _merged_routes(5, {**_issue(5), "state_reason": "reopened"})
    rows = [{"event": name, "created_at": at} for name, at in events]
    routes[f"repos/{APP}/issues/5/events"] = rows
    run.routes(routes)
    given = run.write("c.json", {f"{APP}#5": _confirmation(5)} if confirmed else {})
    (row,) = run.settle("--apply", "--confirmation", given)["issues"]
    assert (row["state"], row["reason"]) == ("LEFT_ALONE", "REOPENED_AFTER_MERGE")
    assert run.calls("PATCH") == run.calls("POST") == []
    after = ("--actions", landed, "--post-merge", "pm.json")
    receipt = run.converge({f"{APP}#5": _record()}, *after, code=2)
    assert receipt["dispositions"][0]["disposition"] == "REOPENED"


def test_audit_10_an_issue_reopened_before_the_merge_is_closed(run: Run) -> None:
    routes = _merged_routes(5, {**_issue(5), "state_reason": "reopened"})
    before = {"event": "reopened", "created_at": "2026-12-01T00:00:00Z"}
    routes[f"repos/{APP}/issues/5/events"] = [before]
    run.routes(routes)
    (row,) = run.settle("--apply")["issues"]
    assert row["state"] == "CLOSED"


@pytest.mark.parametrize("why", ["not_planned", "duplicate"])
def test_audit_10_an_issue_closed_for_another_reason_is_not_fixed(run: Run, why: str) -> None:
    run.ingest(_issue(5))
    run.routes(_merged_routes(5, {**_issue(5), "state": "closed", "state_reason": why}))
    (row,) = run.settle("--apply")["issues"]
    assert (row["state"], row["reason"]) == ("LEFT_ALONE", f"CLOSED_AS_{why.upper()}")
    assert run.calls("POST") == run.calls("PATCH") == []
    receipt = run.converge({f"{APP}#5": _record()}, "--post-merge", "pm.json")
    assert receipt["dispositions"][0]["disposition"] == "LEFT_ALONE"


@pytest.mark.parametrize(
    ("inventory", "gap"),
    [
        ({"complete": False, "errors": ["listing refused"]}, ["listing refused"]),
        ({"complete": True, "errors": ["one repository refused"]}, ["one repository refused"]),
        ({"complete": False, "errors": []}, ["the inventory is marked incomplete"]),
        ({"complete": True, "partial": True}, ["the inventory is marked incomplete"]),
        ({}, ["the inventory does not say whether it is complete"]),
    ],
    ids=["refused", "error-only", "incomplete", "partial", "not-said"],
)
def test_audit_11_a_partial_inventory_is_never_a_finished_run(
    run: Run, inventory: dict, gap: list[str]
) -> None:
    run.write("issues.json", {"issues": [], "issue_count": 0, **inventory})
    receipt = run.converge({}, code=2)
    assert receipt["status"] == "INCOMPLETE_CONVERGE"
    held = [(hold["id"], hold["reason"], hold["detail"]) for hold in receipt["holds"]]
    assert held == [("inventory", "inventory_incomplete", detail) for detail in gap]


def test_audit_19_a_bare_list_is_not_a_whole_inventory(run: Run) -> None:
    run.write("issues.json", [])
    receipt = run.converge({}, code=2)
    assert [hold["reason"] for hold in receipt["holds"]] == ["inventory_incomplete"]


def test_audit_11_a_whole_empty_inventory_completes(run: Run) -> None:
    run.ingest()
    assert run.converge({})["status"] == "COMPLETE"


def test_audit_13_a_commit_without_a_pull_request_holds_the_run(run: Run) -> None:
    run.ingest(_issue(5), _tracker())
    issue, finding = f"{APP}#5", f"{APP}#110/118"
    records = {
        issue: _record(),
        finding: _record("src/rules.py"),
        f"{APP}#110/11": _resolved(WORKFLOW),
    }
    done = {row_id: {"commit": "a" * 40} for row_id in (issue, finding)}
    receipt = run.converge(records, "--actions", run.write("a.json", done), code=2)
    rows = _by_id([*receipt["dispositions"], *receipt["findings"]])
    assert rows[issue]["disposition"] == rows[finding]["disposition"] == "FIX_COMMITTED"
    held = {hold["id"]: hold["reason"] for hold in receipt["holds"]}
    assert held == {issue: "fix_unpublished", finding: "fix_unpublished"}
    done = {row_id: {**row, **LANDED} for row_id, row in done.items()}
    receipt = run.converge(records, "--actions", run.write("a.json", done))
    assert receipt["status"] == "COMPLETE"


def test_audit_14_a_merge_that_did_not_close_the_issue_holds_the_run(run: Run) -> None:
    run.ingest(_issue(5))
    landed = run.write("a.json", {f"{APP}#5": LANDED})
    run.routes(_merged_routes(5, _issue(5), tip_blob="2"))
    run.settle("--apply", code=2)
    after = ("--actions", landed, "--post-merge", "pm.json")
    receipt = run.converge({f"{APP}#5": _record()}, *after, code=2)
    assert receipt["dispositions"][0]["disposition"] == "MERGED_NOT_CLOSED"
    (hold,) = receipt["holds"]
    assert (hold["id"], hold["reason"]) == (f"{APP}#5", "not_closed")
    assert "FIX_CHANGED_SINCE_MERGE" in hold["detail"]


def test_audit_14_a_sibling_does_not_inherit_the_pull_request(run: Run) -> None:
    """#5 and #6 share one defect and one cluster; the pull request names only #5."""
    run.ingest(_issue(5), _issue(6, body=f"`src/a.py` fails as in {APP}#5"))
    records = {f"{APP}#5": _record(), f"{APP}#6": _record()}
    landed = run.write("a.json", {f"{APP}#5": LANDED})
    receipt = run.converge(records, "--actions", landed, code=2)
    assert len(run.read("plan.json")["clusters"]) == 1
    rows = {row["id"]: row["disposition"] for row in receipt["dispositions"]}
    assert rows == {f"{APP}#5": "FIX_PUBLISHED", f"{APP}#6": "FIX_OWED"}
    run.routes(_merged_routes(5, _issue(5)))
    run.settle("--apply")
    after = ("--actions", landed, "--post-merge", "pm.json")
    receipt = run.converge(records, *after, code=2)
    assert [hold["id"] for hold in receipt["holds"]] == [f"{APP}#6"]


SPLIT = (
    "| ID | Defect | Evidence |\n|---|---|---|\n"
    "| AB-1 | `src/a.py` drops a row | read |\n"
    "| AB-2 | `src/a.py` keeps one of two formats | read |\n"
)


def test_audit_17_every_unit_of_a_split_issue_has_a_row(run: Run) -> None:
    run.ingest(_issue(5, body=SPLIT))
    first, second = f"{APP}#5/AB-1", f"{APP}#5/AB-2"
    landed = run.write("a.json", {first: LANDED})
    observed = {"defect": "reproduced", "AB-2": {"architecture_hold": True, "decision": "format"}}
    record = _record(observed=observed)
    receipt = run.converge({f"{APP}#5": record}, "--actions", landed, code=2)
    rows = {row["id"]: (row["disposition"], row.get("parent")) for row in receipt["dispositions"]}
    assert rows == {
        first: ("FIX_PUBLISHED", f"{APP}#5"),
        second: ("BLOCKER_UNNAMED", f"{APP}#5"),
    }
    assert [row["id"] for row in receipt["blocked"]] == [second]
    named = {f"{APP}#5": {**record, "blocker": BLOCKER}}
    receipt = run.converge(named, "--actions", landed)
    assert receipt["blocked"] == [{"id": second, **BLOCKER, "missing": []}]
    # The parent is no candidate: one published unit does not close the issue.
    run.routes(_merged_routes(5, _issue(5, body=SPLIT)))
    result = run.settle("--apply", record={first: LANDED})
    assert [row["state"] for row in result["issues"]] == ["NAMED_ONLY"]
    assert run.calls("PATCH") == []


def test_audit_14_the_record_is_keyed_by_row(run: Run) -> None:
    run.ingest(_issue(5))
    run.write("verification.json", {f"{APP}#5": _record()})
    done = run("converge_run.py", *PLAN, "--actions", run.write("a.json", {"cluster-x": LANDED}))
    assert "BLOCKED: INVALID_ACTIONS:" in done.stderr


def test_audit_12_a_commit_is_a_commit_id(run: Run) -> None:
    run.ingest(_issue(5))
    run.write("verification.json", {f"{APP}#5": _record()})
    claimed = run.write("a.json", {f"{APP}#5": {"commit": "done"}})
    done = run("converge_run.py", *PLAN, "--actions", claimed)
    assert "BLOCKED: INVALID_ACTIONS:" in done.stderr


# One entry per disposition: does it hold the run, the kinds of row that can be in it, the
# row's own fields, and what the run recorded for it.
_FIX = {"next_action": "patch"}
_NAMED = {"next_action": "ask_human", "verification": {"blocker": BLOCKER}}
_HANDOFF = {"next_action": "handoff_pr_remediation"}
_ALL = ("issue", "finding", "unit")
_ISSUE = ("issue",)


def _closed_as(verdict: str) -> tuple[bool, tuple[str, ...], dict, dict]:
    row = {"next_action": "close", "verification": {"verdict": verdict}}
    return False, _ALL, row, {"closed": True}


def _merge(state: str, reason: str = "") -> dict:
    return {**LANDED, "merge": {"state": state, "reason": reason}}


STATE_TABLE: dict[str, tuple[bool, tuple[str, ...], dict, dict]] = {
    "FIXED": (False, _ISSUE, _FIX, _merge("CLOSED")),
    "FIX_PUBLISHED": (False, _ALL, _FIX, LANDED),
    "CLOSE_PUBLISHED": (
        False,
        _ISSUE,
        {"next_action": "close", "verification": {"verdict": "already-fixed"}},
        {**LANDED, "already_fixed": True},
    ),
    "FIX_COMMITTED": (True, _ALL, _FIX, {"commit": "a" * 40}),
    "FIX_OWED": (True, _ALL, _FIX, {}),
    "MERGED_NOT_CLOSED": (True, _ISSUE, _FIX, _merge("NOT_CLOSED", "why")),
    "REOPENED": (True, _ISSUE, _FIX, _merge("LEFT_ALONE", "REOPENED_AFTER_MERGE")),
    "LEFT_ALONE": (False, _ISSUE, _FIX, _merge("LEFT_ALONE", "CLOSED_AS_DUPLICATE")),
    "ALREADY_SATISFIED": _closed_as("already-fixed"),
    "DUPLICATE": _closed_as("duplicate"),
    "SUPERSEDED": _closed_as("superseded"),
    "DISPROVED": _closed_as("does-not-exist"),
    "CLOSE_OWED": (True, _ISSUE, {"next_action": "close"}, {}),
    "STANDING_TRACKER": (False, _ISSUE, {"next_action": "leave_standing"}, {}),
    "TRACKER_UNREAD": (True, _ISSUE, {"next_action": "leave_standing", "unread_findings": 2}, {}),
    "AWAITING_PUBLISHER_CLOSE": (False, _ISSUE, {"next_action": "await_publisher"}, {}),
    "HANDED_OFF": (False, _ALL, _HANDOFF, {"handed_off": True}),
    "HANDOFF_OWED": (True, _ALL, _HANDOFF, {}),
    "BLOCKED": (False, _ALL, _NAMED, {}),
    "BLOCKER_UNNAMED": (True, _ALL, {"next_action": "leave_ci"}, {}),
    "UNVERIFIED": (True, _ALL, {"next_action": "leave_open"}, {}),
}


@pytest.mark.parametrize(
    ("state", "kind"), [(state, kind) for state, entry in STATE_TABLE.items() for kind in entry[1]]
)
def test_audit_the_status_follows_from_every_state(
    monkeypatch: pytest.MonkeyPatch, state: str, kind: str
) -> None:
    """Both commands that report a status give the same one, for every state."""
    monkeypatch.syspath_prepend(str(SCRIPTS))
    import converge_action
    import dispositions

    holds, _, fields, done = STATE_TABLE[state]
    row_id = {"issue": "a/b#1", "finding": "a/b#1/7", "unit": "a/b#1/AB-1"}[kind]
    actions = {row_id: done}
    member = {"id": "a/b#1", **fields}
    findings = []
    if kind == "finding":
        findings = [{**member, "id": row_id, "tracker": "a/b#1"}]
        member = {"id": "a/b#1", "next_action": "leave_standing"}
    if kind == "unit":
        member["finding_units"] = [{"unit_id": "AB-1", "next_action": fields["next_action"]}]
        member["next_action"] = "leave_open"
    clusters = [{"id": "c", "members": [member]}]
    rows = [*dispositions.issue_rows(clusters, [member]), *findings]
    (row,) = [row for row in rows if row["id"] == row_id]
    assert dispositions._disposition(row, done) == state
    whole = {"complete": True}
    status = dispositions.run_status(rows, actions, whole, preview=False)
    assert status["complete"] is not holds
    assert (status["status"] == "COMPLETE") is (status["exit_code"] == 0) is not holds
    assert status.get("outstanding", []) == ([row_id] if holds else [])
    given = {"issues": [member], "findings": findings, "inventory": whole}
    assert converge_action.converge_complete(clusters, actions, **given) == status


def test_audit_18_the_second_command_reads_the_same_plan(run: Run) -> None:
    """A verdict without evidence, a commit and a named blocker, through both commands."""
    human = _issue(6, "Where does the key live?", "needs product decision")
    run.ingest(_issue(5), human, _issue(7, body="`src/b.py` fails"))
    records = {
        f"{APP}#5": _record(verdict="duplicate"),
        f"{APP}#6": _record(blocker=BLOCKER),
        f"{APP}#7": _record("src/b.py"),
    }
    done = run.write("a.json", {f"{APP}#7": {"commit": "a" * 40}})
    run.converge(records, "--actions", done, code=2)
    argv = ("--clusters", "plan.json", "--actions", done)
    assert run.ok("converge_action.py", *argv, code=2) == run.read("plan.json")["completeness"]


def test_audit_18_the_second_command_sees_a_partial_inventory(run: Run) -> None:
    run.write("issues.json", {"issues": [], "complete": False, "errors": ["listing refused"]})
    run.converge({}, code=2)
    status = run.ok("converge_action.py", "--clusters", "plan.json", code=2)
    assert status == run.read("plan.json")["completeness"]
    assert status["reason"] == "inventory_incomplete"


# The one closing guard, through both scripts: live fields, reopen event, refusal.
_EVENT = {"event": "reopened", "created_at": "2026-12-21T00:00:00Z"}
REFUSALS = [
    pytest.param({"labels": [{"name": "l9-cto-registry"}]}, [], "STANDING_TRACKER", id="registry"),
    pytest.param(_tracker(5), [], "STANDING_TRACKER", id="nightly"),
    pytest.param({"body": MARKER, "user": {"login": PUBLISHER}}, [], "BOT_MANAGED", id="bot"),
    pytest.param({"pull_request": {}, "state": ""}, [], "ISSUE_UNREADABLE", id="unreadable"),
    pytest.param({"pull_request": {"url": "x"}}, [], "NOT_AN_ISSUE", id="pull-request"),
    pytest.param({"state_reason": "reopened"}, [_EVENT], "REOPENED_AFTER_MERGE", id="reopened"),
    pytest.param({"state_reason": "reopened"}, [], "REOPENED_AFTER_MERGE", id="reopened-when"),
    pytest.param(
        {"state": "closed", "state_reason": "not_planned"}, [], "CLOSED_AS_NOT_PLANNED", id="wont"
    ),
    pytest.param(
        {"state": "closed", "state_reason": "duplicate"}, [], "CLOSED_AS_DUPLICATE", id="duplicate"
    ),
    pytest.param({}, [], "", id="ordinary"),
]


@pytest.mark.parametrize(("live", "events", "code"), REFUSALS)
def test_audit_16_both_closers_refuse_the_same(
    run: Run, live: dict, events: list[dict], code: str
) -> None:
    issue = {**_issue(5), **live}
    routes = {**_merged_routes(5, issue), f"repos/{APP}/issues/5/events": events}
    run.routes(routes)
    (row,) = run.settle("--apply", code=0 if row_ok(code) else 2)["issues"]
    assert (code in row.get("reason", "")) if code != "BOT_MANAGED" else "reason" in row
    settled = run.calls("POST") + run.calls("PATCH")
    run.routes(routes)
    done = run(
        "close_resolved_issue.py",
        *("--issue", f"{APP}#5", "--cluster-id", "c", "--ownership", "CODEBASE"),
        *("--owning-repo", APP, "--change", "x", "--resume", "none", "--reason", "already-fixed"),
        *("--merged-pr", f"https://github.com/{APP}/pull/7"),
        *("--current-code-confirmation", json.dumps(_confirmation(5))),
    )
    if code:
        assert f"BLOCKED: {code}:" in done.stderr
        assert run.calls("POST") + run.calls("PATCH") == settled == []
    else:
        assert done.returncode == 0, done.stderr
        assert row["state"] == "CLOSED"


def row_ok(code: str) -> bool:
    """Refusals post_merge.py reports as an answer, not as a failure."""
    return code in {"", "BOT_MANAGED"} or code.startswith(("REOPENED", "CLOSED_AS"))


def test_audit_no_state_exists_without_a_decision(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.syspath_prepend(str(SCRIPTS))
    import dispositions
    import pack_io

    allowed = pack_io.load_schema("run-receipt")["$defs"]["row"]["properties"]["disposition"]
    assert set(dispositions.STATES) == set(STATE_TABLE) == set(allowed["enum"])


# --- every listing is read past its first page -----------------------------------------


def test_paging_reads_every_issue_and_every_comment(run: Run) -> None:
    issues = [_issue(number) for number in range(1, 104)]
    run.ingest(*issues)
    assert len(run.read("issues.json")["issues"]) == 103
    routes = _merged_routes(5, _issue(5))
    held = [{"body": "noted"}] * 101 + [{"body": "stays open until released"}]
    routes[f"repos/{APP}/issues/5/comments"] = held
    run.routes(routes)
    (row,) = run.settle("--apply", code=2)["issues"]
    assert "done criteria" in row["reason"]


def test_paging_finds_a_breadcrumb_on_the_second_page(run: Run) -> None:
    run.routes({f"repos/{APP}/issues/5/comments": []})
    run.ok("post_issue_comment.py", *COMMENT)
    (post,) = run.calls("POST")
    comments = [{"body": "noted"}] * 101 + [post["body"]]
    run.routes({f"repos/{APP}/issues/5/comments": comments})
    assert run.ok("post_issue_comment.py", *COMMENT)["duplicate"] is True


def test_paging_reads_every_commit_and_every_file_of_a_pull_request(run: Run) -> None:
    routes = _merged_routes(5, _issue(5), text="no issue")
    commits = [{"commit": {"message": "step"}}] * 101 + [{"commit": {"message": "Fixes #5"}}]
    routes[f"repos/{APP}/pulls/7/commits"] = commits
    run.routes(routes)
    assert run.settle()["issues"][0]["state"] == "WOULD_CLOSE"
    names = [{"filename": "src/a.py"}] * 101 + [{"filename": "src/late.py"}]
    routes[f"repos/{APP}/pulls/7/files"] = names
    late = {"path": "src/late.py", "type": "blob", "sha": "9"}
    routes[f"repos/{APP}/git/trees/{TIP}"]["tree"].append(late)
    run.routes(routes)
    (row,) = run.settle(code=2)["issues"]
    assert "FIX_CHANGED_SINCE_MERGE: src/late.py" in row["reason"]


def test_paging_finds_an_open_pull_request_on_the_second_page(run: Run) -> None:
    pulls = [_pull(number, "unrelated") for number in range(100, 201)] + [_pull(7, "Fixes #5")]
    run.routes({f"repos/{APP}/pulls": pulls, f"repos/{APP}/issues/5": _issue(5)})
    landing = run.ok("pr_landing.py", "--issue", f"{APP}#5")
    assert (landing["action"], landing["pr"]) == ("push_existing", 7)


# --- 14: memory is tried once ------------------------------------------------------


def test_finding_14_a_dead_memory_connector_is_recorded_once(run: Run) -> None:
    run.ingest(_registry())
    error = "502 SdkHttpError Authorization: Bearer abc123"
    receipt = run.converge({}, "--memory-error", error)
    assert receipt["memory"].startswith("UNKNOWN 502 SdkHttpError")
    assert "abc123" not in json.dumps(receipt)
    assert receipt["status"] == "COMPLETE"
    assert run.read("plan.json")["memory"][0]["closeout"] == "unknown"


# --- 15: friction is recorded when it happens ----------------------------------------


def test_finding_15_friction_is_appended_and_collected(run: Run) -> None:
    run.ok("converge_run.py", "--friction", "ingest | no run dir | used scratch | a.py:1 | b")
    run.ok("converge_run.py", "--friction", "landing|inline JSON|passed inline|pr_landing.py:173")
    run.ingest(_registry())
    noted = run.converge({})["friction"]
    assert [row["step"] for row in noted] == ["ingest", "landing"]
    assert noted[0]["evidence"] == "a.py:1 | b"
    done = run("converge_run.py", "--friction", "only|three|parts")
    assert "BLOCKED: INVALID_FRICTION:" in done.stderr
