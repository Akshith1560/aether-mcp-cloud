from collections.abc import AsyncIterator
from contextlib import AsyncExitStack, asynccontextmanager
from uuid import UUID, uuid4

from psycopg_pool import AsyncConnectionPool
from redis.asyncio import Redis

from aether_mcp.config import Scope, Settings
from aether_mcp.security.auth import authorize
from aether_mcp.security.oauth import Provider
from aether_mcp.security.rate_limit import Window
from aether_mcp.storage.audit import Audit, Decision
from aether_mcp.storage.postgres import persist
from aether_mcp.storage.redis_store import admit


class RateLimited(Exception):
    pass


class Gate:
    def __init__(
        self,
        settings: Settings,
        audit: Audit,
        *,
        pool: AsyncConnectionPool | None = None,
        cache: Redis | None = None,
    ):
        if (
            settings.database_url is not None
            and pool is None
            or settings.redis_url is not None
            and cache is None
        ):
            raise ValueError("Use open_gate for configured storage")
        self.settings = settings
        self.audit = audit
        self.pool = pool
        self.cache = cache
        self.window = Window(settings.rate_limit)

    async def record(self, request_id: UUID, scope: Scope, decision: Decision) -> None:
        self.audit.record(request_id, scope, decision)
        if self.pool is not None:
            await persist(self.pool, request_id, scope, decision)

    async def check(
        self, header: str, required: Scope, *, oauth: Provider | None = None
    ) -> UUID:
        return await self.check_request(uuid4(), header, required, oauth=oauth)

    async def check_request(
        self,
        request_id: UUID,
        header: str,
        required: Scope,
        *,
        oauth: Provider | None = None,
    ) -> UUID:
        """Use a fresh server-generated ID to correlate decisions and tool outcomes."""
        try:
            scheme, _, token = header.partition(" ")
            access = (
                await oauth.load_access_token(token)
                if oauth and scheme.lower() == "bearer" and token
                else None
            )
            if access is None:
                authorize(header, required, self.settings)
            elif (
                required not in access.scopes
                or required not in self.settings.scopes.split(",")
            ):
                raise PermissionError("Missing scope")
        except PermissionError:
            await self.record(request_id, required, "denied")
            raise
        allowed = (
            self.window.allow()
            if self.cache is None
            else await admit(
                self.cache, self.settings.key_hash, self.settings.rate_limit, request_id
            )
        )
        if not allowed:
            await self.record(request_id, required, "rate_limited")
            raise RateLimited("Request limit reached")
        await self.record(request_id, required, "allowed")
        return request_id


@asynccontextmanager
async def open_gate(settings: Settings, audit: Audit) -> AsyncIterator[Gate]:
    async with AsyncExitStack() as stack:
        pool = None
        cache = None
        if settings.database_url is not None:
            pool = AsyncConnectionPool(
                settings.database_url.get_secret_value(),
                open=False,
                min_size=1,
                max_size=5,
                timeout=5,
            )
            stack.push_async_callback(pool.close)
            await pool.open(wait=True, timeout=5)
        if settings.redis_url is not None:
            cache = Redis.from_url(
                settings.redis_url.get_secret_value(),
                socket_timeout=3,
                socket_connect_timeout=3,
            )
            stack.push_async_callback(cache.aclose)
            await cache.ping()  # type: ignore[misc]  # Redis shares sync and async annotations.
        yield Gate(settings, audit, pool=pool, cache=cache)
