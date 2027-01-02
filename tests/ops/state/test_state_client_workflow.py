"""When state-client-install.yml runs its proof, and what it says when a download fails.

The shell that decides is taken from the workflow and run here, with made-up answers from
``gh`` and a ``sleep`` that only records.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[3]
WORKFLOW = ROOT / ".github" / "workflows" / "state-client-install.yml"
TEXT = WORKFLOW.read_text(encoding="utf-8")
DOCUMENT: dict[Any, Any] = yaml.safe_load(TEXT)
DECIDE, PROOF = DOCUMENT["jobs"]["decide"], DOCUMENT["jobs"]["proof"]
TAG, ASSET = "v9.9.9", "l9_state-9.9.9-py3-none-any.whl"
REPOSITORY = "Quantum-L9/l9-state"
CONTENT = "made-up wheel"
TOKEN, BODY, HEADER = "made-up-credential", "made-up-body", "made-up-request-id"

pytestmark = pytest.mark.skipif(shutil.which("jq") is None, reason="the workflow's shell needs jq")

#: First argument pair -> answer. Each call is logged; ``download`` fails as often as told.
GH = f"""#!/usr/bin/env bash
echo "$*" >> "${{FAKE}}/calls"
if [ "$1 $2" = "release download" ]; then
  failures="$(cat "${{FAKE}}/failures")"
  if [ "${{failures}}" -gt 0 ]; then
    echo $((failures - 1)) > "${{FAKE}}/failures"
    echo "release not found {BODY}" >&2
    exit 1
  fi
  while [ "$1" != "--dir" ]; do shift; done
  printf '%s' "{CONTENT}" > "$2/{ASSET}"
  exit 0
fi
cat "${{FAKE}}/answer"
echo "gh: {BODY}" >&2
exit 1
"""


def _step(job: dict[str, Any], identifier: str) -> dict[str, Any]:
    (step,) = [step for step in job["steps"] if step.get("id") == identifier]
    return step


# --- does the proof run? -------------------------------------------------------------


def _decide(tmp_path: Path, actor: str, event: str, has_token: str) -> tuple[str, str]:
    """(the output, the summary) of the deciding step."""
    step = _step(DECIDE, "credential")
    assert set(step["env"]) == {"HAS_GH_TOKEN", "ACTOR", "EVENT_NAME"}
    output, summary = tmp_path / "output", tmp_path / "summary"
    output.touch()
    summary.touch()
    environment = {
        "PATH": os.environ["PATH"],
        "HAS_GH_TOKEN": has_token,
        "ACTOR": actor,
        "EVENT_NAME": event,
        "GITHUB_OUTPUT": str(output),
        "GITHUB_STEP_SUMMARY": str(summary),
    }
    subprocess.run(["bash", "-e", "-c", step["run"]], env=environment, check=True)
    return output.read_text(encoding="utf-8").strip(), summary.read_text(encoding="utf-8").strip()


def test_a_dependabot_pull_request_without_the_credential_is_not_run(tmp_path: Path) -> None:
    output, summary = _decide(tmp_path, "dependabot[bot]", "pull_request", "false")
    assert output == "proof=not_run"
    assert len(summary.splitlines()) == 1 and summary.count(". ") == 0
    for said in ("was not run", "Dependabot", "GH_TOKEN", "proves nothing"):
        assert said in summary


@pytest.mark.parametrize(
    ("actor", "event", "has_token"),
    [
        ("dependabot[bot]", "pull_request", "true"),
        ("dependabot[bot]", "push", "false"),
        ("dependabot[bot]", "workflow_dispatch", "false"),
        ("someone", "pull_request", "false"),
        ("someone", "pull_request", "true"),
        ("dependabot", "pull_request", "false"),
        # Only a stated absence is a reason not to run.
        ("dependabot[bot]", "pull_request", ""),
    ],
)
def test_every_other_run_reaches_the_proof_job(
    tmp_path: Path, actor: str, event: str, has_token: str
) -> None:
    assert _decide(tmp_path, actor, event, has_token) == ("proof=run", "")


def test_only_that_one_answer_skips_the_proof_job() -> None:
    assert DECIDE["outputs"] == {"proof": "${{ steps.credential.outputs.proof }}"}
    assert PROOF["needs"] == "decide"
    # A failed or silent decision is not 'not_run', so the proof job runs and judges itself.
    assert PROOF["if"] == "${{ !cancelled() && needs.decide.outputs.proof != 'not_run' }}"
    assert PROOF["name"] == "State client and Gate SDK install"


@pytest.mark.parametrize(("has_token", "code"), [("false", 1), ("true", 0)])
def test_the_proof_job_fails_without_the_credential(has_token: str, code: int) -> None:
    named = [s for s in PROOF["steps"] if s.get("name") == "Require the private-read credential"]
    (step,) = named
    assert "if" not in step and "continue-on-error" not in step
    done = subprocess.run(
        ["bash", "-c", step["run"]],
        env={"PATH": os.environ["PATH"], "HAS_GH_TOKEN": has_token, "ACTOR": "someone"},
        capture_output=True,
        text=True,
    )
    assert done.returncode == code
    assert ("::error::NOT_RUN: GH_TOKEN is not available" in done.stdout) is bool(code)


def test_no_credential_reaches_foreign_code_and_no_permission_is_wider() -> None:
    assert set(DOCUMENT[True]) == {"pull_request", "workflow_call", "workflow_dispatch"}
    assert DOCUMENT["permissions"] == PROOF["permissions"] == {"contents": "read"}
    assert DECIDE["permissions"] == {}
    # The deciding job learns whether the secret is there, never its value, and runs no
    # file of the revision.
    assert [set(step) for step in DECIDE["steps"]] == [{"name", "id", "env", "run"}]
    boolean = "${{ secrets.GH_TOKEN != '' && 'true' || 'false' }}"
    assert _step(DECIDE, "credential")["env"]["HAS_GH_TOKEN"] == boolean
    assert str(DECIDE).count("secrets.") == 1
    named = {word.split(".")[1].split()[0] for word in TEXT.split("${{ ") if "secrets." in word[:8]}
    assert named == {"GH_TOKEN"}


# --- which Gate SDK the proof installs ------------------------------------------------

SDK_CONTENT = "made-up sdk"
SDK_SHA = hashlib.sha256(SDK_CONTENT.encode()).hexdigest()
PYPI = "https://pypi.org/simple"
FILES = "https://files.pythonhosted.org/packages/aa/bb"


def _lock(
    version: str = "7.8.9",
    source: str = f'registry = "{PYPI}"',
    digest: str = f"sha256:{SDK_SHA}",
    files: str = FILES,
) -> str:
    return (
        f'[[package]]\nname = "constellation-node-sdk"\nversion = "{version}"\n'
        f"source = {{ {source} }}\nwheels = [\n"
        f'    {{ url = "{files}/constellation_node_sdk-7.8.9-py3-none-any.whl", '
        f'hash = "{digest}" }},\n'
        "]\n"
    )


def _gate(tmp_path: Path, lock: str, served: str = SDK_CONTENT) -> tuple[int, str, str, str]:
    """(exit code, what it said, its outputs, the address it asked) of the Gate SDK step."""
    step = _step(PROOF, "gate")
    assert step["env"] == {"LOCK": "state-src/uv.lock"}
    fake = tmp_path / "fake"
    fake.mkdir()
    curl = 'echo "${@: -1}" > "${FAKE}/asked"\nwhile [ "$1" != "-o" ]; do shift; done\n'
    (fake / "curl").write_text(
        f"#!/usr/bin/env bash\n{curl}printf '%s' '{served}' > \"$2\"\n", encoding="utf-8"
    )
    (fake / "curl").chmod(0o755)
    (fake / "python").symlink_to(sys.executable)
    (tmp_path / "uv.lock").write_text(lock, encoding="utf-8")
    output = tmp_path / "output"
    done = subprocess.run(
        ["bash", "-e", "-c", step["run"]],
        env={
            "PATH": f"{fake}:{os.environ['PATH']}",
            "FAKE": str(fake),
            "LOCK": str(tmp_path / "uv.lock"),
            "RUNNER_TEMP": str(tmp_path),
            "GITHUB_OUTPUT": str(output),
        },
        capture_output=True,
        text=True,
    )
    asked = fake / "asked"
    return (
        done.returncode,
        done.stdout + done.stderr,
        output.read_text(encoding="utf-8") if output.exists() else "",
        asked.read_text(encoding="utf-8").strip() if asked.exists() else "",
    )


def test_the_gate_sdk_is_the_wheel_the_state_lock_names(tmp_path: Path) -> None:
    code, said, output, asked = _gate(tmp_path, _lock())
    name = "constellation_node_sdk-7.8.9-py3-none-any.whl"
    assert (code, asked) == (0, f"{FILES}/{name}"), said
    assert dict(line.split("=", 1) for line in output.splitlines()) == {
        "wheelhouse": f"{tmp_path}/state-wheelhouse",
        "path": f"{tmp_path}/state-wheelhouse/{name}",
        "wheel": name,
        "sha256": SDK_SHA,
    }


def test_other_bytes_than_the_locked_ones_are_refused(tmp_path: Path) -> None:
    code, said, output, _ = _gate(tmp_path, _lock(), served="other bytes")
    assert (code, output) == (1, "") and f"is not the locked {SDK_SHA}" in said


@pytest.mark.parametrize(
    ("lock", "reason"),
    [
        ('[[package]]\nname = "other"\nversion = "1"\n', "0 constellation-node-sdk entries"),
        (_lock() + _lock(), "2 constellation-node-sdk entries"),
        (_lock(source='git = "https://example.invalid/sdk.git?rev=v1"'), "not PyPI"),
        (_lock(source='registry = "https://example.invalid/simple"'), "not PyPI"),
        (_lock(files="https://example.invalid/packages"), "names 0 digest-bound"),
        (_lock(digest=""), "names 0 digest-bound"),
        (_lock(version="7.9.0"), "names 0 digest-bound"),
    ],
)
def test_a_lock_without_one_exact_pypi_wheel_is_refused(
    tmp_path: Path, lock: str, reason: str
) -> None:
    code, said, output, asked = _gate(tmp_path, lock)
    assert (code, output, asked) == (1, "", "")
    assert "::error::" in said and reason in said


def test_the_lock_is_read_only_from_the_verified_commit() -> None:
    names = [step.get("name") for step in PROOF["steps"]]
    verified = names.index("Refuse a checkout that is not the bound commit")
    assert verified < PROOF["steps"].index(_step(PROOF, "gate"))
    (proof,) = [step for step in PROOF["steps"] if "pytest" in step.get("run", "")]
    assert proof["env"]["L9_STATE_CLIENT_LOCK"] == _step(PROOF, "gate")["env"]["LOCK"]
    assert proof["env"]["L9_STATE_CLIENT_REQUIRED"] == "1"


# --- what a failed download says ------------------------------------------------------


def _answer(status: str, remaining: str | None, reset: int | str | None) -> str:
    lines = [f"HTTP/2.0 {status}", f"X-Github-Request-Id: {HEADER}"]
    if remaining is not None:
        lines.append(f"X-Ratelimit-Remaining: {remaining}")
    if reset is not None:
        lines.append(f"X-Ratelimit-Reset: {reset}")
    body = f'{{"message": "{BODY}"}}\nX-Ratelimit-Remaining: 77\n'
    return "\r\n".join(lines) + "\r\n\r\n" + body


class Fetch:
    """One run of the step that fetches the State wheel."""

    def __init__(self, tmp_path: Path, failures: int, answer: str) -> None:
        fake, wheelhouse = tmp_path / "fake", tmp_path / "wheelhouse"
        fake.mkdir()
        wheelhouse.mkdir()
        (fake / "gh").write_text(GH, encoding="utf-8")
        (fake / "sleep").write_text('#!/bin/sh\necho "$1" >> "${FAKE}/slept"\n', encoding="utf-8")
        for name in ("gh", "sleep"):
            (fake / name).chmod(0o755)
        (fake / "failures").write_text(str(failures), encoding="utf-8")
        (fake / "answer").write_bytes(answer.encode())
        binding = tmp_path / "binding.json"
        state = {
            "repository": REPOSITORY,
            "wheel_sha256": hashlib.sha256(CONTENT.encode()).hexdigest(),
            "release": {"tag": TAG, "asset": ASSET},
        }
        binding.write_text(json.dumps({"state": state}), encoding="utf-8")
        output = tmp_path / "output"
        environment = {
            "PATH": f"{fake}:{os.environ['PATH']}",
            "FAKE": str(fake),
            "WHEELHOUSE": str(wheelhouse),
            "GH_TOKEN": TOKEN,
            "BINDING": str(binding),
            "GITHUB_OUTPUT": str(output),
        }
        script = _step(PROOF, "wheel")["run"]
        done = subprocess.run(
            ["bash", "-e", "-c", script], env=environment, capture_output=True, text=True
        )
        self.code, self.said = done.returncode, done.stdout + done.stderr
        calls = (fake / "calls").read_text(encoding="utf-8").splitlines()
        self.downloads = sum(call.startswith("release download") for call in calls)
        self.lookups = [call for call in calls if not call.startswith("release download")]
        slept = fake / "slept"
        self.slept = [int(s) for s in slept.read_text().split()] if slept.exists() else []
        self.output = output.read_text(encoding="utf-8") if output.exists() else ""
        for private in (TOKEN, BODY, HEADER):
            assert private not in self.said


def _utc(moment: int) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(moment))


def test_a_download_that_works_asks_nothing_else(tmp_path: Path) -> None:
    fetch = Fetch(tmp_path, 0, "")
    assert (fetch.code, fetch.downloads, fetch.lookups, fetch.slept) == (0, 1, [], [])
    assert f"path={tmp_path}/wheelhouse/{ASSET}" in fetch.output


@pytest.mark.parametrize("status", ["403 Forbidden", "429 Too Many Requests"])
def test_a_used_up_limit_with_a_near_reset_is_waited_for_once(tmp_path: Path, status: str) -> None:
    reset = int(time.time()) + 120
    fetch = Fetch(tmp_path, 1, _answer(status, "0", reset))
    assert (fetch.code, fetch.downloads) == (0, 2), fetch.said
    (waited,) = fetch.slept
    assert 60 < waited <= 130
    assert f"HTTP {status[:3]}" in fetch.said and _utc(reset) in fetch.said
    assert "request limit is used up" in fetch.said
    (lookup,) = fetch.lookups
    assert f"repos/{REPOSITORY}/releases/tags/{TAG}" in lookup


def test_there_is_no_second_wait(tmp_path: Path) -> None:
    reset = int(time.time()) + 120
    fetch = Fetch(tmp_path, 9, _answer("403 Forbidden", "0", reset))
    assert (fetch.code, fetch.downloads, len(fetch.slept)) == (1, 2, 1)
    assert "::error::" in fetch.said and "request limit is used up" in fetch.said


def test_a_used_up_limit_with_a_far_reset_fails_at_once(tmp_path: Path) -> None:
    reset = int(time.time()) + 1800
    fetch = Fetch(tmp_path, 1, _answer("403 Forbidden", "0", reset))
    assert (fetch.code, fetch.downloads, fetch.slept) == (1, 1, [])
    assert "::error::" in fetch.said and "request limit is used up" in fetch.said
    assert "HTTP 403" in fetch.said and _utc(reset) in fetch.said
    assert "absent" not in fetch.said


def test_an_absent_release_is_named_absent(tmp_path: Path) -> None:
    reset = int(time.time()) + 60
    fetch = Fetch(tmp_path, 1, _answer("404 Not Found", "4321", reset))
    assert (fetch.code, fetch.downloads, fetch.slept) == (1, 1, [])
    for said in ("::error::", "HTTP 404", "absent", TAG, REPOSITORY, "4321", _utc(reset)):
        assert said in fetch.said
    assert "used up" not in fetch.said


@pytest.mark.parametrize(
    ("status", "remaining"),
    [
        ("200 OK", "12"),
        ("401 Unauthorized", "12"),
        ("403 Forbidden", "12"),
        ("500 Internal Server Error", "0"),
    ],
)
def test_any_other_status_is_printed_as_it_is(tmp_path: Path, status: str, remaining: str) -> None:
    reset = int(time.time()) + 60
    fetch = Fetch(tmp_path, 1, _answer(status, remaining, reset))
    assert (fetch.code, fetch.downloads, fetch.slept) == (1, 1, [])
    for said in ("::error::", f"HTTP {status[:3]}", f"{remaining} requests left", _utc(reset)):
        assert said in fetch.said
    assert "absent" not in fetch.said and "used up" not in fetch.said


@pytest.mark.parametrize(
    "answer", ["", _answer("403 Forbidden", None, None), _answer("403 Forbidden", "0", "soon")]
)
def test_an_answer_without_usable_numbers_fails_at_once(tmp_path: Path, answer: str) -> None:
    fetch = Fetch(tmp_path, 1, answer)
    assert (fetch.code, fetch.downloads, fetch.slept) == (1, 1, [])
    assert "::error::" in fetch.said and "unknown" in fetch.said
    assert "77" not in fetch.said, "read from the body"
