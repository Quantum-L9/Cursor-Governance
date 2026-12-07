"""Lane P2-C: per-task publication, a self-resolved integration worktree, the
integration source record, and campaigns stacked on an open pull request.

Spec: docs/campaigns/pec-hardening-2026-12/lanes/P2-C.md (ledger C3 #1444, G4d
#1469, H2 #1482, H3 #1485). Every publication here is asserted on the argv and
environment handed to the governance SSOT `make pr`, the only publisher.
"""

from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

import yaml

PE_ROOT = Path(__file__).resolve().parents[2]
TEMPLATE = PE_ROOT / "templates/campaign-source-v2/CAMPAIGN_SOURCE.yaml"
REPO = "Quantum-L9/l9-graphiti-memory"


def _load(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


_publish_tests = _load("p2c_publish_fixture", Path(__file__).with_name("test_campaign_publish.py"))
publish = _publish_tests.publish
AUTHORITY = _publish_tests.AUTHORITY
Fixture = _publish_tests.Fixture
_git = _publish_tests._git
stack_mod = _load("campaign_stack", PE_ROOT / "scripts/campaign_stack.py")
campaign_input = _load("p2c_campaign_input", PE_ROOT / "scripts/campaign_input.py")


class _Recording(Fixture):
    """The publish fixture, also keeping the environment `make pr` was handed."""

    def __init__(self, root: Path, **kwargs: Any) -> None:
        super().__init__(root, **kwargs)
        self.make_envs: list[dict[str, str]] = []
        self.summary_dir: Path | None = None

    def spawn(self, argv, *, timeout, cwd=None, env=None):
        argv = [str(part) for part in argv]
        if argv[0] == "make":
            self.make_envs.append(dict(env or {}))
            if self.summary_dir is not None:
                self.workspace = self.summary_dir
        return super().spawn(argv, timeout=timeout, cwd=cwd, env=env)

    def environ(self) -> dict[str, str]:
        return {"L9_GOVERNANCE_DIR": str(self.ssot), "PATH": "/usr/bin:/bin"}


def _commit(repo: Path, name: str, text: str, message: str) -> str:
    (repo / name).write_text(text, encoding="utf-8")
    _git(repo, "add", name)
    _git(repo, "commit", "-q", "-m", message)
    return _git(repo, "rev-parse", "HEAD")


class _Case(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _refused(self, code: str, call, *args, **kwargs) -> publish.PublicationError:
        with self.assertRaises(publish.PublicationError) as caught:
            call(*args, **kwargs)
        self.assertEqual(caught.exception.code, code, str(caught.exception))
        return caught.exception


# -- spec 2: the publisher resolves programs/<cid>/integration/campaign__<cid> --


class IntegrationWorktreeTests(_Case):
    def _detached_fixture(self) -> _Recording:
        """campaign/demo exists but no worktree has it checked out."""
        fixture = _Recording(self.root)
        _git(fixture.target, "worktree", "remove", "--force", str(fixture.workspace))
        return fixture

    def test_the_canonical_worktree_is_created_when_absent(self) -> None:
        fixture = self._detached_fixture()
        canonical = fixture.pec / "integration" / "campaign__demo"
        fixture.workspace = canonical  # where make pr writes its summary
        record = fixture.run()
        self.assertTrue((canonical / "work.txt").is_file())
        self.assertEqual(fixture.makes()[0][-1], f"WS={canonical.resolve()}")
        self.assertEqual(record["workspace"], str(canonical.resolve()))

    def test_the_canonical_worktree_is_reused(self) -> None:
        fixture = self._detached_fixture()
        canonical = fixture.pec / "integration" / "campaign__demo"
        _git(fixture.target, "worktree", "add", "-q", str(canonical), "campaign/demo")
        fixture.workspace = canonical
        fixture.run()
        self.assertEqual(fixture.makes()[0][-1], f"WS={canonical.resolve()}")

    def test_a_foreign_path_at_the_canonical_location_is_refused_and_kept(self) -> None:
        fixture = self._detached_fixture()
        canonical = fixture.pec / "integration" / "campaign__demo"
        canonical.mkdir(parents=True)
        (canonical / "mine.txt").write_text("not yours\n", encoding="utf-8")
        self._refused("INTEGRATION_WORKTREE_FOREIGN", fixture.run)
        self.assertEqual((canonical / "mine.txt").read_text(), "not yours\n")
        self.assertEqual(fixture.makes(), [])

    def test_a_dirty_canonical_worktree_is_refused(self) -> None:
        fixture = self._detached_fixture()
        canonical = fixture.pec / "integration" / "campaign__demo"
        _git(fixture.target, "worktree", "add", "-q", str(canonical), "campaign/demo")
        (canonical / "work.txt").write_text("unverified\n", encoding="utf-8")
        self._refused("INTEGRATION_TREE_DIRTY", fixture.run)
        self.assertEqual(fixture.makes(), [])

    def test_a_missing_campaign_is_refused(self) -> None:
        fixture = self._detached_fixture()
        _git(fixture.target, "branch", "-D", "campaign/demo")
        self._refused("CAMPAIGN_MISSING", fixture.run)
        fixture = _Recording(self.root / "second")
        fixture.pec = self.root / "second" / "no-such-program"
        self._refused("CAMPAIGN_MISSING", fixture.run)
        self.assertEqual(fixture.makes(), [])


# -- spec 3: the integration branch records and keeps its source ---------------


class IntegrationSourceTests(_Case):
    def test_a_branch_that_left_its_recorded_source_is_refused_naming_both(self) -> None:
        fixture = _Recording(self.root)
        _git(fixture.target, "checkout", "-q", "-b", "elsewhere", "main")
        foreign = _commit(fixture.target, "other.txt", "x\n", "unrelated")
        publish.write_integration_source(
            fixture.pec, branch="campaign/demo", source_ref="elsewhere", source_revision=foreign
        )
        error = self._refused("INTEGRATION_SOURCE_DRIFT", fixture.run)
        self.assertIn(foreign, str(error))
        self.assertIn(_git(fixture.workspace, "rev-parse", "HEAD"), str(error))
        self.assertEqual(fixture.makes(), [])

    def test_an_unrecorded_source_is_refused(self) -> None:
        fixture = _Recording(self.root)
        (fixture.pec / publish.INTEGRATION_SOURCE_RECORD).unlink()
        self._refused("INTEGRATION_SOURCE_UNRECORDED", fixture.run)
        self.assertEqual(fixture.makes(), [])

    def test_a_branch_that_still_descends_from_its_source_publishes(self) -> None:
        fixture = _Recording(self.root)
        record = fixture.run()
        self.assertEqual(record["source_revision"], _git(fixture.target, "rev-parse", "main"))


class IntegrationBranchRecordTests(_Case):
    """run_campaign.ensure_integration_branch writes the record when it creates the branch."""

    def test_creating_the_branch_records_the_commit_it_started_at(self) -> None:
        campaign = _load("p2c_run_campaign", PE_ROOT / "scripts/run_campaign.py")
        fixture = _Recording(self.root)
        _git(fixture.target, "worktree", "remove", "--force", str(fixture.workspace))
        _git(fixture.target, "branch", "-D", "campaign/demo")
        start = _git(fixture.target, "rev-parse", "main")
        pec = self.root / "pec-arm"
        campaign.ensure_integration_branch(
            fixture.target, "demo", expected_revision=start, source_record=pec
        )
        record = publish.read_integration_source(pec, "campaign/demo")
        self.assertEqual(record["source_revision"], start)

    def test_an_existing_branch_is_not_given_a_made_up_source(self) -> None:
        campaign = _load("p2c_run_campaign_existing", PE_ROOT / "scripts/run_campaign.py")
        fixture = _Recording(self.root)
        pec = self.root / "pec-existing"
        campaign.ensure_integration_branch(fixture.target, "demo", source_record=pec)
        self.assertFalse((pec / publish.INTEGRATION_SOURCE_RECORD).exists())


# -- spec 1: one task publishes from its own campaign_sha ----------------------


class TaskPublicationTests(_Case):
    def _two_tasks(self, *, dependent: bool = False) -> tuple[_Recording, str, str]:
        fixture = _Recording(self.root)
        first = _git(fixture.workspace, "rev-parse", "HEAD")  # TASK-001 wrote work.txt
        if dependent:
            second = _commit(fixture.workspace, "work.txt", "verified\nand more\n", "TASK-002")
        else:
            second = _commit(fixture.workspace, "more.txt", "second\n", "TASK-002")
        for task_id, commit in (("TASK-001", first), ("TASK-002", second)):
            self._receipt(fixture, task_id, campaign_sha=commit, commits=[commit])
        return fixture, first, second

    def _receipt(self, fixture: _Recording, task_id: str, *, campaign_sha: str, commits) -> None:
        path = fixture.pec / "receipts" / "integration" / f"{task_id}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(
                {
                    "schema": publish.INTEGRATION_RECEIPT_SCHEMA,
                    "task_id": task_id,
                    "integration_branch": "campaign/demo",
                    "base_sha": _git(fixture.target, "rev-parse", "main"),
                    "candidate_sha": commits[-1] if commits else campaign_sha,
                    "integrated_commits": list(commits),
                    "campaign_sha": campaign_sha,
                }
            ),
            encoding="utf-8",
        )

    def _publish(self, fixture: _Recording, task_id: str) -> dict[str, Any]:
        fixture.summary_dir = fixture.pec / "publish" / task_id
        return publish.publish_task(
            pec_workspace=fixture.pec,
            campaign_id="demo",
            task_id=task_id,
            target=fixture.target,
            blueprint=fixture.blueprint,
            base_ref="origin/main",
            authority=AUTHORITY,
            spawn=fixture.spawn,
            environ=fixture.environ(),
        )

    def test_a_single_task_publishes_from_its_own_campaign_sha(self) -> None:
        fixture, _first, second = self._two_tasks()
        record = self._publish(fixture, "TASK-002")
        tree = (fixture.pec / "publish" / "TASK-002").resolve()
        self.assertEqual(
            fixture.makes(),
            [["make", "-C", str(fixture.ssot.resolve()), "pr", f"WS={tree}"]],
        )
        env = fixture.make_envs[0]
        self.assertEqual(
            (env["PR_BASE"], env["PR_STACK"], env["OPEN_PR"]), ("origin/main", "", "1")
        )
        # Exactly this task's change on the publication base, nothing earlier.
        self.assertTrue((tree / "more.txt").is_file())
        self.assertFalse((tree / "work.txt").exists())
        self.assertEqual(
            _git(tree, "rev-parse", "HEAD~1"), _git(fixture.target, "rev-parse", "main")
        )
        self.assertEqual(record["head_branch"], "pec/demo/task-002")
        self.assertEqual(record["campaign_sha"], second)
        self.assertEqual(record["status"], "published")
        intent = json.loads((tree / ".l9/pr/pr-intent.json").read_text())
        self.assertIn("TASK-002", intent["title"])
        # Idempotent per prepared head.
        self._publish(fixture, "TASK-002")
        self.assertEqual(len(fixture.makes()), 1)

    def test_a_task_whose_campaign_sha_is_not_in_the_integration_branch_is_refused(self) -> None:
        fixture, _first, _second = self._two_tasks()
        _git(fixture.target, "checkout", "-q", "-b", "elsewhere", "main")
        stray = _commit(fixture.target, "stray.txt", "x\n", "never integrated")
        self._receipt(fixture, "TASK-003", campaign_sha=stray, commits=[stray])
        error = self._refused("TASK_NOT_INTEGRATED", self._publish, fixture, "TASK-003")
        self.assertIn(stray, str(error))
        self.assertEqual(fixture.makes(), [])

    def test_a_task_without_an_integration_receipt_is_refused(self) -> None:
        fixture, _first, _second = self._two_tasks()
        self._refused("TASK_NOT_INTEGRATED", self._publish, fixture, "TASK-009")
        self.assertEqual(fixture.makes(), [])

    def test_a_task_that_depends_on_an_earlier_task_is_refused_alone(self) -> None:
        fixture, _first, _second = self._two_tasks(dependent=True)
        self._refused("TASK_NOT_INDEPENDENT", self._publish, fixture, "TASK-002")
        self.assertEqual(fixture.makes(), [])

    def test_a_task_branch_this_publisher_did_not_prepare_is_refused(self) -> None:
        fixture, _first, _second = self._two_tasks()
        _git(fixture.target, "branch", "pec/demo/task-002", "main")
        self._refused("TASK_BRANCH_FOREIGN", self._publish, fixture, "TASK-002")
        self.assertEqual(fixture.makes(), [])

    def test_a_task_publication_still_requires_the_recorded_source(self) -> None:
        fixture, _first, _second = self._two_tasks()
        (fixture.pec / publish.INTEGRATION_SOURCE_RECORD).unlink()
        self._refused("INTEGRATION_SOURCE_UNRECORDED", self._publish, fixture, "TASK-002")


# -- spec 4: a campaign stacked on an open pull request ------------------------


class StackedPublicationTests(_Case):
    def _stacked(self) -> tuple[_Recording, str]:
        """The campaign starts at an open PR head (feat/base) instead of main."""
        fixture = _Recording(self.root, ahead=False)
        _git(fixture.target, "checkout", "-q", "-b", "feat/base", "main")
        base = _commit(fixture.target, "base.txt", "stack\n", "open PR head")
        _git(fixture.target, "push", "-q", "origin", "feat/base")
        _git(fixture.target, "checkout", "-q", "main")
        _git(fixture.workspace, "reset", "-q", "--hard", base)
        _commit(fixture.workspace, "work.txt", "verified\n", "pec: work")
        publish.write_integration_source(
            fixture.pec, branch="campaign/demo", source_ref="origin/feat/base", source_revision=base
        )
        return fixture, base

    @staticmethod
    def _stack(base: str, current: str | None = None) -> dict[str, Any]:
        return {
            "pull_request": 9,
            "head_ref": "feat/base",
            "base_sha": base,
            "current_head_sha": current or base,
            "declared": "pull/9/head",
            "declared_by": "base_ref",
        }

    def _run(self, fixture: _Recording, stack: dict[str, Any]) -> dict[str, Any]:
        return publish.publish_campaign(
            pec_workspace=fixture.pec,
            campaign_id="demo",
            target=fixture.target,
            blueprint=fixture.blueprint,
            base_ref="origin/main",
            authority=AUTHORITY,
            spawn=fixture.spawn,
            environ=fixture.environ(),
            stack=stack,
        )

    def _move_base(self, fixture: _Recording, name: str) -> str:
        _git(fixture.target, "checkout", "-q", "feat/base")
        moved = _commit(fixture.target, name, "moved\n", "PR head moved")
        _git(fixture.target, "push", "-q", "origin", "feat/base")
        _git(fixture.target, "checkout", "-q", "main")
        return moved

    def test_a_correct_stack_publishes_against_that_pr_branch(self) -> None:
        fixture, base = self._stacked()
        record = self._run(fixture, self._stack(base))
        env = fixture.make_envs[0]
        self.assertEqual(env["PR_BASE"], "origin/feat/base")
        self.assertEqual(env["PR_STACK"], "")
        self.assertIn("#9", env["L9_TASK_BASE_AUTHORIZED"])
        self.assertIn(base, env["L9_TASK_BASE_AUTHORIZED"])
        self.assertEqual(record["base"], "origin/feat/base")
        self.assertEqual(record["stack"]["base_sha"], base)
        self.assertEqual(record["stack"]["moved"], [])

    def test_a_disjoint_move_of_the_base_is_re_checked_and_allowed(self) -> None:
        fixture, base = self._stacked()
        moved = self._move_base(fixture, "other.txt")
        record = self._run(fixture, self._stack(base, moved))
        self.assertEqual(record["stack"]["moved"], [base, moved])
        self.assertEqual(len(fixture.makes()), 1)

    def test_a_move_of_the_base_onto_campaign_files_is_refused(self) -> None:
        fixture, base = self._stacked()
        moved = self._move_base(fixture, "work.txt")
        error = self._refused(
            "STACK_BASE_NOT_DISJOINT", self._run, fixture, self._stack(base, moved)
        )
        self.assertIn("work.txt", str(error))
        self.assertEqual(fixture.makes(), [])

    def test_a_campaign_not_built_on_the_recorded_base_is_refused(self) -> None:
        fixture, base = self._stacked()
        publish.write_integration_source(
            fixture.pec,
            branch="campaign/demo",
            source_ref="origin/main",
            source_revision=_git(fixture.target, "rev-parse", "main"),
        )
        self._refused("STACK_BASE_NOT_SOURCE", self._run, fixture, self._stack(base))
        self.assertEqual(fixture.makes(), [])

    def test_a_pr_head_that_disagrees_with_the_branch_is_refused(self) -> None:
        fixture, base = self._stacked()
        self._refused("STACK_BASE_UNVERIFIABLE", self._run, fixture, self._stack(base, "f" * 40))
        self.assertEqual(fixture.makes(), [])

    def test_an_unstacked_campaign_never_names_a_stack_base(self) -> None:
        fixture = _Recording(self.root)
        fixture.run()
        env = fixture.make_envs[0]
        self.assertEqual(env["PR_BASE"], "origin/main")
        self.assertNotIn("L9_TASK_BASE_AUTHORIZED", env)


# -- spec 4: the declaration, its resolution and check-input -------------------


def _pull(number: int, sha: str, *, state: str = "open", repo: str = REPO, ref: str = "feat/x"):
    return {
        "number": number,
        "state": state,
        "head": {"sha": sha, "ref": ref, "repo": {"full_name": repo}},
    }


class StackDeclarationTests(unittest.TestCase):
    SHA = "a" * 40

    def _document(self, **target: Any) -> dict[str, Any]:
        return {"targets": [{"id": "T1", "repository_id": REPO, **target}]}

    def test_an_unstacked_campaign_declares_nothing(self) -> None:
        self.assertIsNone(stack_mod.declared_stack(self._document()))

    def test_base_ref_and_stack_on_are_two_spellings_of_one_base(self) -> None:
        by_source = stack_mod.declared_stack(self._document(base_ref="pull/12/head"))
        by_flag = stack_mod.declared_stack(self._document(), "12")
        self.assertEqual(by_source["declared"], by_flag["declared"])
        both = stack_mod.declared_stack(self._document(base_ref="pull/12/head"), "#12")
        self.assertEqual(both["source"], "base_ref+STACK_ON")

    def test_conflicting_or_ambiguous_declarations_are_refused(self) -> None:
        cases = (
            (self._document(base_ref="pull/12/head"), "13", "STACK_BASE_CONFLICT"),
            ({"targets": [{"id": "A"}, {"id": "B"}]}, "12", "STACK_BASE_AMBIGUOUS"),
            (self._document(base_ref="main"), None, "BASE_REF_INVALID"),
            (self._document(), "twelve", "STACK_ON_INVALID"),
        )
        for document, stack_on, code in cases:
            with self.subTest(code=code):
                with self.assertRaises(stack_mod.StackError) as caught:
                    stack_mod.declared_stack(document, stack_on)
                self.assertEqual(caught.exception.code, code)

    def test_a_pull_request_resolves_to_its_exact_head(self) -> None:
        declaration = stack_mod.declared_stack(self._document(base_ref="pull/12/head"))
        resolved = stack_mod.resolve_stack(
            declaration, read_pull_request=lambda repo, n: _pull(n, self.SHA)
        )
        self.assertEqual(
            (resolved["pull_request"], resolved["head_ref"], resolved["base_sha"]),
            (12, "feat/x", self.SHA),
        )

    def test_a_base_that_is_not_one_open_pr_head_is_refused(self) -> None:
        cases = (
            (lambda repo, n: _pull(n, self.SHA, state="closed"), "STACK_BASE_NOT_OPEN"),
            (lambda repo, n: _pull(n, self.SHA, repo="fork/x"), "STACK_BASE_FOREIGN"),
        )
        declaration = stack_mod.declared_stack(self._document(base_ref="pull/12/head"))
        for reader, code in cases:
            with self.subTest(code=code):
                with self.assertRaises(stack_mod.StackError) as caught:
                    stack_mod.resolve_stack(declaration, read_pull_request=reader)
                self.assertEqual(caught.exception.code, code)
        commit = stack_mod.declared_stack(self._document(base_ref="b" * 40))
        with self.assertRaises(stack_mod.StackError) as caught:
            stack_mod.resolve_stack(
                commit, read_open_pull_requests=lambda repo: [_pull(5, self.SHA)]
            )
        self.assertEqual(caught.exception.code, "STACK_BASE_NOT_A_PR_HEAD")
        found = stack_mod.resolve_stack(
            stack_mod.declared_stack(self._document(base_ref=self.SHA[:12])),
            read_open_pull_requests=lambda repo: [_pull(5, self.SHA), _pull(6, "c" * 40)],
        )
        self.assertEqual(found["pull_request"], 5)

    def test_a_record_round_trips_and_a_malformed_one_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            pec = Path(tmp)
            self.assertIsNone(stack_mod.read_record(pec))
            resolved = stack_mod.resolve_stack(
                stack_mod.declared_stack(self._document(base_ref="pull/12/head")),
                read_pull_request=lambda repo, n: _pull(n, self.SHA),
            )
            stack_mod.write_record(pec, resolved)
            self.assertEqual(stack_mod.read_record(pec)["base_sha"], self.SHA)
            (pec / stack_mod.STACK_RECORD).write_text("{}", encoding="utf-8")
            with self.assertRaises(stack_mod.StackError):
                stack_mod.read_record(pec)


class CheckInputStackTests(unittest.TestCase):
    SHA = "d" * 40

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def _found(self, *, expected: str, base_ref: str | None = None):
        document = yaml.safe_load(TEMPLATE.read_text(encoding="utf-8"))
        document["metadata"]["intended_host"] = REPO
        document["program"]["target_repository_id"] = REPO
        target = document["targets"][0]
        target.update(repository_id=REPO, authority_owner=REPO, expected_revision=expected)
        if base_ref is not None:
            target["base_ref"] = base_ref
        path = Path(self.tmp.name) / "CAMPAIGN_SOURCE.yaml"
        path.write_text(yaml.safe_dump(document, sort_keys=False), encoding="utf-8")
        found = campaign_input.classify(path)
        self.assertTrue(found.supported, found)
        return found

    def _resolver(self, declaration):
        return stack_mod.resolve_stack(
            declaration, read_pull_request=lambda repo, n: _pull(n, self.SHA)
        )

    def test_an_expected_revision_that_is_the_stack_base_is_allowed(self) -> None:
        for expected in (self.SHA, self.SHA[:12], "UNKNOWN"):
            with self.subTest(expected=expected):
                campaign_input.preflight(
                    self._found(expected=expected, base_ref="pull/12/head"),
                    stack_resolver=self._resolver,
                )
                campaign_input.preflight(
                    self._found(expected=expected), stack_on="12", stack_resolver=self._resolver
                )

    def test_an_expected_revision_that_disagrees_with_the_stack_base_is_refused(self) -> None:
        other = "e" * 40
        for found, stack_on in (
            (self._found(expected=other, base_ref="pull/12/head"), None),
            (self._found(expected=other), "12"),
        ):
            with self.assertRaises(campaign_input.CampaignInputRejected) as caught:
                campaign_input.preflight(found, stack_on=stack_on, stack_resolver=self._resolver)
            self.assertIn(other, caught.exception.reason)
            self.assertIn(self.SHA, caught.exception.reason)

    def test_an_undeclared_or_unresolvable_stack_is_refused(self) -> None:
        found = self._found(expected="UNKNOWN", base_ref=self.SHA)
        with self.assertRaises(campaign_input.CampaignInputRejected) as caught:
            campaign_input.preflight(
                found,
                stack_resolver=lambda declaration: stack_mod.resolve_stack(
                    declaration, read_open_pull_requests=lambda repo: []
                ),
            )
        self.assertIn("STACK_BASE_NOT_A_PR_HEAD", caught.exception.reason)
        with self.assertRaises(campaign_input.CampaignInputRejected) as caught:
            campaign_input.preflight(
                self._found(expected="UNKNOWN", base_ref="pull/12/head"),
                stack_on="13",
                stack_resolver=self._resolver,
            )
        self.assertIn("STACK_BASE_CONFLICT", caught.exception.reason)

    def test_an_unstacked_campaign_reads_nothing_from_github(self) -> None:
        def forbidden(_declaration):  # pragma: no cover - asserted not called
            raise AssertionError("an unstacked campaign resolved a stack base")

        campaign_input.preflight(self._found(expected="UNKNOWN"), stack_resolver=forbidden)


class RunStackRecordTests(unittest.TestCase):
    """run_campaign records the resolved base once and reuses it on resume."""

    def test_the_base_is_resolved_once_then_reused(self) -> None:
        campaign = _load("p2c_run_campaign_stack", PE_ROOT / "scripts/run_campaign.py")
        sha = "f" * 40
        calls: list[str] = []

        def resolver(declaration):
            calls.append(declaration["declared"])
            return stack_mod.resolve_stack(
                declaration, read_pull_request=lambda repo, n: _pull(n, sha)
            )

        document = {"targets": [{"id": "T1", "repository_id": REPO, "base_ref": "pull/4/head"}]}
        with tempfile.TemporaryDirectory() as tmp:
            pec = Path(tmp)
            first = campaign.campaign_stack_base(pec, document, resolver=resolver)
            again = campaign.campaign_stack_base(pec, document, resolver=resolver)
            self.assertEqual(first["base_sha"], sha)
            self.assertEqual(again["base_sha"], sha)
            self.assertEqual(calls, ["pull/4/head"])
            self.assertIsNone(campaign.campaign_stack_base(Path(tmp) / "x", {"targets": []}))


class AdmissionBindingTests(_Case):
    """A stacked run measures admission evidence at the stack base, not at main (H3)."""

    def test_the_target_clone_is_bound_to_the_stack_base(self) -> None:
        campaign = _load("p2c_run_campaign_bind", PE_ROOT / "scripts/run_campaign.py")
        fixture = _Recording(self.root)
        _git(fixture.target, "checkout", "-q", "-b", "feat/base", "main")
        base = _commit(fixture.target, "base.txt", "stack\n", "open PR head")
        _git(fixture.target, "push", "-q", "origin", "feat/base")
        _git(fixture.target, "checkout", "-q", "main")
        _git(fixture.target, "branch", "-D", "feat/base")
        main = _git(fixture.target, "rev-parse", "main")
        self.assertNotEqual(main, base)
        bound = stack_mod.bind_checkout(fixture.target, {"head_ref": "feat/base", "base_sha": base})
        self.assertEqual(bound, base)
        measured = campaign.measure_admission_evidence(fixture.target)
        self.assertEqual(measured["revision"], base)

    def test_a_base_the_remote_does_not_hold_is_refused(self) -> None:
        fixture = _Recording(self.root)
        with self.assertRaises(stack_mod.StackError) as caught:
            stack_mod.bind_checkout(
                fixture.target, {"head_ref": "feat/absent", "base_sha": "1" * 40}
            )
        self.assertEqual(caught.exception.code, "STACK_BASE_UNFETCHABLE")


if __name__ == "__main__":
    unittest.main()
