"""#1799 audit F3 and F5, builder-side tests beside the auditor's sections.

F3: a GraphQL request that can write the grant file is refused however its words are
ordered, while a read-only query that mentions the file and a REST comment whose prose names
it still write nothing (MEM-FR01-G13-COMMENT).

F5: destination configuration set by the command line outside the push's own words is seen
(an ``export`` / assignment of GIT_CONFIG*, HOME or XDG_CONFIG_HOME, or a ``git config`` URL,
rewrite or include write); an ordinary push line sets none.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "ops" / "autonomy"))

import coding_agent_binding_gate as gate  # noqa: E402
import first_publication_gate as fpg  # noqa: E402
import session_role  # noqa: E402

GRANTS = "docs/campaigns/X/cto-grants.json"
MUTATION = (
    "mutation { createCommitOnBranch(input: {fileChanges: {additions: "
    f'[{{path: \\"{GRANTS}\\", contents: \\"e30=\\"}}]}}}}) {{ commit {{ oid }} }} }}'
)


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    subprocess.run(["git", "init", "-q", "-b", "main", str(tmp_path)], check=True)
    return tmp_path


def _decide(command: str, repo: Path) -> gate.Decision | None:
    return gate.auditor_grant_file_decision(
        "Bash", {"command": command}, repo, session_role.ROLE_AUDITOR, session_role
    )


@pytest.mark.parametrize(
    "command",
    [
        f'gh api -f query="{MUTATION}" graphql',
        f'gh api --method POST graphql -F query="{MUTATION}"',
    ],
    ids=["endpoint-after-field", "explicit-post"],
)
def test_a_graphql_write_of_the_grant_file_is_refused_in_any_order(
    repo: Path, command: str
) -> None:
    decision = _decide(command, repo)
    assert decision is not None and not decision.allow, command


@pytest.mark.parametrize(
    "command",
    [
        f'gh api graphql -f query="query {{ repository {{ object(expression: \\"main:{GRANTS}\\") '
        '{ oid } } }"',
        f"gh api -X POST repos/o/r/issues/1/comments -f body='see {GRANTS} at main'",
    ],
    ids=["read-only-query", "rest-comment-prose"],
)
def test_a_mention_that_writes_nothing_is_not_refused(repo: Path, command: str) -> None:
    assert _decide(command, repo) is None, command


@pytest.mark.parametrize(
    "command",
    [
        "export GIT_CONFIG_PARAMETERS=\"'remote.origin.pushurl=/x'\"; git push origin b",
        "git config remote.origin.pushurl /x && git push origin b",
        "git config url./x.insteadOf origin && git push origin b",
        "git config include.path /tmp/g && git push origin b",
        "HOME=/tmp/h git push origin b",
        "XDG_CONFIG_HOME=/tmp/x git push origin b",
        "GIT_CONFIG_GLOBAL=/tmp/g git push origin b",
    ],
)
def test_destination_configuration_outside_the_push_words_is_seen(command: str) -> None:
    assert fpg._line_destination_overrides(command), command


@pytest.mark.parametrize(
    "command",
    [
        "git push origin agent/x/y",
        "git config user.name t && git push origin b",
        "make precommit-repo && git push origin b",
    ],
)
def test_an_ordinary_push_line_sets_no_destination(command: str) -> None:
    assert fpg._line_destination_overrides(command) == [], command
