"""stack_propagate: a parent PR's fix carried up a real stack, with nothing pushed.

The fixture is a local bare repository with a four-PR stack (#1 <- #2 <- #3 <- #4)
and a clone of it. PR state and the fleet plan come from injected probe files, so
no test touches the network. The worktree seam is replaced by a plain
``git worktree add --detach``: the wired script belongs to a governance checkout
and the fixture repository has none (the default seam's argv is tested on its own).
"""

from __future__ import annotations

import json
import shlex
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[3]
SCRIPTS = REPO / "skills" / "l9-pr-remediation" / "scripts"
sys.path.insert(0, str(SCRIPTS))

import stack_propagate  # noqa: E402

SLUG = "octo/widgets"
GENERATED = "ops/generated/skill-registry.json"
BRANCHES = {1: "br-a", 2: "br-b", 3: "br-c", 4: "br-d"}
BASES = {1: "main", 2: "br-a", 3: "br-b", 4: "br-c"}
FILES = {1: ["a.txt", "fix.txt"], 2: ["b.txt"], 3: ["c.txt"], 4: ["d.txt"]}
HAS_FIX = [
    sys.executable,
    "-c",
    "import pathlib,sys; sys.exit(not pathlib.Path('fix.txt').is_file())",
]
#: Holds a layer's lane open until every layer's lane has started. Run in
#: series it can never see its peers and exits 1 after the deadline.
BARRIER = (
    "import pathlib,sys,time\n"
    "box, me, want = pathlib.Path(sys.argv[1]), sys.argv[2], int(sys.argv[3])\n"
    "(box / me).write_text('started')\n"
    "deadline = time.time() + 30\n"
    "while time.time() < deadline:\n"
    "    if len(list(box.iterdir())) >= want:\n"
    "        sys.exit(0)\n"
    "    time.sleep(0.02)\n"
    "sys.exit(1)\n"
)


def git(cwd: Path, *args: str) -> str:
    proc = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=False)
    assert proc.returncode == 0, f"git {' '.join(args)}: {proc.stderr}"
    return proc.stdout.strip()


def commit(work: Path, files: dict[str, str], message: str) -> None:
    for name, content in files.items():
        path = work / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    git(work, "add", "--", *files)
    git(work, "commit", "-m", message)


def plain_worktree(repo_root: Path, path: Path, start: str) -> None:
    git(repo_root, "worktree", "add", "--detach", str(path), start)


class Stack:
    def __init__(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        self.tmp = tmp_path
        self.monkeypatch = monkeypatch
        self.origin = tmp_path / "origin.git"
        self.work = tmp_path / "work"
        self.worktrees = tmp_path / "worktrees"
        self.files = {number: list(names) for number, names in FILES.items()}
        self.state: dict[int, dict[str, Any]] = {}
        self.proves: dict[int, list[list[str]]] = {n: [HAS_FIX] for n in (2, 3, 4)}
        self.regen_argv: list[str] = [sys.executable, "-c", "raise SystemExit(0)"]

    def head(self, number: int) -> str:
        return git(self.origin, "rev-parse", f"refs/heads/{BRANCHES[number]}")

    def write_probes(self) -> None:
        prs = [
            {
                "number": number,
                "created_at": f"2026-12-0{number}T00:00:00Z",
                "head": {"ref": BRANCHES[number], "sha": self.head(number)},
                "base": {"ref": BASES[number]},
                "files": self.files[number],
            }
            for number in BRANCHES
        ]
        fleet = self.tmp / "fleet-probe.json"
        fleet.write_text(json.dumps({"prs": prs}), encoding="utf-8")
        state = {
            f"{SLUG}#{number}": {
                "state": "open",
                "merged": False,
                "head": self.head(number),
                **self.state.get(number, {}),
            }
            for number in BRANCHES
        }
        probe = self.tmp / "state-probe.json"
        probe.write_text(json.dumps(state), encoding="utf-8")
        self.monkeypatch.setenv("L9_PR_FLEET_PROBE_FILE", str(fleet))
        self.monkeypatch.setenv("L9_STACK_PROBE_FILE", str(probe))

    def run(self, from_pr: int = 1, **overrides: Any) -> dict[str, Any]:
        self.write_probes()
        kwargs: dict[str, Any] = {
            "workspace": self.work,
            "worktree_root": self.worktrees,
            "proves": self.proves,
            "create_worktree": plain_worktree,
            "regen_argv": self.regen_argv,
            "test_timeout": 120,
            "run_id": "run",
        }
        kwargs.update(overrides)
        receipt = stack_propagate.propagate(SLUG, from_pr, **kwargs)
        on_disk = json.loads((self.work / stack_propagate.RECEIPT).read_text(encoding="utf-8"))
        assert on_disk == receipt
        return receipt

    def layer(self, receipt: dict[str, Any], number: int) -> dict[str, Any]:
        return next(layer for layer in receipt["layers"] if layer["pr"] == number)


@pytest.fixture
def stack(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Stack:
    """Bare origin + clone holding #1 <- #2 <- #3 <- #4, then a fix pushed to #1."""
    for name in ("GIT_CONFIG_GLOBAL", "GIT_CONFIG_SYSTEM"):
        monkeypatch.setenv(name, "/dev/null")
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    built = Stack(tmp_path, monkeypatch)
    git(tmp_path, "init", "--bare", "--initial-branch=main", str(built.origin))
    git(tmp_path, "clone", str(built.origin), str(built.work))
    work = built.work
    for key, value in (
        ("user.name", "Stack Fixture"),
        ("user.email", "fixture@example.invalid"),
        ("commit.gpgsign", "false"),
        # The clone's own merge driver, as ensure_git_merge_drivers.sh registers
        # it: keep ours and record the regeneration obligation.
        (
            "merge.l9-generated.driver",
            "sh -c 'mkdir -p .l9/pr && echo \"$1\" >> .l9/pr/regen-required.txt' -- %P",
        ),
    ):
        git(work, "config", key, value)
    git(work, "checkout", "-b", "main")
    commit(
        work,
        {
            "base.txt": "base\n",
            "shared.txt": "shared\n",
            ".gitignore": ".l9/\n",
            ".gitattributes": f"{GENERATED} merge=l9-generated\n",
            GENERATED: "v0\n",
        },
        "base",
    )
    git(work, "push", "origin", "main")
    for number, branch in BRANCHES.items():
        git(work, "checkout", "-b", branch)
        letter = branch[-1]
        commit(work, {f"{letter}.txt": f"{letter}\n"}, f"PR #{number}")
        git(work, "push", "origin", branch)
    git(work, "checkout", "br-a")
    commit(work, {"fix.txt": "the fix\n"}, "fix on #1")
    git(work, "push", "origin", "br-a")
    git(work, "checkout", "main")
    return built


def test_three_layers_merge_bottom_to_top_and_nothing_is_pushed(stack: Stack) -> None:
    before = {number: stack.head(number) for number in BRANCHES}
    receipt = stack.run()

    assert receipt["status"] == "ok"
    assert receipt["exit_code"] == 0
    assert receipt["schema"] == "l9.stack_propagate.v1"
    assert receipt["from_sha"] == before[1]
    assert [layer["pr"] for layer in receipt["layers"]] == [2, 3, 4]
    parent_tip = before[1]
    for layer in receipt["layers"]:
        worktree = Path(layer["worktree"])
        assert layer["parent_sha"] == parent_tip
        assert layer["head_before"] == before[layer["pr"]]
        assert layer["merge"]["result"] == "merged"
        assert layer["changed"] is True
        assert layer["live"]["status"] == "open"
        assert layer["scope"] == {
            "ok": True,
            "diff_files": stack.files[layer["pr"]],
            "outside": [],
            "regenerated_outside_list": [],
        }
        assert (worktree / "fix.txt").read_text(encoding="utf-8") == "the fix\n"
        # A merge, never a rebase: the PR's old head and the parent tip are both ancestors.
        for ancestor in (layer["head_before"], parent_tip):
            git(worktree, "merge-base", "--is-ancestor", ancestor, "HEAD")
        assert len(git(worktree, "rev-list", "--parents", "-n", "1", "HEAD").split()) == 3
        assert [(t["kind"], t["exit_code"]) for t in layer["tests"]] == [("proves", 0)]
        assert layer["tests_ok"] is True
        parent_tip = layer["head_after"]

    # The tool pushed nothing: origin still serves every pre-run head.
    assert receipt["pushed"] is False
    assert {number: stack.head(number) for number in BRANCHES} == before
    assert receipt["push_commands"] == [
        f"git -C {stack.worktrees}/run/pr-{n} push origin HEAD:refs/heads/{BRANCHES[n]}"
        for n in (2, 3, 4)
    ]


def test_printed_push_commands_are_plain_pushes_that_land_in_order(stack: Stack) -> None:
    receipt = stack.run()
    for command in receipt["push_commands"]:
        proc = subprocess.run(shlex.split(command), capture_output=True, text=True, check=False)
        assert proc.returncode == 0, proc.stderr
        assert " --force" not in command
    for layer in receipt["layers"]:
        assert stack.head(layer["pr"]) == layer["head_after"]


def test_widened_scope_is_refused_before_any_test_runs(stack: Stack) -> None:
    git(stack.work, "checkout", "br-c")
    commit(stack.work, {"stray.txt": "not in the PR's file list\n"}, "stray change on #3")
    git(stack.work, "push", "origin", "br-c")
    git(stack.work, "checkout", "main")

    receipt = stack.run()

    assert receipt["status"] == "stopped"
    assert receipt["exit_code"] == 7
    assert receipt["stop"]["pr"] == 3
    assert receipt["stop"]["reason"] == "scope_widened"
    assert stack.layer(receipt, 2)["scope"]["ok"] is True
    assert stack.layer(receipt, 3)["scope"]["outside"] == ["stray.txt"]
    assert [layer["pr"] for layer in receipt["layers"]] == [2, 3]
    assert all(layer["tests"] == [] for layer in receipt["layers"])
    assert receipt["push_commands"] == []


def test_layers_are_tested_concurrently(stack: Stack, tmp_path: Path) -> None:
    box = tmp_path / "barrier"
    box.mkdir()
    stack.proves = {
        number: [[sys.executable, "-c", BARRIER, str(box), str(number), "3"]]
        for number in (2, 3, 4)
    }

    receipt = stack.run()

    assert receipt["exit_code"] == 0, receipt["stop"]
    records = [layer["tests"][0] for layer in receipt["layers"]]
    assert [record["exit_code"] for record in records] == [0, 0, 0]
    # Every lane was running at one instant: the last start precedes the first end.
    assert max(r["started_ts"] for r in records) < min(r["ended_ts"] for r in records)


def test_a_merged_layer_stops_the_run_and_layers_above_are_untouched(stack: Stack) -> None:
    stack.state[3] = {
        "state": "closed",
        "merged": True,
        "merged_by": "octocat",
        "merged_at": "2026-12-18T17:41:00Z",
    }

    receipt = stack.run()

    assert receipt["status"] == "stopped"
    assert receipt["exit_code"] == 3
    assert receipt["stop"]["pr"] == 3
    assert receipt["stop"]["reason"] == "layer_merged"
    assert "by octocat at 2026-12-18 12:41 PM EST" in receipt["stop"]["detail"]
    assert stack.layer(receipt, 2)["merge"]["result"] == "merged"
    assert stack.layer(receipt, 3)["merge"]["result"] == "not_run"
    assert [layer["pr"] for layer in receipt["layers"]] == [2, 3]
    assert not (stack.worktrees / "run" / "pr-4").exists()
    assert receipt["push_commands"] == []


def test_a_closed_layer_stops_the_run(stack: Stack) -> None:
    stack.state[2] = {"state": "closed", "closed_at": "2026-12-18T17:41:00Z"}
    receipt = stack.run()
    assert receipt["exit_code"] == 3
    assert receipt["stop"]["reason"] == "layer_closed"


def test_a_moved_head_stops_the_run(stack: Stack) -> None:
    stack.state[2] = {"head": "f" * 40}
    receipt = stack.run()
    assert receipt["exit_code"] == 4
    assert receipt["stop"] == {
        "pr": 2,
        "reason": "layer_head_moved",
        "detail": receipt["stop"]["detail"],
    }
    assert stack.layer(receipt, 2)["merge"]["result"] == "not_run"


def test_unreadable_pr_state_is_never_treated_as_open(stack: Stack) -> None:
    stack.state[2] = {"state": None}
    receipt = stack.run()
    assert receipt["exit_code"] == 5
    assert receipt["stop"]["reason"] == "layer_unavailable"
    assert stack.layer(receipt, 2)["merge"]["result"] == "not_run"


def test_a_missing_file_list_is_never_treated_as_in_scope(stack: Stack) -> None:
    stack.files[3] = []
    receipt = stack.run()
    assert receipt["exit_code"] == 5
    assert receipt["stop"] == {
        "pr": 3,
        "reason": "file_list_unavailable",
        "detail": receipt["stop"]["detail"],
    }
    assert not (stack.worktrees / "run" / "pr-3").exists()


def test_unreadable_plan_stops_before_any_worktree(stack: Stack) -> None:
    stack.write_probes()
    bad = stack.tmp / "bad-fleet.json"
    bad.write_text("{not json", encoding="utf-8")
    stack.monkeypatch.setenv("L9_PR_FLEET_PROBE_FILE", str(bad))
    receipt = stack_propagate.propagate(
        SLUG, 1, workspace=stack.work, worktree_root=stack.worktrees, create_worktree=plain_worktree
    )
    assert receipt["exit_code"] == 5
    assert receipt["stop"]["reason"] == "plan_unavailable"
    assert receipt["layers"] == []
    assert not stack.worktrees.exists()


def test_from_pr_absent_from_the_plan_is_unavailable(stack: Stack) -> None:
    receipt = stack.run(from_pr=99)
    assert receipt["exit_code"] == 5
    assert receipt["stop"]["reason"] == "plan_unavailable"


def test_a_conflict_stops_the_run_and_is_left_unresolved(stack: Stack) -> None:
    for branch, text in (("br-a", "from the fix\n"), ("br-c", "from layer three\n")):
        git(stack.work, "checkout", branch)
        commit(stack.work, {"shared.txt": text}, f"edit shared on {branch}")
        git(stack.work, "push", "origin", branch)
    git(stack.work, "checkout", "main")
    stack.files[1].append("shared.txt")
    stack.files[3].append("shared.txt")

    receipt = stack.run()

    assert receipt["exit_code"] == 6
    assert receipt["stop"]["pr"] == 3
    assert receipt["stop"]["reason"] == "merge_conflict"
    layer = stack.layer(receipt, 3)
    assert layer["merge"] == {
        "result": "conflict",
        "sha": None,
        "conflicted_paths": ["shared.txt"],
    }
    # Unresolved and uncommitted: the conflict markers are still in the worktree.
    worktree = Path(layer["worktree"])
    assert "<<<<<<<" in (worktree / "shared.txt").read_text(encoding="utf-8")
    assert git(worktree, "rev-parse", "HEAD") == layer["head_before"]
    assert receipt["push_commands"] == []


def test_regeneration_runs_when_the_merge_driver_left_a_marker(stack: Stack) -> None:
    for branch, text in (("br-a", "from-a\n"), ("br-b", "from-b\n")):
        git(stack.work, "checkout", branch)
        commit(stack.work, {GENERATED: text}, f"regenerate on {branch}")
        git(stack.work, "push", "origin", branch)
    git(stack.work, "checkout", "main")
    stack.files[1].append(GENERATED)
    stack.files[2].append(GENERATED)
    extra = "commands/COMMANDS_MANIFEST.yaml"
    stack.regen_argv = [
        sys.executable,
        "-c",
        "import pathlib\n"
        f"pathlib.Path({GENERATED!r}).write_text('regenerated\\n')\n"
        f"p = pathlib.Path({extra!r}); p.parent.mkdir(exist_ok=True); p.write_text('m\\n')\n",
    ]

    receipt = stack.run()

    assert receipt["exit_code"] == 0, receipt["stop"]
    layer = stack.layer(receipt, 2)
    worktree = Path(layer["worktree"])
    assert layer["regen"]["required"] is True
    assert layer["regen"]["ran"] is True
    assert layer["regen"]["marker_paths"] == [GENERATED]
    assert layer["regen"]["paths"] == sorted([extra, GENERATED])
    assert layer["regen"]["commit"] == layer["head_after"]
    assert layer["merge"]["sha"] != layer["head_after"]
    assert (worktree / GENERATED).read_text(encoding="utf-8") == "regenerated\n"
    # Only the generated paths were committed, the marker is discharged, the tree is clean.
    assert sorted(git(worktree, "show", "--name-only", "--format=", "HEAD").split()) == sorted(
        [extra, GENERATED]
    )
    assert not (worktree / stack_propagate.REGEN_MARKER).exists()
    assert git(worktree, "status", "--porcelain") == ""
    assert layer["scope"]["ok"] is True
    assert layer["scope"]["regenerated_outside_list"] == [extra]
    # Layers that needed no regeneration ran none.
    assert stack.layer(receipt, 3)["regen"] == {
        "required": False,
        "ran": False,
        "paths": [],
        "commit": None,
    }


def test_regeneration_that_touches_a_hand_written_file_commits_nothing(stack: Stack) -> None:
    for branch, text in (("br-a", "from-a\n"), ("br-b", "from-b\n")):
        git(stack.work, "checkout", branch)
        commit(stack.work, {GENERATED: text}, f"regenerate on {branch}")
        git(stack.work, "push", "origin", branch)
    git(stack.work, "checkout", "main")
    stack.files[2].append(GENERATED)
    stack.regen_argv = [
        sys.executable,
        "-c",
        "import pathlib; pathlib.Path('b.txt').write_text('rewritten\\n')",
    ]

    receipt = stack.run()

    assert receipt["exit_code"] == 9
    assert receipt["stop"]["reason"] == "regen_failed"
    layer = stack.layer(receipt, 2)
    assert git(Path(layer["worktree"]), "rev-parse", "HEAD") == layer["merge"]["sha"]


def test_a_failing_proof_withholds_the_push_commands(stack: Stack) -> None:
    stack.proves[3] = [[sys.executable, "-c", "import sys; print('nope'); sys.exit(2)"]]
    receipt = stack.run()
    assert receipt["exit_code"] == 8
    assert receipt["stop"]["pr"] == 3
    assert receipt["stop"]["reason"] == "tests_failed"
    record = stack.layer(receipt, 3)["tests"][0]
    assert record["exit_code"] == 2
    assert "nope" in record["output_tail"]
    assert stack.layer(receipt, 2)["tests_ok"] is True
    assert receipt["push_commands"] == []


def test_a_layer_with_nothing_to_run_is_not_reported_as_passed(stack: Stack) -> None:
    del stack.proves[4]
    receipt = stack.run()
    assert receipt["exit_code"] == 8
    assert stack.layer(receipt, 4)["untested"] is True
    assert "nothing to run for: #4" in receipt["stop"]["detail"]


def test_proves_run_first_then_the_scoped_suite_with_xdist(stack: Stack) -> None:
    git(stack.work, "checkout", "br-b")
    commit(
        stack.work,
        {"tests/test_layer_b.py": "def test_layer() -> None:\n    assert True\n"},
        "a test owned by #2",
    )
    git(stack.work, "push", "origin", "br-b")
    git(stack.work, "checkout", "main")
    stack.files[2].append("tests/test_layer_b.py")

    receipt = stack.run()

    assert receipt["exit_code"] == 0, stack.layer(receipt, 2)["tests"]
    layer = stack.layer(receipt, 2)
    proof, suite = layer["tests"]
    assert (proof["kind"], suite["kind"]) == ("proves", "suite")
    assert layer["suite_paths"] == ["tests/test_layer_b.py"]
    assert suite["argv"][-2:] == ["-n", "auto"]
    assert "tests/test_layer_b.py" in suite["argv"]
    assert suite["exit_code"] == 0
    assert proof["ended_ts"] <= suite["started_ts"]


def test_no_children_is_a_clean_no_op(stack: Stack) -> None:
    receipt = stack.run(from_pr=4)
    assert receipt["status"] == "no_children"
    assert receipt["exit_code"] == 0
    assert receipt["layers"] == []


def test_from_ref_carries_an_unpushed_fix(stack: Stack) -> None:
    git(stack.work, "checkout", "br-c")
    commit(stack.work, {"c.txt": "c, fixed locally\n"}, "local fix on #3")
    local = git(stack.work, "rev-parse", "HEAD")
    git(stack.work, "checkout", "main")
    stack.proves = {4: [[sys.executable, "-c", "raise SystemExit(0)"]]}

    receipt = stack.run(from_pr=3, from_ref=local)

    assert receipt["exit_code"] == 0, receipt["stop"]
    assert receipt["from_sha"] == local
    layer = stack.layer(receipt, 4)
    assert layer["parent_sha"] == local
    assert (Path(layer["worktree"]) / "c.txt").read_text(encoding="utf-8") == "c, fixed locally\n"


def test_stack_above_walks_bottom_to_top_and_branches_lowest_first() -> None:
    plan = {
        "prs": [{"number": n} for n in (10, 11, 12, 13, 20)],
        "stack_edges": [
            {"child": 13, "parent": 11},
            {"child": 12, "parent": 10},
            {"child": 11, "parent": 10},
        ],
    }
    ordered = stack_propagate.stack_above(plan, 10)
    assert [(pr["number"], pr["parent"]) for pr in ordered] == [(11, 10), (12, 10), (13, 11)]


def test_stack_above_refuses_a_plan_without_stack_edges() -> None:
    with pytest.raises(stack_propagate.Stop) as stop:
        stack_propagate.stack_above({"prs": [{"number": 1}]}, 1)
    assert stop.value.exit_code == 5


def test_default_worktree_seam_is_the_wired_script_detached() -> None:
    argv = stack_propagate.wired_worktree_argv(Path("/w/pr-2"), "origin/br-b")
    assert argv == [
        "bash",
        str(REPO / "ops" / "scripts" / "worktree_add_wired.sh"),
        "--detach",
        "/w/pr-2",
        "origin/br-b",
    ]
    assert Path(argv[1]).is_file()


def test_derive_suite_maps_a_skill_to_its_test_directory(tmp_path: Path) -> None:
    (tmp_path / "tests" / "skills" / "l9_pr_remediation").mkdir(parents=True)
    (tmp_path / "tests" / "skills" / "l9_pr_remediation" / "test_x.py").write_text("")
    (tmp_path / "tests" / "ops").mkdir()
    (tmp_path / "tests" / "ops" / "test_y.py").write_text("")
    files = [
        "skills/l9-pr-remediation/SKILL.md",
        "skills/l9-pr-remediation/scripts/pr_live.py",
        "skills/l9-no-tests/SKILL.md",
        "tests/skills/l9_pr_remediation/test_x.py",
        "tests/ops/test_y.py",
        "tests/ops/test_deleted.py",
        "ops/autonomy/pr_board.py",
    ]
    assert stack_propagate.derive_suite(files, tmp_path) == [
        "tests/skills/l9_pr_remediation",
        "tests/ops/test_y.py",
    ]
    assert stack_propagate.suite_argv(["tests/x"])[1:] == [
        "-m",
        "pytest",
        "tests/x",
        "-q",
        "-p",
        "no:cacheprovider",
        "-n",
        "auto",
    ]


def test_load_proves_accepts_strings_and_argv_lists(tmp_path: Path) -> None:
    path = tmp_path / "proves.json"
    path.write_text(json.dumps({"2": ["pytest tests/x -q", ["python", "-c", "pass"]]}))
    assert stack_propagate.load_proves(path) == {
        2: [["pytest", "tests/x", "-q"], ["python", "-c", "pass"]]
    }
    assert stack_propagate.load_proves(None) == {}


@pytest.mark.parametrize("payload", ["[]", '{"x": []}', '{"2": "pytest"}', '{"2": [3]}', "{no"])
def test_load_proves_refuses_malformed_input(tmp_path: Path, payload: str) -> None:
    path = tmp_path / "proves.json"
    path.write_text(payload)
    with pytest.raises(ValueError, match="--proves"):
        stack_propagate.load_proves(path)


def test_cli_prints_ordered_push_commands_and_reads_proves_from_a_file(
    stack: Stack, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    stack.write_probes()
    proves = stack.tmp / "proves.json"
    proves.write_text(json.dumps({str(n): [HAS_FIX] for n in (2, 3, 4)}), encoding="utf-8")
    monkeypatch.setattr(stack_propagate, "create_wired_worktree", plain_worktree)

    code = stack_propagate.main(
        [
            "--repo",
            SLUG,
            "--from",
            "1",
            "--proves",
            str(proves),
            "--workspace",
            str(stack.work),
            "--worktree-root",
            str(stack.worktrees),
        ]
    )

    out = capsys.readouterr().out
    assert code == 0
    receipt = json.loads((stack.work / stack_propagate.RECEIPT).read_text(encoding="utf-8"))
    pushes = [line.strip() for line in out.splitlines() if line.strip().startswith("git -C")]
    assert pushes == receipt["push_commands"]
    assert [command.rsplit("/", 1)[-1] for command in pushes] == ["br-b", "br-c", "br-d"]
    assert "this tool did not push" in out
    assert "EST" in out


def test_cli_refuses_a_malformed_proves_file_before_doing_anything(
    stack: Stack, capsys: pytest.CaptureFixture[str]
) -> None:
    stack.write_probes()
    proves = stack.tmp / "proves.json"
    proves.write_text("[]", encoding="utf-8")
    code = stack_propagate.main(
        ["--repo", SLUG, "--from", "1", "--proves", str(proves), "--workspace", str(stack.work)]
    )
    assert code == 2
    assert "--proves" in capsys.readouterr().err
    assert not (stack.work / stack_propagate.RECEIPT).exists()
