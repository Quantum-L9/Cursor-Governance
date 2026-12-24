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
MARKER = f"<!-- l9-remediation-item/v1 kind=run key={KEY} -->"
WORKFLOW = ".github/workflows/feedback.yml"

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
if isinstance(answer, list) and "page=" in path and "page=1" not in path.split("&")[-1]:
    answer = []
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
        answer: dict = json.loads(done.stdout.strip().splitlines()[-1])
        return answer

    def write(self, name: str, payload: object) -> str:
        (self.dir / name).write_text(json.dumps(payload), encoding="utf-8")
        return name

    def read(self, name: str) -> dict:
        loaded: dict = json.loads((self.dir / name).read_text(encoding="utf-8"))
        return loaded

    def ingest(self, *issues: dict, code: int = 0) -> dict:
        self.routes({f"repos/{APP}/issues": list(issues), **self.comments(*issues)})
        return self.ok("issue_ingest.py", "--repo", APP, "--output", "issues.json", code=code)

    @staticmethod
    def comments(*issues: dict) -> dict[str, Any]:
        return {f"repos/{APP}/issues/{row['number']}/comments": [] for row in issues}

    def converge(self, records: dict, *args: str, code: int = 0) -> dict:
        given = self.write("verification.json", records)
        argv = ["--issues", "issues.json", "--verification", given, "--output", "plan.json"]
        self.ok("converge_run.py", *argv, *args, code=code)
        return self.read("plan.receipt.json")


@pytest.fixture
def run(tmp_path: Path) -> Run:
    return Run(tmp_path)


def _issue(number: int, title: str = "Defect", body: str = "`src/a.py` fails") -> dict:
    return {"number": number, "title": title, "body": body, "labels": [], "state": "open"}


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


def _by_id(rows: list[dict]) -> dict[str, dict]:
    return {row["id"]: row for row in rows}


# --- 1: workflow and CI-pipeline issues have a route ----------------------------


def test_finding_01_a_workflow_mention_is_never_drained_unverified(run: Run) -> None:
    """Shaped like l9-semantic-compiler-engine#242: it only names a workflow."""
    run.ingest(_issue(242, "CI run failure", f"- Workflow: `{WORKFLOW}`\n\n{MARKER}\n"))
    receipt = run.converge({}, code=2)
    assert receipt["status"] == "INCOMPLETE_CONVERGE"
    assert receipt["dispositions"][0]["disposition"] == "UNVERIFIED"


def test_finding_01_a_source_cause_behind_a_ci_failure_is_patched(run: Run) -> None:
    run.ingest(_issue(242, "CI run failure", f"- Workflow: `{WORKFLOW}`\n\n{MARKER}\n"))
    run.converge({f"{APP}#242": _record("src/rules.py")}, code=2)
    member = run.read("plan.json")["clusters"][0]["members"][0]
    assert (member["ownership"], member["next_action"]) == ("CODEBASE", "patch")


def _handoff(run: Run, **live: object) -> tuple[dict, dict]:
    """Verify #110's workflow finding and hand it over. Returns records and GitHub routes."""
    run.ingest(_tracker())
    records = {
        f"{APP}#110/11": _record(WORKFLOW),
        f"{APP}#110/118": _record("src/rules.py", "already-fixed", qualifying_evidence=True),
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
    assert order["publish"].endswith("make pr")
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
    assert item["issue_reference"] == f"Fixes {APP}#5"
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
    run.ingest(_tracker())
    receipt = run.converge({})
    (tracker,) = receipt["dispositions"]
    assert tracker["disposition"] == "STANDING_TRACKER"
    rows = _by_id(receipt["findings"])
    assert set(rows) == {f"{APP}#110/118", f"{APP}#110/11"}, "advisory findings are not counted"
    assert {row["disposition"] for row in rows.values()} == {"UNVERIFIED"}
    assert rows[f"{APP}#110/118"]["rule"] == "py/bad-tag-filter"


def test_finding_02_a_verified_source_finding_is_owed_a_fix(run: Run) -> None:
    run.ingest(_tracker())
    records = {f"{APP}#110/118": _record("src/rules.py")}
    receipt = run.converge(records, code=2)
    assert _by_id(receipt["findings"])[f"{APP}#110/118"]["disposition"] == "FIX_OWED"
    landed = run.write("actions.json", {f"{APP}#110/118": {"landed_pr": f"{APP}#7"}})
    receipt = run.converge(records, "--actions", landed)
    assert _by_id(receipt["findings"])[f"{APP}#110/118"]["disposition"] == "FIX_PUBLISHED"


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
    texts = [PACK / "SKILL.md", *(PACK / "references").glob("*.md")]
    for path in texts:
        text = " ".join(path.read_text(encoding="utf-8").split()).lower()
        for phrase in ("resume after the letter", "then resume", "resume after the answer"):
            assert phrase not in text, (path.name, phrase)


# --- 4: bot-managed issues ------------------------------------------------------


@pytest.mark.parametrize(
    ("body", "managed"),
    [
        (f"text\n\n{MARKER}\n", True),
        (f"{MARKER}\r\ntext", True),
        (MARKER.replace("kind=run", "kind=security"), True),
        (f"The marker `{MARKER}` is doubled.", False),
        (f"> {MARKER}", False),
        (f"```\n{MARKER}\n```", False),
        (MARKER.replace(KEY, KEY[:-1]), False),
        (MARKER.replace("kind=run", "kind=other"), False),
    ],
    ids=["last-line", "crlf", "security", "inline", "quoted", "fenced", "short-key", "kind"],
)
def test_finding_04_the_marker_is_recognised_at_ingest(run: Run, body: str, managed: bool) -> None:
    run.ingest(_issue(9, body=body))
    assert bool(run.read("issues.json")["issues"][0].get("bot_managed")) is managed


def test_finding_04_a_bot_managed_issue_is_never_closed_by_hand(run: Run) -> None:
    issue = _issue(9, body=f"`src/a.py`\n\n{MARKER}")
    run.ingest(issue)
    fixed = _record(verdict="already-fixed", qualifying_evidence=True, current_code_confirmed=True)
    receipt = run.converge({f"{APP}#9": fixed})
    assert receipt["dispositions"][0]["disposition"] == "AWAITING_PUBLISHER_CLOSE"
    run.routes(_merged_routes(9, issue))
    done = run(
        "close_resolved_issue.py",
        *("--issue", f"{APP}#9", "--cluster-id", "c", "--ownership", "CODEBASE"),
        *("--owning-repo", APP, "--change", "x", "--resume", "none"),
        *("--merged-pr", f"https://github.com/{APP}/pull/7"),
        *("--current-code-confirmation", json.dumps(_confirmation(9))),
    )
    assert done.returncode != 0
    assert "BOT_MANAGED" in done.stderr
    assert run.calls("PATCH") == run.calls("POST") == []


def test_finding_04_its_pull_request_references_and_does_not_close_it(run: Run) -> None:
    run.routes({f"repos/{APP}/pulls": [], f"repos/{APP}/issues/9": _issue(9, body=MARKER)})
    landing = run.ok("pr_landing.py", "--issue", f"{APP}#9")
    assert landing["issue_reference"] == f"Refs {APP}#9"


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
    issue = _tracker() if not suffix else _issue(9)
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
    assert (landing["action"], landing["pr"], landing["head"]) == ("push_existing", 7, "fix/x")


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
        return str(run.ok("pr_landing.py", *offline)["publish"])

    run.env["L9_SESSION_ROLE_DIR"] = str(run.home / "roles")
    assert publish() == "PR_REMEDIATE=0 make pr"
    assert run(SESSION_ROLE, "register-child", "--cto-session", "session_cto").returncode == 0
    assert publish() == "PR_REMEDIATE=1 make pr"
    (record,) = (run.home / "roles").glob("*.json")
    record.write_text("{", encoding="utf-8")
    assert publish() == "PR_REMEDIATE=1 make pr", "an unreadable role is no ordinary session"


# --- 9: every input shape has a schema and a template ----------------------------


def test_finding_09_actions_have_a_template_and_a_schema(run: Run) -> None:
    run.ingest(_issue(5))
    records = {f"{APP}#5": _record()}
    run.converge(records, code=2)
    argv = ("--issues", "issues.json", "--verification", "verification.json")
    made = run.ok("converge_run.py", *argv, "--template", "actions")
    actions = json.loads(Path(made["output"]).read_text())
    (cluster,) = actions
    run.converge(records, "--actions", made["output"], code=2)
    actions[cluster]["landed_pr"] = f"https://github.com/{APP}/pull/7"
    assert run.converge(records, "--actions", run.write("a.json", actions))["status"] == "COMPLETE"
    bad = run.write("bad.json", {cluster: {"landed": "typo"}})
    done = run("converge_run.py", *argv, "--actions", bad)
    assert "BLOCKED: INVALID_ACTIONS:" in done.stderr


def test_finding_09_corrective_prs_have_a_template_and_a_schema(run: Run) -> None:
    run.ingest(_issue(5))
    run.routes({f"repos/{APP}/pulls/7": _pull(7, "Fixes #5")})
    argv = ("--intent", "converge", "--issues", "issues.json")
    made = run.ok("open_issues_gate.py", *argv, "--template", "corrective-prs", "--pr", f"{APP}#7")
    (row,) = json.loads(Path(made["output"]).read_text())
    assert (row["number"], row["state"], row["head_sha"]) == (7, "OPEN", HEAD)
    bad = run.write("bad.json", [{"pr": 7}])
    gate = run.ok("open_issues_gate.py", *argv, "--corrective-prs", bad, code=2)
    assert "INVALID_CORRECTIVE_PRS" in gate["reason"]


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
    run.ingest(_issue(5), _tracker())
    run.converge({f"{APP}#5": _record()}, code=2)
    run.routes({f"repos/{APP}/pulls/7": _pull(7, "Fixes #5")})
    argv = ("--intent", "converge", "--issues", name)
    gate = run.ok("open_issues_gate.py", *argv, "--pr", f"{APP}#7")
    assert gate["reason"] == "corrective_prs_awaiting_landing"
    (item,) = json.loads(Path(gate["handoff"]).read_text())["items"]
    assert (item["pr"], item["head_sha"], item["issues"]) == (7, HEAD, [f"{APP}#5"])


def test_finding_12_an_uncovered_unverified_issue_still_blocks(run: Run) -> None:
    run.ingest(_issue(5), _issue(6))
    run.routes({f"repos/{APP}/pulls/7": _pull(7, "Fixes #5")})
    argv = ("--intent", "converge", "--issues", "issues.json")
    gate = run.ok("open_issues_gate.py", *argv, "--pr", f"{APP}#7", code=2)
    assert gate["chain"] is False


# --- 13: published is not merged, and the merge is followed up ---------------------


def _confirmation(number: int) -> dict:
    return {
        "issue": f"{APP}#{number}",
        "default_branch_sha": TIP,
        "inspected_paths": ["src/a.py"],
        "defect_gone": True,
        "observed": {"read": "src/a.py"},
    }


def _merged_routes(number: int, issue: dict, *, tip_blob: str = "1") -> dict[str, Any]:
    def tree(blob: str) -> dict:
        return {"truncated": False, "tree": [{"path": "src/a.py", "type": "blob", "sha": blob}]}

    pull = _pull(7, f"Fixes #{number}", state="closed", merged_at="x", merge_commit_sha=MERGE)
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


def test_finding_13_a_published_fix_is_not_fixed(run: Run) -> None:
    run.ingest(_issue(5))
    records = {f"{APP}#5": _record()}
    run.converge(records, code=2)
    cluster = run.read("plan.json")["clusters"][0]["id"]
    landed = {"landed_pr": f"{APP}#7"}
    receipt = run.converge(records, "--actions", run.write("a.json", {cluster: landed}))
    assert receipt["dispositions"][0]["disposition"] == "FIX_PUBLISHED"
    landed["merged_pr"] = f"{APP}#7"
    receipt = run.converge(records, "--actions", run.write("a.json", {cluster: landed}))
    assert receipt["dispositions"][0]["disposition"] == "FIXED"


def test_finding_13_post_merge_confirms_then_closes(run: Run) -> None:
    run.routes(_merged_routes(5, _issue(5)))
    preview = run.ok("post_merge.py", *POST_MERGE)
    assert preview["issues"][0]["state"] == "WOULD_CLOSE"
    assert run.calls("POST") == run.calls("PATCH") == []
    (row,) = run.ok("post_merge.py", *POST_MERGE, "--apply")["issues"]
    assert (row["state"], row["tip"]) == ("CLOSED", TIP)
    body = run.calls("POST")[0]["body"]["body"]
    assert TIP in body
    assert "src/a.py" in body
    assert run.calls("PATCH")[0]["body"]["state"] == "closed"


def test_finding_13_an_issue_the_merge_closed_still_gets_its_evidence(run: Run) -> None:
    run.routes(_merged_routes(5, {**_issue(5), "state": "closed"}))
    (row,) = run.ok("post_merge.py", *POST_MERGE, "--apply")["issues"]
    assert row["state"] == "CLOSED_AT_MERGE"
    assert len(run.calls("POST")) == 1
    assert run.calls("PATCH") == []


@pytest.mark.parametrize(
    ("issue", "blob", "state", "reason"),
    [
        (_issue(5), "2", "NOT_CLOSED", "FIX_CHANGED_SINCE_MERGE"),
        (_issue(5, body="stays open until released"), "1", "NOT_CLOSED", "done criteria"),
        (_issue(5, body=MARKER), "1", "AWAITING_PUBLISHER_CLOSE", ""),
    ],
    ids=["changed-since", "held", "bot-managed"],
)
def test_finding_13_an_unconfirmed_issue_stays_open(
    run: Run, issue: dict, blob: str, state: str, reason: str
) -> None:
    run.routes(_merged_routes(5, issue, tip_blob=blob))
    code = 2 if state == "NOT_CLOSED" else 0
    (row,) = run.ok("post_merge.py", *POST_MERGE, "--apply", code=code)["issues"]
    assert row["state"] == state
    assert reason in row.get("reason", "")
    assert run.calls("POST") == run.calls("PATCH") == []


def test_finding_13_a_merge_outside_the_default_branch_confirms_nothing(run: Run) -> None:
    routes = _merged_routes(5, _issue(5))
    routes[f"repos/{APP}/compare/{MERGE}...{TIP}"] = {"status": "diverged"}
    run.routes(routes)
    (row,) = run.ok("post_merge.py", *POST_MERGE, "--apply", code=2)["issues"]
    assert "MERGE_NOT_ON_DEFAULT_BRANCH" in row["reason"]
    assert run.calls("PATCH") == []


def test_finding_13_an_unmerged_pull_request_settles_nothing(run: Run) -> None:
    run.routes({**_merged_routes(5, _issue(5)), f"repos/{APP}/pulls/7": _pull(7, "Fixes #5")})
    done = run("post_merge.py", *POST_MERGE, "--apply")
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
    run.converge({})
    run.routes({f"repos/{APP}/pulls/7": _pull(7, reference)})
    argv = ("--intent", "converge", "--issues", "plan.json", "--pr", f"{APP}#7")
    gate = run.ok("open_issues_gate.py", *argv)
    if reference.startswith("Refs"):
        (item,) = json.loads(Path(gate["handoff"]).read_text())["items"]
        assert item["issues"] == [f"{APP}#110"]
    else:
        assert gate["handoff_refused"] == {"NAMES_NO_ISSUE": [f"{APP}#7"]}


# --- 14: memory is tried once ------------------------------------------------------


def test_finding_14_a_dead_memory_connector_is_recorded_once(run: Run) -> None:
    run.ingest(_tracker())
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
    run.ingest(_tracker())
    noted = run.converge({})["friction"]
    assert [row["step"] for row in noted] == ["ingest", "landing"]
    assert noted[0]["evidence"] == "a.py:1 | b"
    done = run("converge_run.py", "--friction", "only|three|parts")
    assert "BLOCKED: INVALID_FRICTION:" in done.stderr
