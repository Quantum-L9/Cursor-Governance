"""Session-close idempotency under the organization namespace (Memory ADR-111).

Review finding on #2059: every repository shares ``quantum-l9`` now, and a session that closes
several repositories closes each with the same session id and transcript. A key built from only
namespace, session and transcript head would replay the second repository's close as a payload
drift of the first.
"""

from __future__ import annotations

from ops.graphiti.hydration.close_session import close_idempotency_key

NS = "quantum-l9"
SESSION = "6c1f0a52-0b3e-4d0f-9a43-3f7f6a2b0e11"
HEAD = "abc123def456"


def test_two_repositories_closed_by_one_session_get_different_keys() -> None:
    first = close_idempotency_key(NS, SESSION, HEAD, "Quantum-L9/Cursor-Governance")
    second = close_idempotency_key(NS, SESSION, HEAD, "Quantum-L9/l9-graphiti-memory")
    assert first != second


def test_the_same_repository_always_gets_the_same_key() -> None:
    one = close_idempotency_key(NS, SESSION, HEAD, "Quantum-L9/Cursor-Governance")
    again = close_idempotency_key(NS, SESSION, HEAD, "quantum-l9/cursor-governance")
    assert one == again, "a retry names the same repository, whatever its letter case"


def test_the_key_keeps_the_producer_namespace_session_and_head() -> None:
    key = close_idempotency_key(NS, SESSION, HEAD, "Quantum-L9/Cursor-Governance")
    assert key.startswith(f"cursor-close:{NS}:")
    assert key.endswith(f":{SESSION}:{HEAD}")
    assert "/" not in key, "the repository is hashed, so the key stays inside its grammar"


def test_a_close_with_no_repository_keeps_the_earlier_shape() -> None:
    assert (
        close_idempotency_key("cursor-governance", "s", "h") == "cursor-close:cursor-governance:s:h"
    )
