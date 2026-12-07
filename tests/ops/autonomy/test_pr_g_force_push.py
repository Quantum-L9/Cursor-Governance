"""Lane PR-G (B7): an auditor's fast-forward is not a force-push (#1505).

Witness: issue #1505 (campaign pec-hardening-2026-12). The campaign auditor merged a lane
branch's head and then sent its commit to that branch. The update fast-forwards the remote
ref, yet merge_gate refused it with "Autonomy Surface Profile never waives force-push". The
pattern ``\\bgit\\s+push\\s+.*(--force|-f)\\b`` (re.I) read past the push's own arguments: a
branch named ``agent/claude-p1f/P1-F``, a later ``rm -f``, or a heredoc that mentions force
was enough. Every auditor test file then had to be relayed by hand, four times on
#1501-#1503. The same rule refused the CTO's ``gh api`` call that filed the issue, because the
issue body mentioned the word.

The classifier now judges each executed push on its own arguments. A real force (a force
option, an ``f`` short-option cluster, a ``+`` refspec) stays refused.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "ops" / "autonomy"))

import merge_gate  # noqa: E402

FORCED = [
    "git push --force origin lane",
    "git push -f origin lane",
    "git push -fu origin lane",
    "git push -uf origin lane",
    "git push --force-with-lease origin lane",
    "git push --force-with-lease=lane:abc123 origin lane",
    "git push --force-if-includes --force-with-lease origin lane",
    "git push origin +lane",
    "git push origin +HEAD:refs/heads/lane",
    "git push origin main +lane",
    "git -C /tmp/x push -f origin lane",
    "GIT_TRACE=0 git push -f origin lane",
    "timeout 9 git push -f origin lane",
    "cd /tmp/x && git push --force",
    "git fetch origin && git push -f origin lane",
    "for i in 1 2; do git push --force origin lane && break; done",
    "bash -c 'git push -f origin lane'",
]

NOT_FORCED = [
    # The #1505 shape: merge the lane head, then fast-forward the lane branch.
    "git fetch origin agent/claude-p1f/P1-F && git merge --ff-only FETCH_HEAD "
    "&& git push origin HEAD:agent/claude-p1f/P1-F",
    "git push origin HEAD:agent/claude-p1f/P1-F",
    "git push -u origin feat/P1-F",
    "git push origin lane && rm -f /tmp/scratch",
    "git push origin lane 2>&1 | grep -F rejected",
    "git push -o ci.skip origin lane",
    "git push --follow-tags origin lane",
    'git commit -m "auditors never use git push -f" && git push origin lane',
    "gh api repos/o/r/issues -f title=x -F body=@- <<'B'\ngit push --force was refused\nB",
    "git log --oneline -- force.py",
]


@pytest.mark.parametrize("command", FORCED)
def test_a_real_force_push_is_still_never_waived(command: str) -> None:
    assert merge_gate._never_waive_command(command), command


@pytest.mark.parametrize("command", NOT_FORCED)
def test_a_fast_forward_or_prose_is_not_a_force_push(command: str) -> None:
    assert not merge_gate._never_waive_command(command), command


@pytest.mark.parametrize(
    "command",
    [
        "git reset --hard origin/main",
        "git clean -fd",
        "gh pr merge 12 --admin",
    ],
)
def test_the_other_never_waive_rules_are_unchanged(command: str) -> None:
    assert merge_gate._never_waive_command(command), command


def test_an_unparseable_command_keeps_the_wider_pattern() -> None:
    # An unclosed quote the parser cannot read: the old whole-line pattern still decides.
    assert merge_gate._forces_push("git push --force origin 'lane")
