"""Run-scoped verdict reuse for projection modes (lane W4-DOG-REUSE, CTO directives D8/D9).

Acceptance, one block per item:

1. a cold run verifies;
2. reuse happens only on the exact-input key (component content digests, verifier code
   identity, authority revision, mode); a match on composition digest alone is never reused;
3. a relevant change invalidates;
4. a corrupted or tampered stored verdict is refused and verification re-runs;
5. authorization decisions are byte-identical with reuse on and off, across the CTO, architect
   and planner contracts.

The memo lives in ``ops/scripts/projection_verdict_reuse.py`` and reaches
``ProjectionMode.evaluate`` through its existing ``verify`` parameter. ``evaluate``
connects one memo for each evaluation. The underlying verifier is a deterministic
fake that counts calls; the memo, the key and ``ProjectionMode.evaluate`` are the real code.
Fixture repositories are bound by pointing ``projection_mode.REPO`` at them, the way the mode
resolves bindings and verifiers.
"""

from __future__ import annotations

import importlib.util
import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT / "ops" / "autonomy") not in sys.path:
    sys.path.insert(0, str(ROOT / "ops" / "autonomy"))
import projection_mode as pm  # noqa: E402

_SPEC = importlib.util.spec_from_file_location(
    "projection_verdict_reuse", ROOT / "ops" / "scripts" / "projection_verdict_reuse.py"
)
assert _SPEC is not None and _SPEC.loader is not None
reuse = importlib.util.module_from_spec(_SPEC)
sys.modules[_SPEC.name] = reuse
_SPEC.loader.exec_module(reuse)

ADMITTED = "ADMITTED_AND_CURRENT"
MODES = ("cto", "architect", "planner")


def git(root: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(root), *args], check=True, capture_output=True, text=True
    ).stdout.strip()


def advance(authority: Path, message: str) -> str:
    (authority / "law.txt").write_text(message)
    git(authority, "add", "-A")
    git(authority, "-c", "user.email=t@example.com", "-c", "user.name=t", "commit", "-qm", message)
    git(authority, "update-ref", "refs/remotes/origin/main", "HEAD")
    return git(authority, "rev-parse", "HEAD")


@pytest.fixture
def authority(tmp_path: Path) -> Path:
    root = tmp_path / "authority"
    root.mkdir()
    git(root, "init", "-q")
    advance(root, "law v1")
    return root


class CountingVerify:
    """Deterministic stand-in for ``run_verifier``: the verdict is a function of the binding."""

    def __init__(self, blocked: frozenset[str] = frozenset()) -> None:
        self.calls: list[str] = []
        self.blocked = blocked

    def __call__(self, binding: Path, authority_root: Path | None) -> dict[str, Any]:
        self.calls.append(binding.stem)
        if binding.stem in self.blocked:
            return {"status": "BLOCKED", "reason": f"fixture {binding.stem}"}
        return {"status": ADMITTED, "reason": f"fixture {binding.stem}"}


def _bundle(root: Path, name: str, composition: str) -> None:
    bundle = root / f"generated/governance/{name}"
    (bundle / "projections").mkdir(parents=True)
    lock = {"composed": {"composition_digest": composition}, "components": []}
    (bundle / "bundle.lock.json").write_text(json.dumps(lock))
    (bundle / "composed.json").write_text('{"composed": true}')
    (bundle / "projections/a.projection.json").write_text(json.dumps({"payload": name}))
    binding = {
        "input": {
            "authority": {"projection_profile_ref": f"l9.projection/{name}@1"},
            "bundle": {"path": f"generated/governance/{name}", "lock": "bundle.lock.json"},
            "verifier": "skills/v/scripts/verify.py",
            "shared_verifier": "skills/core/scripts/shared.py",
        }
    }
    path = root / f"governance/projection-bindings/{name}.yaml"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(binding))


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A repository with two bindings whose locks carry the SAME composition digest."""
    root = tmp_path / "repo"
    for rel in (
        "skills/v/scripts/verify.py",
        "skills/core/scripts/shared.py",
        "tools/authority/verify_coding_projection.py",
        "skills/l9-coding-agent/scripts/verify_canonical_binding.py",
        "skills/l9-coding-agent/scripts/selector_parity.json",
    ):
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text("# verifier v1\n")
    _bundle(root, "x", "sha256:shared-composition")
    _bundle(root, "y", "sha256:shared-composition")
    monkeypatch.setattr(pm, "REPO", root)
    return root


def binding(repo: Path, name: str = "x") -> Path:
    return repo / f"governance/projection-bindings/{name}.yaml"


# --- 1. a cold run verifies --------------------------------------------------------------


def test_1_cold_run_verifies(repo: Path, authority: Path) -> None:
    fake = CountingVerify()
    memo = reuse.VerdictMemo()
    verdict = memo.wrap("cto", fake)(binding(repo), authority)
    assert verdict == {"status": ADMITTED, "reason": "fixture x"}
    assert fake.calls == ["x"]
    assert memo.tally() == {"cold": 1}


# --- 2. reuse only on the exact-input key ------------------------------------------------


def test_2_identical_inputs_in_the_same_mode_are_reused(repo: Path, authority: Path) -> None:
    fake = CountingVerify()
    memo = reuse.VerdictMemo()
    verify = memo.wrap("cto", fake)
    first, second = verify(binding(repo), authority), verify(binding(repo), authority)
    assert first == second
    assert fake.calls == ["x"]
    assert memo.tally() == {"cold": 1, "reused": 1}


def test_2_a_composition_digest_match_alone_is_never_reused(repo: Path, authority: Path) -> None:
    lock = "generated/governance/{}/bundle.lock.json"
    digest = [
        json.loads((repo / lock.format(n)).read_text())["composed"]["composition_digest"]
        for n in ("x", "y")
    ]
    assert digest[0] == digest[1]  # same composition digest, different component content
    fake = CountingVerify()
    memo = reuse.VerdictMemo()
    verify = memo.wrap("cto", fake)
    verify(binding(repo, "x"), authority)
    verify(binding(repo, "y"), authority)
    assert fake.calls == ["x", "y"]
    assert memo.tally() == {"cold": 2}


def test_2_a_changed_component_under_an_unchanged_lock_is_not_reused(
    repo: Path, authority: Path
) -> None:
    fake = CountingVerify()
    memo = reuse.VerdictMemo()
    verify = memo.wrap("cto", fake)
    verify(binding(repo), authority)
    (repo / "generated/governance/x/projections/a.projection.json").write_text('{"p": 2}')
    verify(binding(repo), authority)
    assert fake.calls == ["x", "x"]


def test_2_another_mode_is_not_reused(repo: Path, authority: Path) -> None:
    fake = CountingVerify()
    memo = reuse.VerdictMemo()
    memo.wrap("cto", fake)(binding(repo), authority)
    memo.wrap("architect", fake)(binding(repo), authority)
    assert fake.calls == ["x", "x"]


def test_2_another_verifier_callable_is_not_reused(repo: Path, authority: Path) -> None:
    one, two = CountingVerify(), CountingVerify(blocked=frozenset({"x"}))
    memo = reuse.VerdictMemo()
    memo.wrap("cto", one)(binding(repo), authority)
    assert memo.wrap("cto", two)(binding(repo), authority)["status"] == "BLOCKED"
    assert two.calls == ["x"]


def test_2_the_key_names_every_exact_input(repo: Path, authority: Path) -> None:
    key = reuse.reuse_key(binding(repo), authority, "planner", CountingVerify())
    assert key is not None
    assert key["mode"] == "planner"
    assert key["authority_revision"] == git(authority, "rev-parse", "refs/remotes/origin/main")
    assert set(key["binding"]) == {"governance/projection-bindings/x.yaml"}
    assert set(key["bundle"]) == {
        "generated/governance/x/bundle.lock.json",
        "generated/governance/x/composed.json",
        "generated/governance/x/projections/a.projection.json",
    }
    assert set(key["verifier_code"]) == {
        "skills/v/scripts/verify.py",
        "skills/core/scripts/shared.py",
        "tools/authority/verify_coding_projection.py",
        "skills/l9-coding-agent/scripts/verify_canonical_binding.py",
        "skills/l9-coding-agent/scripts/selector_parity.json",
        Path(pm.__file__).resolve().as_posix(),
    }
    assert "composition_digest" not in json.dumps(sorted(key))


# --- 3. a relevant change invalidates ----------------------------------------------------


@pytest.mark.parametrize(
    "change",
    [
        "component",
        "lock",
        "composed_view",
        "added_file",
        "verifier",
        "shared_verifier",
        "binding",
        "authority_revision",
        "verifier_sibling",
        "core_verifier",
        "core_fixture",
        "runner_helper",
    ],
)
def test_3_a_relevant_change_invalidates(repo: Path, authority: Path, change: str) -> None:
    fake = CountingVerify()
    memo = reuse.VerdictMemo()
    verify = memo.wrap("cto", fake)
    verify(binding(repo), authority)
    bundle = repo / "generated/governance/x"
    edits = {
        "component": lambda: (bundle / "projections/a.projection.json").write_text("{}"),
        "lock": lambda: (bundle / "bundle.lock.json").write_text("{}"),
        "composed_view": lambda: (bundle / "composed.json").write_text("{}"),
        "added_file": lambda: (bundle / "projections/b.projection.json").write_text("{}"),
        "verifier": lambda: (repo / "skills/v/scripts/verify.py").write_text("# v2\n"),
        "shared_verifier": lambda: (repo / "skills/core/scripts/shared.py").write_text("# v2\n"),
        "binding": lambda: binding(repo).write_text(binding(repo).read_text() + "\n# edit\n"),
        "authority_revision": lambda: advance(authority, "law v2"),
        # Transitive verifier inputs (PR #1515 review): code and data a verification executes
        # beyond the files the binding declares.
        "verifier_sibling": lambda: (repo / "skills/v/scripts/helper.py").write_text("x = 1\n"),
        "core_verifier": lambda: (
            repo / "skills/l9-coding-agent/scripts/verify_canonical_binding.py"
        ).write_text("# core v2\n"),
        "core_fixture": lambda: (
            repo / "skills/l9-coding-agent/scripts/selector_parity.json"
        ).write_text('{"cases": []}'),
        "runner_helper": lambda: (repo / "tools/authority/verify_coding_projection.py").write_text(
            "# helper v2\n"
        ),
    }
    edits[change]()
    verify(binding(repo), authority)
    assert fake.calls == ["x", "x"]
    assert memo.tally() == {"cold": 2}


@pytest.mark.parametrize(
    "missing",
    [
        "skills/v/scripts/verify.py",
        "skills/l9-coding-agent/scripts",
        "tools/authority",
    ],
)
def test_3_unprovable_verifier_code_declines_reuse(
    repo: Path, authority: Path, missing: str
) -> None:
    target = repo / missing
    if target.is_dir():
        shutil.rmtree(target)
    else:
        target.unlink()
    fake = CountingVerify()
    memo = reuse.VerdictMemo()
    verify = memo.wrap("cto", fake)
    verify(binding(repo), authority)
    verify(binding(repo), authority)
    assert fake.calls == ["x", "x"]
    assert memo.tally() == {"unkeyed": 2}


def test_3_a_non_admitted_verdict_is_never_reused(repo: Path, authority: Path) -> None:
    fake = CountingVerify(blocked=frozenset({"x"}))
    memo = reuse.VerdictMemo()
    verify = memo.wrap("cto", fake)
    verify(binding(repo), authority)
    verify(binding(repo), authority)
    assert fake.calls == ["x", "x"]
    assert memo.tally() == {"cold_not_stored": 2}


def test_3_no_authority_revision_means_no_reuse(repo: Path) -> None:
    fake = CountingVerify()
    memo = reuse.VerdictMemo()
    verify = memo.wrap("cto", fake)
    verify(binding(repo), None)
    verify(binding(repo), None)
    assert fake.calls == ["x", "x"]
    assert memo.tally() == {"unkeyed": 2}


def test_3_inputs_moving_during_verification_are_not_stored(repo: Path, authority: Path) -> None:
    component = repo / "generated/governance/x/projections/a.projection.json"

    class MovingVerify(CountingVerify):
        def __call__(self, binding: Path, authority_root: Path | None) -> dict[str, Any]:
            component.write_text(json.dumps({"call": len(self.calls)}))
            return super().__call__(binding, authority_root)

    fake = MovingVerify()
    memo = reuse.VerdictMemo()
    verify = memo.wrap("cto", fake)
    verify(binding(repo), authority)
    verify(binding(repo), authority)
    assert fake.calls == ["x", "x"]
    assert memo.tally() == {"cold_not_stored": 2}


# --- 4. a corrupted or tampered stored verdict is refused --------------------------------


@pytest.mark.parametrize("tamper", ["verdict", "seal", "key", "corrupted"])
def test_4_a_tampered_entry_is_refused_and_verification_reruns(
    repo: Path, authority: Path, tamper: str
) -> None:
    fake = CountingVerify()
    memo = reuse.VerdictMemo()
    verify = memo.wrap("cto", fake)
    verify(binding(repo), authority)
    [digest] = list(memo._entries)
    entry = memo._entries[digest]
    if tamper == "verdict":
        entry["verdict"]["status"] = "FORGED"
    elif tamper == "seal":
        entry["seal"] = "0" * 64
    elif tamper == "key":
        entry["key"]["mode"] = "architect"
    else:
        memo._entries[digest] = "corrupted"
    assert verify(binding(repo), authority) == {"status": ADMITTED, "reason": "fixture x"}
    assert fake.calls == ["x", "x"]
    assert memo.tally() == {"cold": 2, "refused_tampered": 1}


def test_4_a_verdict_resealed_without_this_runs_secret_is_refused(
    repo: Path, authority: Path
) -> None:
    fake = CountingVerify()
    memo = reuse.VerdictMemo()
    verify = memo.wrap("cto", fake)
    verify(binding(repo), authority)
    [digest] = list(memo._entries)
    forged = {"status": ADMITTED, "reason": "forged"}
    memo._entries[digest]["verdict"] = forged
    memo._entries[digest]["seal"] = reuse.VerdictMemo()._seal(digest, forged)
    assert verify(binding(repo), authority)["reason"] == "fixture x"
    assert memo.tally() == {"cold": 2, "refused_tampered": 1}


def test_4_a_reused_verdict_is_a_copy(repo: Path, authority: Path) -> None:
    memo = reuse.VerdictMemo()
    verify = memo.wrap("cto", CountingVerify())
    verify(binding(repo), authority)["status"] = "MUTATED_BY_CALLER"
    assert verify(binding(repo), authority)["status"] == ADMITTED


def test_4_separate_runs_share_nothing(repo: Path, authority: Path) -> None:
    fake = CountingVerify()
    reuse.VerdictMemo().wrap("cto", fake)(binding(repo), authority)
    reuse.VerdictMemo().wrap("cto", fake)(binding(repo), authority)
    assert fake.calls == ["x", "x"]


# --- 5. byte-identical decisions with reuse on and off -----------------------------------


def _request_all(workspace: Path) -> None:
    for name in MODES:
        mode = pm.ProjectionMode(name)
        state = mode.state_path(workspace)
        state.parent.mkdir(parents=True, exist_ok=True)
        state.write_text(
            json.dumps(
                {
                    "schema": mode.state_schema,
                    "session_id": "w4-dog-reuse",
                    "contract_digest": pm._digest(mode.contract),
                    "requested_at": "2026-12-04T00:00:00Z",
                }
            )
        )


@pytest.mark.parametrize("blocked", [frozenset(), frozenset({"signals", "governance"})])
def test_5_decisions_are_byte_identical_with_reuse_on_and_off(
    tmp_path: Path, authority: Path, monkeypatch: pytest.MonkeyPatch, blocked: frozenset[str]
) -> None:
    monkeypatch.setattr(pm, "resolve_authority", lambda *_a: authority)
    workspace = tmp_path / "workspace"
    _request_all(workspace)

    def run(memo: Any, fake: CountingVerify) -> bytes:
        reports = [
            pm.ProjectionMode(name).evaluate(
                workspace,
                verify=memo.wrap(name, fake) if memo else fake,
                session_id="w4-dog-reuse",
            )
            for _round in range(2)
            for name in MODES
        ]
        return json.dumps(reports, sort_keys=True).encode()

    off_fake, on_fake = CountingVerify(blocked), CountingVerify(blocked)
    memo = reuse.VerdictMemo()
    off, on = run(None, off_fake), run(memo, on_fake)
    assert on == off
    expected = "BLOCKED" if blocked else "ACTIVE"
    assert [r["mode"] for r in json.loads(off)] == [expected] * 6
    tally = memo.tally()
    assert tally["reused"] > 0
    assert len(on_fake.calls) == len(off_fake.calls) - tally["reused"]
    assert "refused_tampered" not in tally


def _request_mode(workspace: Path, name: str) -> None:
    mode = pm.ProjectionMode(name)
    state = mode.state_path(workspace)
    state.parent.mkdir(parents=True, exist_ok=True)
    state.write_text(
        json.dumps(
            {
                "schema": mode.state_schema,
                "session_id": "w4-dog-reuse",
                "contract_digest": pm._digest(mode.contract),
                "requested_at": "2026-12-13T00:00:00Z",
            }
        )
    )


def test_evaluate_reuses_a_repeated_binding_in_one_evaluation(
    tmp_path: Path, authority: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Contract validation rejects a duplicate selection ref, so the fixture presents the
    # same binding to the evaluation loop twice after the contract has loaded.
    monkeypatch.setattr(pm, "resolve_authority", lambda *_a: authority)
    workspace = tmp_path / "workspace"
    _request_mode(workspace, "coding-agent")
    original = pm.ProjectionMode.load_contract

    def repeated(self: pm.ProjectionMode, path: Path | None = None) -> dict[str, Any]:
        doc = original(self, path)
        projections = [dict(entry) for entry in doc["selection"]["projections"]]
        projections.append(dict(projections[0]))
        return {**doc, "selection": {**doc["selection"], "projections": projections}}

    monkeypatch.setattr(pm.ProjectionMode, "load_contract", repeated)
    fake = CountingVerify()
    report = pm.ProjectionMode("coding-agent").evaluate(
        workspace, verify=fake, session_id="w4-dog-reuse"
    )
    assert report["mode"] == "ACTIVE"
    assert fake.calls == ["coding-agent-execution"]
    assert [item["status"] for item in report["projections"]] == [ADMITTED, ADMITTED]


def test_evaluate_keeps_the_decision_for_distinct_bindings(
    tmp_path: Path, authority: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(pm, "resolve_authority", lambda *_a: authority)
    workspace = tmp_path / "workspace"
    _request_mode(workspace, "architect")
    selected = pm.ProjectionMode("architect").load_contract()["selection"]["projections"]
    fake = CountingVerify()
    report = pm.ProjectionMode("architect").evaluate(
        workspace, verify=fake, session_id="w4-dog-reuse"
    )
    assert report["mode"] == "ACTIVE"
    assert len(fake.calls) == len(selected)
    assert [item["status"] for item in report["projections"]] == [ADMITTED] * len(selected)

    blocked_workspace = tmp_path / "blocked"
    _request_mode(blocked_workspace, "architect")
    blocked_stem = Path(selected[0]["binding"]).stem
    blocked = CountingVerify(frozenset({blocked_stem}))
    blocked_report = pm.ProjectionMode("architect").evaluate(
        blocked_workspace, verify=blocked, session_id="w4-dog-reuse"
    )
    assert blocked_report["mode"] == "BLOCKED"
    assert len(blocked.calls) == len(selected)


#: Definitions lane A1 (conformance-auditor-2026-12-08) had to change to add the auditor launch
#: role, and the ones it added. B9 (MODE.yaml invariants.spec_self_check): the whole-file guard
#: forbade the change that lane's spec requires, so it narrows to every other definition. The
#: launch output of the coding-agent and cto roles stays pinned to origin/main by
#: test_cto_mode_launch_spec_auditor_role.py
#: (test_coding_agent_and_cto_specs_are_byte_identical_to_origin_main).
A1_CHANGED = frozenset(
    {"check_operating_protocol", "build_launch_spec", "LAUNCH_ROLES", "ProjectionMode._parser"}
)
A1_ADDED = frozenset(
    {
        "ROLE_AUDITOR",
        "AUDITOR_PROMPT_REQUIRED",
        "AUDITOR_PROMPT_WRONG_ROLE",
        "check_auditor_system_prompt",
        "render_auditor_prompt",
    }
)


#: Definitions lane PUBLISH-REMEDIATE-ON (cg-consolidation-12-11; operator rulings M-DIR-CG-61
#: and M-ANS-CG-63) had to change so the contract child prompt requires PR_REMEDIATE=1 make pr
#: and refuses any other value, and the ones it added. Same B9 narrowing as A1: every other
#: definition stays pinned to the merge base.
REMEDIATE_ON_CHANGED = frozenset({"CHILD_PROMPT_REQUIRED", "check_child_system_prompt"})
REMEDIATE_ON_ADDED = frozenset(
    {"CHILD_PROMPT_REMEDIATE_NOT_ON", "<stmt Import(names=[alias(name='re')])>"}
)

#: Connecting the existing verdict memo changes only the evaluation entry and the loader
#: that evaluation uses. Every other definition stays pinned to the merge base.
REUSE_WIRE_CHANGED = frozenset({"ProjectionMode.evaluate"})
REUSE_WIRE_ADDED = frozenset({"_REUSE_MODULE", "_verdict_reuse", "_evaluation_verify"})


def _definitions(source: str) -> dict[str, str]:
    """Every top-level function, class method and assigned name, by its AST dump."""
    import ast  # noqa: PLC0415

    found: dict[str, str] = {}
    for node in ast.parse(source).body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            found[node.name] = ast.dump(node)
        elif isinstance(node, ast.ClassDef):
            body = [
                n for n in node.body if not isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
            ]
            found[node.name] = ast.dump(ast.ClassDef(**{**node.__dict__, "body": body}))
            for item in node.body:
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    found[f"{node.name}.{item.name}"] = ast.dump(item)
        elif isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            for target in targets:
                if isinstance(target, ast.Name):
                    found[target.id] = ast.dump(node)
        else:
            found[f"<stmt {ast.dump(node)}>"] = ast.dump(node)
    return found


def test_5_projection_mode_itself_is_unchanged() -> None:
    # Reuse plugs in through evaluate's existing ``verify`` parameter. Every definition of
    # projection_mode.py stays identical to the merge base, except the A1 auditor launch role,
    # the publish-remediation prompt, and the evaluation wiring named above.
    base = subprocess.run(
        ["git", "-C", str(ROOT), "merge-base", "HEAD", "origin/main"],
        capture_output=True,
        text=True,
        check=False,
    ).stdout.strip()
    if not base:
        pytest.skip("origin/main is not available in this checkout")
    then = subprocess.run(
        ["git", "-C", str(ROOT), "show", f"{base}:ops/autonomy/projection_mode.py"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    now = (ROOT / "ops" / "autonomy" / "projection_mode.py").read_text("utf-8")
    assert _unexpected_changes(then, now) == []


def _unexpected_changes(then_source: str, now_source: str) -> list[str]:
    """Every definition changed, removed or added outside the named A1 and
    PUBLISH-REMEDIATE-ON sets."""
    then, now = _definitions(then_source), _definitions(now_source)
    changed = {name for name in then.keys() & now.keys() if then[name] != now[name]}
    allowed_changed = A1_CHANGED | REMEDIATE_ON_CHANGED | REUSE_WIRE_CHANGED
    allowed_added = A1_ADDED | REMEDIATE_ON_ADDED | REUSE_WIRE_ADDED
    return sorted(
        [f"changed {name}" for name in changed - allowed_changed]
        + [f"removed {name}" for name in then.keys() - now.keys()]
        + [f"added {name}" for name in now.keys() - then.keys() - allowed_added]
    )


_PM_SOURCE = (ROOT / "ops" / "autonomy" / "projection_mode.py").read_text("utf-8")


@pytest.mark.parametrize(
    ("old", "new", "finding"),
    [
        # a method body outside the A1 set (the reuse path: evaluate's verify parameter)
        ("    def evaluate(", "    def evaluate_renamed(", "removed ProjectionMode.evaluate"),
        (
            'LAUNCH_SPEC_SCHEMA = "l9.cto-child-launch-spec/v1"',
            'LAUNCH_SPEC_SCHEMA = "l9.cto-child-launch-spec/v2"',
            "changed LAUNCH_SPEC_SCHEMA",
        ),
        (
            "def render_child_prompt(",
            "def _extra_helper() -> None:\n    return None\n\n\ndef render_child_prompt(",
            "added _extra_helper",
        ),
        (
            '        raise ContractError("CHILD_SYSTEM_PROMPT_UNDECLARED")',
            '        raise ContractError("CHILD_PROMPT_UNDECLARED")',
            "changed render_child_prompt",
        ),
    ],
)
def test_5_narrowed_guard_still_fails_outside_the_a1_set(old: str, new: str, finding: str) -> None:
    # CTO ANSWER M-A1-4 (B9 ruling, option a): the narrowed guard must still catch any change
    # outside the named A1 definitions.
    assert _PM_SOURCE.count(old) == 1, old
    assert finding in _unexpected_changes(_PM_SOURCE, _PM_SOURCE.replace(old, new))


def test_5_narrowed_guard_allows_only_the_a1_set() -> None:
    assert _unexpected_changes(_PM_SOURCE, _PM_SOURCE) == []
    edited = _PM_SOURCE.replace(
        "LAUNCH_ROLES = (ROLE_CODING_AGENT, ROLE_CTO, ROLE_AUDITOR)",
        "LAUNCH_ROLES = (ROLE_CTO, ROLE_CODING_AGENT, ROLE_AUDITOR)",
    )
    assert edited != _PM_SOURCE
    assert _unexpected_changes(_PM_SOURCE, edited) == []
