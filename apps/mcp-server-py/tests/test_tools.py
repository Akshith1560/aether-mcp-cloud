import hashlib
import json
import os
import secrets
from io import StringIO
from uuid import uuid4

import pytest
from psycopg_pool import AsyncConnectionPool

from aether_mcp.config import Settings
from aether_mcp.security.gate import Gate
from aether_mcp.storage.audit import Audit
from aether_mcp.storage.memory import Memory
from aether_mcp.storage.postgres import migrate
from aether_mcp.tools.database import Reports, register_database
from aether_mcp.tools.registry import Arguments, Registry


def setup_registry(scopes: str = "read") -> tuple[Registry, str, StringIO]:
    token = secrets.token_urlsafe()
    log = StringIO()
    settings = Settings(
        key_hash=hashlib.sha256(token.encode()).hexdigest(),
        scopes=scopes,
        redis_url=None,
        database_url=None,
        rate_limit=2,
    )
    return Registry(Gate(settings, Audit(log))), "Bearer " + token, log


@pytest.mark.asyncio
async def test_dispatch_audit_and_errors() -> None:
    registry, header, log = setup_registry()
    marker = secrets.token_hex(24)

    async def fail(_: Arguments) -> None:
        """Exercise error handling."""
        raise RuntimeError(marker)

    registry.add("write_note", "write", Arguments, fail)
    registry.add("inspect_note", "read", Arguments, fail)
    with pytest.raises(ValueError):
        registry.add("inspect_note", "read", Arguments, fail)
    assert (await registry.run("write_note", {}, header))[
        "error"
    ] == "AUTHORIZATION_DENIED"
    assert (await registry.run(marker, {}, header))["error"] == "unknown_tool"
    assert (await registry.run("inspect_note", {"extra": marker}, header))[
        "error"
    ] == "invalid_arguments"
    result = await registry.run("inspect_note", {}, header)
    assert result["error"] == "failed"
    assert (await registry.run("inspect_note", {}, header))["error"] == "RATE_LIMITED"
    assert marker not in log.getvalue() + json.dumps(result)
    assert header.split()[1] not in log.getvalue()
    events = [json.loads(line) for line in log.getvalue().splitlines()]
    assert events[0]["request_id"] == events[1]["request_id"]
    assert events[-1]["status"] == "RATE_LIMITED"


@pytest.mark.asyncio
async def test_live_database_tools() -> None:
    if not os.getenv("TEST_DATABASE_URL"):
        pytest.skip("Disposable PostgreSQL required")
    async with AsyncConnectionPool(os.environ["TEST_DATABASE_URL"], open=False) as pool:
        await migrate(pool)
        memory = Memory(pool, str(uuid4()))
        read, reader, _ = setup_registry()
        register_database(read, reports=Reports(pool, frozenset()), memory=memory)
        write, writer, log = setup_registry("write")
        register_database(write, memory=memory)
        assert len(read.tools) == 4
        note: dict[str, object] = {"key": "release", "body": "scheduled migration"}
        assert (await read.run("memory_upsert", note, reader))[
            "error"
        ] == "AUTHORIZATION_DENIED"
        assert (await write.run("memory_upsert", note, writer))["ok"]
        assert "scheduled migration" not in log.getvalue()
        found = await read.run("memory_semantic_search", {"query": "migration"}, reader)
        assert "scheduled migration" in json.dumps(found["data"])
        query = await read.run(
            "sql_query_readonly", {"statement": "SELECT 2 + 3"}, reader
        )
        assert query["data"] == {
            "columns": ["?column?"],
            "rows": [[5]],
            "truncated": False,
        }
