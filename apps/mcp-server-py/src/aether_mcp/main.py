"""Combined OAuth and MCP service."""

import os
from collections.abc import AsyncIterator
from contextlib import AsyncExitStack, asynccontextmanager
from urllib.parse import urlsplit

from fastapi import FastAPI, Request, Response
from mcp.server.auth.settings import AuthSettings
from mcp.server.transport_security import TransportSecuritySettings
from psycopg_pool import AsyncConnectionPool
from pydantic import AnyHttpUrl
from starlette.types import ASGIApp, Receive, Scope, Send

from aether_mcp.catalog import Catalog
from aether_mcp.config import Settings
from aether_mcp.protocol import Verifier, build_server
from aether_mcp.security.gate import open_gate
from aether_mcp.security.oauth_app import authorization_app, provider_for
from aether_mcp.storage.audit import Audit


@asynccontextmanager
async def runtime() -> AsyncIterator[Catalog]:
    settings = Settings(key_hash=os.environ["AETHER_KEY_HASH"])
    async with AsyncExitStack() as stack:
        gate = await stack.enter_async_context(open_gate(settings, Audit()))
        provider = provider_for(
            settings,
            os.environ["AETHER_ORIGIN"],
            os.environ["AETHER_CALLBACKS"].split(","),
            gate.cache,
        )
        pool = None
        if dsn := os.getenv("AETHER_REPORT_DATABASE_URL"):
            pool = await stack.enter_async_context(
                AsyncConnectionPool(dsn, open=False, min_size=1, max_size=4, timeout=5)
            )
            await pool.wait(timeout=5)
        yield Catalog(gate, provider, pool)


def create_app() -> FastAPI:
    transport: ASGIApp
    auth: ASGIApp
    counter = 0

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        nonlocal transport, auth
        async with runtime() as catalog:
            app.state.catalog = catalog
            provider = catalog.provider
            auth = authorization_app(provider, catalog.registry.gate.settings)
            server = build_server(catalog)
            transport = server.streamable_http_app(
                stateless_http=os.getenv("AETHER_STATELESS", "true").lower() == "true",
                transport_security=TransportSecuritySettings(
                    allowed_hosts=[urlsplit(provider.origin).netloc],
                    allowed_origins=[provider.origin],
                ),
                max_request_body_size=1048576,
                auth=AuthSettings(
                    issuer_url=AnyHttpUrl(provider.origin + "/oauth"),
                    resource_server_url=AnyHttpUrl(provider.resource),
                    validate_token_resource=True,
                    scopes_supported=provider.scopes,
                ),
                token_verifier=Verifier(catalog),
            )
            async with server.session_manager.run():
                yield

    app = FastAPI(lifespan=lifespan, openapi_url=None, docs_url=None, redoc_url=None)

    @app.get("/healthz")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/readyz")
    async def ready() -> Response:
        gate = app.state.catalog.registry.gate
        try:
            if gate.cache is not None:
                await gate.cache.ping()
            if gate.pool is not None:
                async with gate.pool.connection() as conn:
                    await conn.execute("SELECT 1")
        except Exception:  # noqa: BLE001 - a probe must not disclose connection details
            return Response(status_code=503)
        return Response(status_code=204)

    @app.get("/metrics")
    async def metrics(request: Request) -> Response:
        catalog = app.state.catalog
        try:
            await catalog.registry.gate.check(
                request.headers.get("authorization", ""),
                "admin",
                oauth=catalog.provider,
            )
        except PermissionError:
            return Response(status_code=403)
        return Response(
            f"# TYPE aether_mcp_requests_total counter\naether_mcp_requests_total {counter}\n",
            media_type="text/plain",
        )

    async def delegate(scope: Scope, receive: Receive, send: Send) -> None:
        nonlocal counter
        if scope["path"] == "/mcp":
            counter += 1
            await transport(scope, receive, send)
        else:
            await auth(scope, receive, send)

    app.mount("/", delegate)
    return app
