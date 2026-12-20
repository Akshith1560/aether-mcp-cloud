import asyncio
import hashlib
import os
import secrets
from io import StringIO

import pytest
from pydantic import SecretStr

from aether_mcp.config import Settings
from aether_mcp.security.gate import RateLimited, open_gate
from aether_mcp.storage.audit import Audit
from aether_mcp.storage.postgres import migrate


@pytest.mark.asyncio
async def test_shared_window_and_persistence() -> None:
    if not (os.getenv("TEST_DATABASE_URL") and os.getenv("TEST_REDIS_URL")):
        pytest.skip("Requires disposable PostgreSQL and Redis")
    token = secrets.token_urlsafe()
    config = Settings(
        database_url=SecretStr(os.environ["TEST_DATABASE_URL"]),
        redis_url=SecretStr(os.environ["TEST_REDIS_URL"]),
        key_hash=hashlib.sha256(token.encode()).hexdigest(),
        rate_limit=3,
        scopes="read",
    )
    log = Audit(StringIO())
    async with open_gate(config, log) as a, open_gate(config, log) as b:
        assert a.pool is not None
        await migrate(a.pool)
        await migrate(a.pool)
        with pytest.raises(PermissionError):
            await a.check("", "read")
        results = await asyncio.gather(
            *[(a if i % 2 else b).check("Bearer " + token, "read") for i in range(12)],
            return_exceptions=True,
        )
        assert sum(isinstance(item, RateLimited) for item in results) == 9
    async with open_gate(config, log) as c:
        assert c.pool is not None
        async with c.pool.connection() as conn:
            rows = await conn.execute(
                "SELECT decision,count(*) FROM aether_decisions GROUP BY decision"
            )
            assert dict(await rows.fetchall()) == {
                "allowed": 3,
                "denied": 1,
                "rate_limited": 9,
            }


def test_configured_storage_cannot_silently_fall_back() -> None:
    from aether_mcp.security.gate import Gate

    digest = secrets.token_hex(32)
    with pytest.raises(ValueError, match="Unset unused"):
        Settings(key_hash=digest, database_url=SecretStr(" "))
    config = Settings(key_hash=digest, redis_url=SecretStr("redis://localhost"))
    with pytest.raises(ValueError, match="open_gate"):
        Gate(config, Audit())
