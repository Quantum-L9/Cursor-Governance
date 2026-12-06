"""CWD-1: generated-data publication must not depend on the process working directory.

`run_campaign.publish_task_outcome` loads the canonical generated-data ingress through
`OutcomePublisher._load_ingress`. That import chain
(`ingest.py` -> `receipts.py` -> `environment.agents.runtime_paths`) must resolve from the
file's own location. It must not resolve merely because the caller's working directory
happens to be the repository root (pytest and ``python -m`` put the cwd on ``sys.path``).

The check runs in a fresh interpreter whose cwd is a temporary directory and whose
``sys.path`` holds only what run_campaign itself adds (the Program Execution root). So
it gives the same verdict whichever directory pytest was started from.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

PE_ROOT = Path(__file__).resolve().parents[2]
REPO_ROOT = PE_ROOT.parents[1]
PUBLISHER = PE_ROOT / "integrations/subagent-generated-data/outcome_publisher.py"

_PROBE = r"""
import importlib.util, json, sys
pe_root, repo_root, publisher_path, database = sys.argv[1:5]
# run_campaign appends the Program Execution root (run_campaign.py, the pec binding);
# nothing else from the repository is on sys.path here.
sys.path.append(pe_root)
spec = importlib.util.spec_from_file_location("cwd1_outcome_publisher", publisher_path)
module = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = module
spec.loader.exec_module(module)
try:
    module.OutcomePublisher(repo_root, database)._load_ingress()
except Exception as exc:  # report, never raise: the parent asserts on the record
    print(json.dumps({"ok": False, "error": f"{type(exc).__name__}: {exc}"}))
else:
    receipts = sys.modules["generated_data_ingress_receipts"]
    ingest = sys.modules["pe_generated_data_ingest"]
    record = {"ok": True, "receipts_repo": str(receipts._REPO)}
    record["ingest_repo"] = str(ingest._REPO)
    print(json.dumps(record))
"""


def _probe_from(cwd: Path) -> dict[str, object]:
    env = {k: v for k, v in os.environ.items() if k not in {"PYTHONPATH", "PYTHONSTARTUP"}}
    with tempfile.TemporaryDirectory() as raw:
        completed = subprocess.run(  # noqa: S603 - fixed argv, no shell
            [
                sys.executable,
                "-c",
                _PROBE,
                str(PE_ROOT),
                str(REPO_ROOT),
                str(PUBLISHER),
                str(Path(raw) / "generated-data.sqlite3"),
            ],
            cwd=cwd,
            env=env,
            capture_output=True,
            text=True,
            check=False,
            timeout=120,
        )
    assert completed.returncode == 0, completed.stderr
    return json.loads(completed.stdout.strip().splitlines()[-1])


def test_ingress_loads_with_cwd_outside_the_repository() -> None:
    with tempfile.TemporaryDirectory() as outside:
        record = _probe_from(Path(outside))
    assert record.get("ok") is True, record


def test_ingress_loads_with_cwd_in_the_tests_directory() -> None:
    record = _probe_from(Path(__file__).resolve().parent)
    assert record.get("ok") is True, record


def test_receipts_and_ingest_resolve_the_same_repository_root() -> None:
    """One expectation for both ingress modules: each puts the repository root on sys.path."""
    with tempfile.TemporaryDirectory() as outside:
        record = _probe_from(Path(outside))
    assert record.get("ok") is True, record
    assert record["receipts_repo"] == record["ingest_repo"] == str(REPO_ROOT), record
