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
``ProjectionMode.evaluate`` through its existing ``verify`` parameter, so
``ops/autonomy/projection_mode.py`` is not changed. The underlying verifier is a deterministic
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
        # the file defining the verifier callable (CountingVerify, this test module)
        Path(__file__).resolve().as_posix(),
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

#: Definitions lane LCTO-FAST-LOAD (operator decision 2026-12-14, taking the cross-run
#: persistence option CG-D28 logged: "it should run once then load the projections") had to
#: change so the CLI evaluates through ``PersistentVerdictStore`` and runs the independent
#: verifiers concurrently, and the ones it added. Same B9 narrowing: every other definition
#: stays pinned to the merge base.
VERDICT_STORE_CHANGED = frozenset({"ProjectionMode.evaluate", "ProjectionMode.main"})
VERDICT_STORE_ADDED = frozenset(
    {
        "_verdict_store",
        "<stmt ImportFrom(module='concurrent.futures', names=[alias(name='ThreadPoolExecutor')], "
        "level=0)>",
    }
)

#: Definitions the 2026-12-18 CTO cap pin had to change so the reporting prompt
#: can say "at most five coding agents" (operator decisions D-1 and D-7). Same
#: B9 narrowing: every other definition stays pinned to the merge base.
CAP_PIN_CHANGED = frozenset({"REPORTING_CTO_PROMPT_REQUIRED"})

#: ADR-0065 (operator directive 2026-12-26): a bundle that is only behind a newer release stays
#: loadable at the release before. Same B9 narrowing: ``evaluate`` (named above) asks through
#: ``loadable_verdict``; ``run_verifier`` and every other definition stay pinned. The module
#: docstring states when a mode is ACTIVE, so it changed with the rule.
PRIOR_RELEASE_CHANGED = frozenset({"<module docstring>"})
PRIOR_RELEASE_ADDED = frozenset(
    {"ADMITTED_PRIOR_RELEASE", "LOADABLE", "_bundle_revision", "loadable_verdict"}
)


#: Lane WIRE-LAUNCH (CTO ASSIGN AD-S5, 2026-12-31): a launched CTO's spec carries its
#: registration command as the seed prompt. ``build_launch_spec`` is named above. Same B9
#: narrowing: every other definition stays pinned to the merge base.
CTO_SEED_ADDED = frozenset({"REPORTING_CTO_ASSIGNMENT_NOTE", "reporting_cto_seed"})


def _definitions(source: str) -> dict[str, str]:
    """Every top-level function, class method and assigned name, by its AST dump."""
    import ast  # noqa: PLC0415

    found: dict[str, str] = {}
    module = ast.parse(source)
    for node in module.body:
        if node is module.body[0] and ast.get_docstring(module) is not None:
            found["<module docstring>"] = ast.dump(node)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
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
    # projection_mode.py stays identical to the merge base, so /lcto and every CLI call are
    # untouched (the pec-hardening L4-P0 guard in test_lcto_pec_mode.py asserts the same file),
    # except the A1 auditor launch role named above (B9).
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
    allowed_changed = (
        A1_CHANGED
        | REMEDIATE_ON_CHANGED
        | VERDICT_STORE_CHANGED
        | CAP_PIN_CHANGED
        | PRIOR_RELEASE_CHANGED
    )
    allowed_added = (
        A1_ADDED | REMEDIATE_ON_ADDED | VERDICT_STORE_ADDED | PRIOR_RELEASE_ADDED | CTO_SEED_ADDED
    )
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


# --- 6. cross-run persistence (LCTO-FAST-LOAD, operator decision 2026-12-14) ---------------


def test_6_a_later_run_loads_the_stored_verdict(
    repo: Path, authority: Path, tmp_path: Path
) -> None:
    fake = CountingVerify()
    first = reuse.PersistentVerdictStore(tmp_path / "store")
    assert first.wrap(fake)(binding(repo), authority)["status"] == ADMITTED
    second = reuse.PersistentVerdictStore(tmp_path / "store")
    assert second.wrap(fake)(binding(repo), authority) == {
        "status": ADMITTED,
        "reason": "fixture x",
    }
    assert fake.calls == ["x"]
    assert (first.tally(), second.tally()) == ({"cold": 1}, {"reused": 1})


@pytest.mark.parametrize("change", ["bundle", "binding", "verifier", "authority"])
def test_6_a_changed_input_verifies_again(
    repo: Path, authority: Path, tmp_path: Path, change: str
) -> None:
    fake = CountingVerify()
    reuse.PersistentVerdictStore(tmp_path / "store").wrap(fake)(binding(repo), authority)
    if change == "bundle":
        (repo / "generated/governance/x/projections/a.projection.json").write_text("{}")
    elif change == "binding":
        binding(repo).write_text(binding(repo).read_text() + "# edited\n")
    elif change == "verifier":
        (repo / "skills/v/scripts/verify.py").write_text("# verifier v2\n")
    else:
        advance(authority, "law v2")
    later = reuse.PersistentVerdictStore(tmp_path / "store")
    later.wrap(fake)(binding(repo), authority)
    assert fake.calls == ["x", "x"]
    assert later.tally() == {"cold": 1}


def test_6_a_non_admitted_verdict_is_never_stored(
    repo: Path, authority: Path, tmp_path: Path
) -> None:
    fake = CountingVerify(blocked=frozenset({"x"}))
    for _run in range(2):
        store = reuse.PersistentVerdictStore(tmp_path / "store")
        assert store.wrap(fake)(binding(repo), authority)["status"] == "BLOCKED"
        assert store.tally() == {"cold_not_stored": 1}
    assert fake.calls == ["x", "x"]
    assert not list((tmp_path / "store").glob("*.json"))


@pytest.mark.parametrize("forgery", ["edited_verdict", "foreign_secret", "garbage"])
def test_6_a_tampered_entry_is_refused_and_verification_reruns(
    repo: Path, authority: Path, tmp_path: Path, forgery: str
) -> None:
    fake = CountingVerify()
    reuse.PersistentVerdictStore(tmp_path / "store").wrap(fake)(binding(repo), authority)
    [entry_path] = list((tmp_path / "store").glob("*.json"))
    entry = json.loads(entry_path.read_text())
    if forgery == "edited_verdict":
        entry["verdict"]["reason"] = "forged"
        entry_path.write_text(json.dumps(entry))
    elif forgery == "foreign_secret":
        entry["verdict"]["reason"] = "forged"
        entry["seal"] = reuse.PersistentVerdictStore._seal(
            b"0" * 64, "sha256:" + entry_path.stem, entry["verdict"]
        )
        entry_path.write_text(json.dumps(entry))
    else:
        entry_path.write_text("not json")
    later = reuse.PersistentVerdictStore(tmp_path / "store")
    assert later.wrap(fake)(binding(repo), authority) == {
        "status": ADMITTED,
        "reason": "fixture x",
    }
    assert fake.calls == ["x", "x"]
    assert later.tally() == {"cold": 1, "refused_tampered": 1}
    assert json.loads(entry_path.read_text())["verdict"]["reason"] == "fixture x"


def test_6_the_seal_key_is_private(repo: Path, authority: Path, tmp_path: Path) -> None:
    reuse.PersistentVerdictStore(tmp_path / "store").wrap(CountingVerify())(
        binding(repo), authority
    )
    assert ((tmp_path / "store" / ".seal-key").stat().st_mode & 0o777) == 0o600


def test_6_an_unwritable_store_never_blocks(repo: Path, authority: Path, tmp_path: Path) -> None:
    blocker = tmp_path / "file"
    blocker.write_text("")
    fake = CountingVerify()
    store = reuse.PersistentVerdictStore(blocker / "store")
    assert store.wrap(fake)(binding(repo), authority)["status"] == ADMITTED
    assert store.tally() == {"unkeyed": 1}


def test_6_the_store_location_and_switch(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(reuse.STORE_ENV, raising=False)
    assert reuse.default_store_dir() == Path.home() / ".l9" / "projection-verdicts"
    monkeypatch.setenv(reuse.STORE_ENV, str(tmp_path / "s"))
    assert reuse.default_store_dir() == tmp_path / "s"
    for off in ("0", "off", "false"):
        monkeypatch.setenv(reuse.STORE_ENV, off)
        assert reuse.default_store_dir() is None
        assert pm._verdict_store() is None


@pytest.mark.parametrize("blocked", [frozenset(), frozenset({"signals", "governance"})])
def test_6_decisions_are_byte_identical_with_the_store_on_and_off(
    tmp_path: Path, authority: Path, monkeypatch: pytest.MonkeyPatch, blocked: frozenset[str]
) -> None:
    monkeypatch.setattr(pm, "resolve_authority", lambda *_a: authority)
    workspace = tmp_path / "workspace"
    _request_all(workspace)

    def run(store_dir: Path | None, fake: CountingVerify) -> bytes:
        reports = [
            pm.ProjectionMode(name).evaluate(
                workspace,
                verify=fake,
                session_id="w4-dog-reuse",
                verdict_store=reuse.PersistentVerdictStore(store_dir) if store_dir else None,
                parallel=True,
            )
            for _round in range(2)
            for name in MODES
        ]
        return json.dumps(reports, sort_keys=True).encode()

    off_fake, on_fake = CountingVerify(blocked), CountingVerify(blocked)
    off, on = run(None, off_fake), run(tmp_path / "store", on_fake)
    assert on == off
    # Every admitted binding is verified once across all runs and modes; blocked ones each time.
    admitted_calls = [c for c in on_fake.calls if c not in blocked]
    assert len(admitted_calls) == len(set(admitted_calls))
    # Verifiers run concurrently, so call order is not deterministic; the counts are.
    assert sorted(c for c in on_fake.calls if c in blocked) == sorted(
        c for c in off_fake.calls if c in blocked
    )


def test_6_verifiers_run_concurrently(
    tmp_path: Path, authority: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import threading  # noqa: PLC0415

    monkeypatch.setattr(pm, "resolve_authority", lambda *_a: authority)
    workspace = tmp_path / "workspace"
    _request_all(workspace)
    mode = pm.ProjectionMode("cto")
    count = len(mode.load_contract()["selection"]["projections"])
    assert count > 1
    barrier = threading.Barrier(count, timeout=30)

    def verify(binding_path: Path, _root: Path | None) -> dict[str, Any]:
        barrier.wait()  # breaks (BrokenBarrierError) unless every verifier is in flight at once
        return {"status": ADMITTED, "reason": binding_path.stem}

    report = mode.evaluate(workspace, verify=verify, session_id="w4-dog-reuse", parallel=True)
    assert report["mode"] == "ACTIVE"
    contract = mode.load_contract()["selection"]["projections"]
    assert [p["ref"] for p in report["projections"]] == [e["ref"] for e in contract]


def test_6_an_edited_in_process_verifier_verifies_again(
    repo: Path, authority: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # A mode may supply its own in-process verifier (auditor_mode.verify); the declared
    # verifier directories do not cover it, so its defining source is part of the key.
    # No cached bytecode: an edit within the same second and size would otherwise reload
    # the stale .pyc and run the old verifier.
    monkeypatch.setattr(sys, "dont_write_bytecode", True)
    module_path = tmp_path / "mode_verifier.py"
    calls: list[str] = []

    def load() -> Any:
        spec = importlib.util.spec_from_file_location("mode_verifier", module_path)
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        module.CALLS = calls
        return module.verify

    body = (
        "CALLS = []\n\n\ndef verify(binding, authority_root):\n"
        "    CALLS.append(binding.stem)\n"
        "    return {'status': 'ADMITTED_AND_CURRENT', 'reason': '%s'}\n"
    )
    module_path.write_text(body % "v1")
    reuse.PersistentVerdictStore(tmp_path / "store").wrap(load())(binding(repo), authority)
    again = reuse.PersistentVerdictStore(tmp_path / "store")
    assert again.wrap(load())(binding(repo), authority)["reason"] == "v1"
    assert again.tally() == {"reused": 1}
    module_path.write_text(body % "version-2")
    edited = reuse.PersistentVerdictStore(tmp_path / "store")
    assert edited.wrap(load())(binding(repo), authority)["reason"] == "version-2"
    assert edited.tally() == {"cold": 1}
    assert calls == ["x", "x"]


def test_6_library_evaluation_stays_serial_and_ordered(
    tmp_path: Path, authority: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Only the CLI opts into concurrency; a library caller sees main's serial behaviour.
    monkeypatch.setattr(pm, "resolve_authority", lambda *_a: authority)
    workspace = tmp_path / "workspace"
    _request_all(workspace)
    mode = pm.ProjectionMode("cto")
    fake = CountingVerify()
    assert mode.evaluate(workspace, verify=fake, session_id="w4-dog-reuse")["mode"] == "ACTIVE"
    contract = mode.load_contract()["selection"]["projections"]
    assert fake.calls == [Path(e["binding"]).stem for e in contract]


def test_6_concurrent_first_use_shares_one_seal_key(
    repo: Path, authority: Path, tmp_path: Path
) -> None:
    import threading  # noqa: PLC0415

    store = reuse.PersistentVerdictStore(tmp_path / "store")
    start = threading.Barrier(16, timeout=30)
    secrets_seen: list[bytes | None] = []

    def first_use() -> None:
        start.wait()
        secrets_seen.append(store._secret())

    threads = [threading.Thread(target=first_use) for _ in range(16)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert len(secrets_seen) == 16
    assert None not in secrets_seen
    assert len(set(secrets_seen)) == 1
    assert sorted(p.name for p in (tmp_path / "store").iterdir()) == [".seal-key"]
