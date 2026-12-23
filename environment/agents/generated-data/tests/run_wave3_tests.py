from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

TEST_FILE = Path(__file__).resolve()
BASE = TEST_FILE.parents[1]

#: (directory, discover pattern) pairs this runner executes. Root pytest ignores
#: this whole tree, so a test file no entry names runs nowhere: Core's nightly
#: receipt counted 38 such tests as undeclared missing (run 51031810112). The
#: top-level file is matched by name so discover does not re-run the directories.
#: tests/ops/scripts/test_wave3_runner_coverage.py fails on an unnamed file.
SUITES: list[tuple[Path, str]] = [
    (BASE / "tests" / "conformance", "test_*.py"),
    (BASE / "tests" / "routing", "test_*.py"),
    (BASE / "tests" / "negative", "test_*.py"),
    (BASE / "tests" / "golden", "test_*.py"),
    (BASE / "tests" / "instantiation", "test_*.py"),
    (BASE / "tests" / "integration", "test_*.py"),
    (BASE / "tests", "test_ingest_memory_candidate.py"),
]


def run_suite(
    directory: Path,
    pattern: str = "test_*.py",
) -> dict[str, Any]:
    command = [
        sys.executable,
        "-m",
        "unittest",
        "discover",
        "-s",
        str(directory),
        "-p",
        pattern,
        "-v",
    ]
    completed = subprocess.run(
        command,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        check=False,
    )
    return {
        "directory": str(directory),
        "command": command,
        "exit_code": completed.returncode,
        "output": completed.stdout,
        "passed": completed.returncode == 0,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Run all Wave 3 test suites.")
    parser.add_argument(
        "--json",
        action="store_true",
    )
    args = parser.parse_args()
    results = [run_suite(directory, pattern) for directory, pattern in SUITES]
    if args.json:
        print(
            json.dumps(
                {
                    "passed": all(result["passed"] for result in results),
                    "results": results,
                },
                indent=2,
                sort_keys=True,
            )
        )
    else:
        for result in results:
            print(f"\n=== {result['directory']} ===")
            print(result["output"])
    return 0 if all(result["passed"] for result in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
