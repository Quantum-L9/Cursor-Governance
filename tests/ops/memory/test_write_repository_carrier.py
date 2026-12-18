"""The local carrier's ``l9-memory write`` names ``--repository`` (MC-A273, Memory ADR-111).

``MemoryControlPlaneClient.write`` forwarded ``repository`` to the hosted relay
only, so a local write never recorded ``provenance.repository`` although the
bound memory 3.4.10 ``write`` parser accepts ``--repository``. 3.4.8's parser has
no such option and refuses it with argparse's exit 2, so the client learns that
once per CLI and re-asks without it, as ``search`` does for ``--recorded-after``.
"""

from __future__ import annotations

from typing import Any

from memory_boundary_fixtures import FakeMemoryCli

from ops.memory import control_plane_client as cpc
from ops.memory.control_plane_client import MemoryControlPlaneClient, OutcomeStatus

WS = "/tmp/workspace"
REPOSITORY = "Quantum-L9/l9-graphiti-memory"


def _write_payload() -> dict[str, Any]:
    return {
        "receipt_id": "cccccccc-cccc-cccc-cccc-cccccccccccc",
        "status": "admitted",
        "namespace": "quantum-l9",
        "record_id": "dddddddd-dddd-dddd-dddd-dddddddddddd",
        "idempotency_key": "sgd:candidate-1",
        "admission": {"reasons": ["ok"]},
        "warnings": [],
    }


def _write(client: MemoryControlPlaneClient, repository: str | None = REPOSITORY) -> Any:
    return client.write(
        "Task TASK-1 changed files: README.md",
        workspace=WS,
        namespace="quantum-l9",
        memory_class="insight",
        tags=("sgd",),
        idempotency_key="sgd:candidate-1",
        source="generated-data",
        source_id="candidate-1",
        repository=repository,
    )


def _write_argvs(fake_cli: FakeMemoryCli) -> list[list[str]]:
    # argv[0] is the executable; argv[1] the subcommand.
    return [
        list(argv) for argv, _cwd, _stdin in fake_cli.calls if len(argv) > 1 and argv[1] == "write"
    ]


def test_the_local_write_names_the_repository(monkeypatch, bound, fake_cli) -> None:
    monkeypatch.setattr(cpc, "_WRITE_REPOSITORY_REFUSED", set())
    fake_cli.reply("write", 0, _write_payload())
    outcome = _write(MemoryControlPlaneClient(bound, runner=fake_cli.run))
    assert outcome.status is OutcomeStatus.OK
    (argv,) = _write_argvs(fake_cli)
    position = argv.index("--repository")
    assert argv[position + 1] == REPOSITORY


def test_a_parser_without_the_option_is_re_asked_once_and_learned(
    monkeypatch, bound, fake_cli
) -> None:
    monkeypatch.setattr(cpc, "_WRITE_REPOSITORY_REFUSED", set())

    def write(argv: list[str], _stdin: Any) -> tuple[int, Any, str]:
        if "--repository" in argv:
            return (
                2,
                None,
                "usage: l9-memory write [-h] ...\n"
                f"l9-memory: error: unrecognized arguments: --repository {REPOSITORY}\n",
            )
        return 0, _write_payload(), ""

    fake_cli.on("write", write)
    client = MemoryControlPlaneClient(bound, runner=fake_cli.run)
    assert _write(client).status is OutcomeStatus.OK
    assert [("--repository" in argv) for argv in _write_argvs(fake_cli)] == [True, False]
    assert cpc._WRITE_REPOSITORY_REFUSED, "the refusal is learned"

    # Learned once per process and CLI: the next write never re-sends it.
    assert _write(client).status is OutcomeStatus.OK
    assert [("--repository" in argv) for argv in _write_argvs(fake_cli)] == [True, False, False]


def test_another_failure_is_not_mistaken_for_a_refused_option(monkeypatch, bound, fake_cli) -> None:
    monkeypatch.setattr(cpc, "_WRITE_REPOSITORY_REFUSED", set())
    fake_cli.reply("write", 2, None, "l9-memory: error: argument --kind: invalid choice\n")
    outcome = _write(MemoryControlPlaneClient(bound, runner=fake_cli.run))
    assert outcome.status is not OutcomeStatus.OK
    assert len(_write_argvs(fake_cli)) == 1, "no retry without the option"
    assert not cpc._WRITE_REPOSITORY_REFUSED
