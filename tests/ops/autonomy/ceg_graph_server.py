#!/usr/bin/env python3
"""CEG on a real Neo4j, one JSON request per line. Run by ``test_topology_ceg_on_neo4j.py``.

It runs with the interpreter and in the working directory of a Cognitive.Engine.Graphs checkout:
that engine has its own locked environment, which this repository does not install. It boots the
checkout's ``l9-ops`` pack, calls the real ``sync`` and ``match`` handlers, and makes the synthetic
packets of that repository's own tests. Gate is not part of it.
"""

from __future__ import annotations

import asyncio
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path
from typing import Any

sys.path.insert(0, os.getcwd())

TENANT = "l9-ops"
#: What ``--reconcile`` needs, and the flag that makes an answer say a fact's status.
FLAGS = (
    "relationship_withdrawal_enabled",
    "withdrawn_edges_excluded_enabled",
    "sync_stale_row_guard_enabled",
    "match_fact_status_enabled",
)


class Server:
    def __init__(self, driver: Any) -> None:
        self.driver = driver

    async def _query(self, cypher: str, database: str = TENANT) -> Any:
        return await self.driver.execute_query(cypher=cypher, parameters={}, database=database)

    async def call(self, action: str, payload: dict[str, Any]) -> Any:
        from engine.handlers import handle_match, handle_sync

        handler = {"sync": handle_sync, "match": handle_match}[action]
        return json.loads(json.dumps(await handler(TENANT, payload), default=str))

    async def flags(self, on: bool) -> None:
        from engine.config.settings import settings

        for flag in FLAGS:
            setattr(settings, flag, on)

    async def empty(self) -> None:
        await self._query("MATCH (n) DETACH DELETE n")

    async def packets(self, root: str, day: int, load: dict[str, Any]) -> list[dict[str, Any]]:
        from tests.unit.test_reconcile_topology_packets import packet

        # A packet may name a day of its own: repositories do not publish together.
        return [packet(Path(root), name, **{"day": day, **how}) for name, how in load.items()]

    async def stored(self) -> dict[str, Any]:
        """The graph by content. ``_withdrawn_at`` is the clock of the write, not content."""
        nodes = await self._query("MATCH (n) RETURN labels(n)[0] AS l, properties(n) AS p")
        edges = await self._query("MATCH ()-[r]->() RETURN type(r) AS t, properties(r) AS p")
        ids = ("repository_id", "capability_id", "reference_id")
        found = {f"{n['l']} {[n['p'].get(i) for i in ids]}": n["p"] for n in nodes}
        for edge in edges:
            kept = {k: v for k, v in edge["p"].items() if k != "_withdrawn_at"}
            found[edge["p"]["evidence_ref"]] = {"type": edge["t"], **kept}
        return json.loads(json.dumps(found, default=str))


async def _boot(uri: str, user: str, password: str, root: Path) -> Any:
    from engine.boot import GraphLifecycle
    from engine.config.settings import settings
    from engine.graph.driver import GraphDriver
    from tests.fixtures.domain_contracts import DESIGN_PACKS_ROOT

    (root / TENANT).mkdir()
    shutil.copy(DESIGN_PACKS_ROOT / TENANT / "spec.yaml", root / TENANT / "spec.yaml")
    driver = GraphDriver(uri=uri, username=user, password=password)
    await driver.connect()
    await driver.execute_query(
        cypher=f"CREATE OR REPLACE DATABASE `{TENANT}` WAIT", parameters={}, database="system"
    )
    wanted = {
        "neo4j_uri": uri,
        "neo4j_username": user,
        "neo4j_password": password,
        "domains_root": root,
        "gds_enabled": False,
        "sdk_participation_enabled": True,
        "init_schema_at_boot_enabled": True,
    }
    for name, value in wanted.items():
        setattr(settings, name, value)
    await GraphLifecycle().startup()
    return driver


async def _serve(out: Any) -> None:
    from testcontainers.neo4j import Neo4jContainer

    container = Neo4jContainer(image="neo4j:5.18-enterprise")
    container.with_env("NEO4J_ACCEPT_LICENSE_AGREEMENT", "yes")
    with container, tempfile.TemporaryDirectory() as root:
        server = Server(
            await _boot(container.get_connection_url(), "neo4j", "password", Path(root))
        )
        print(json.dumps({"ok": "ready"}), file=out, flush=True)
        while line := await asyncio.to_thread(sys.stdin.readline):
            request = json.loads(line)
            try:
                answer = {"ok": await getattr(server, request["do"])(*request["with"])}
            except Exception as exc:  # noqa: BLE001 - the caller decides what a failure means
                answer = {"error": type(exc).__name__, "message": str(exc)}
            print(json.dumps(answer), file=out, flush=True)


if __name__ == "__main__":
    # The engine logs to stdout: answers keep the real one, everything else goes to stderr.
    answers = os.fdopen(os.dup(1), "w", encoding="utf-8")
    os.dup2(2, 1)
    asyncio.run(_serve(answers))
