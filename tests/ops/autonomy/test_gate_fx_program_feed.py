"""Lane GATE-FX, CTO ANSWER round 2: a program fed a program is judged by one general rule.

Ruling (CTO REMEDIATE 1620 round 2, 2026-12-08): any program that can write a file, fed a
program from stdin, a here-string or its arguments, is judged fail-closed in a CTO session,
by a generic rule rather than a per-tool list (shells, perl, ruby, node, ed/ex and the
next interpreter alike). Spec: docs/campaigns/ci-core-analyze-01/lanes/GATE-FX.md (D9).
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "ops" / "autonomy"))

import coding_agent_binding_gate as gate  # noqa: E402


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True)


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    root = tmp_path / "lane"
    root.mkdir()
    _git(root, "init", "-q", "-b", "main")
    (root / "ops").mkdir()
    (root / "ops" / "x.py").write_text("X = 1\n", encoding="utf-8")
    (root / ".l9").mkdir()
    (root / ".l9" / "data.txt").write_text("a\n", encoding="utf-8")
    return root


def _bash(command: str, cwd: Path, role: str | None) -> gate.Decision:
    return gate.evaluate(
        "Bash",
        {"command": command},
        cwd=cwd,
        env={},
        session_id="sess-1",
        is_child=lambda _sid: False,
        role_of=lambda _sid: role,
    )


FED_PROGRAMS = {
    # an unlisted program fed on a pipe, a heredoc, a here-string or an input file
    "ed_pipe": "printf 'a\\nX = 2\\n.\\nw\\n' | ed -s ops/x.py",
    "ed_heredoc": "ed -s ops/x.py <<'ED'\n1d\nw\nED",
    "ex_herestring": "ex -s ops/x.py <<< 'wq'",
    "ed_input_file": "ed -s ops/x.py < .l9/data.txt",
    "dc_pipe": "echo '!touch ops/y.py' | dc",
    "unknown_runtime_pipe": "echo 'write ops/x.py' | newlang",
    # an unlisted program given a program in its arguments
    "vim_c": "vim -c 'wq' ops/x.py",
    "ex_c": "ex -c '%d|wq' ops/x.py",
    # interpreters fed on stdin the command does not show
    "ruby_pipe_unseen": "cat .l9/data.txt | ruby",
    "node_pipe_unseen": "gh api x | node",
    "ruby_herestring_writes": 'ruby <<< \'File.write("ops/x.py", "X")\'',
    "node_herestring_writes": "node <<< \"require('fs').writeFileSync('ops/x.py','X')\"",
    "shell_pipe_unseen": "gh api x | bash",
    # a fed program in an unknown language that opens a file it computes is fail-closed,
    # even when its only file argument is under .l9 (auditor round 5 regression class)
    "tcl_open_with_l9_arg": "echo 'set f [open ops/x.py w]' | tclsh .l9/data.txt",
    "fed_mutation_word": "echo 'save ops/x.py' | newlang .l9/data.txt",
    # writes a data consumer makes through its own options
    "sed_w_command": "sed -n 'w ops/x.py' .l9/data.txt",
    "sort_o": "sort -o ops/x.py .l9/data.txt",
    "uniq_output": "uniq .l9/data.txt ops/x.py",
}


@pytest.mark.parametrize("name", sorted(FED_PROGRAMS))
def test_a_cto_program_fed_a_program_is_refused(repo: Path, name: str) -> None:
    assert not _bash(FED_PROGRAMS[name], repo, "cto").allow, name


DATA_FEEDS = {
    "jq": "gh api repos/o/r/pulls/1 | jq -r .title",
    "grep_head": "git log --oneline | grep fix | head -3",
    "sort_uniq": "cat .l9/data.txt | sort | uniq -c",
    "while_read": 'git status --short | while read -r f; do echo "$f"; done',
    "python_c_reads_stdin": "gh api x | python3 -c 'import json,sys; print(json.load(sys.stdin))'",
    "python_script_reads_stdin": "gh api x | python3 ops/autonomy/cto_campaign.py pool show",
    "sed_print": "sed -n '1,5p' .l9/data.txt",
    "sort_into_l9": "sort -o .l9/sorted.txt .l9/data.txt",
    "visible_shell_read": "echo 'git status --short' | bash",
    "tee_l9": "gh api x | tee .l9/out.json",
}


@pytest.mark.parametrize("name", sorted(DATA_FEEDS))
def test_a_cto_data_feed_stays_allowed(repo: Path, name: str) -> None:
    decision = _bash(DATA_FEEDS[name], repo, "cto")
    assert decision.allow, (name, decision.reason)


@pytest.mark.parametrize("role", [None, "swarm_child"])
@pytest.mark.parametrize("name", ["ed_pipe", "vim_c", "dc_pipe"])
def test_the_general_rule_binds_only_a_cto(repo: Path, role: str | None, name: str) -> None:
    assert _bash(FED_PROGRAMS[name], repo, role).allow


def test_only_a_pipe_feeds_a_segment(repo: Path) -> None:
    fed = gate._pipe_fed_segments("echo a && vim -c q x; git log | head -1")
    assert fed == {"head -1"}
    assert _bash("echo done && ls ops", repo, "cto").allow
