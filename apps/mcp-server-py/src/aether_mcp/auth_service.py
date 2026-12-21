"""Standalone OAuth service for testing before the MCP transport is mounted."""

import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from starlette.types import ASGIApp, Receive, Scope, Send

from aether_mcp.config import Settings
from aether_mcp.security.gate import open_gate
from aether_mcp.security.oauth_app import authorization_app, provider_for
from aether_mcp.storage.audit import Audit


def create_app() -> FastAPI:
    settings = Settings(key_hash=os.environ["AETHER_KEY_HASH"])
    origin = os.environ["AETHER_ORIGIN"]
    callbacks = os.environ["AETHER_CALLBACKS"].split(",")
    routes: ASGIApp

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        nonlocal routes
        async with open_gate(settings, Audit()) as gate:
            provider = provider_for(settings, origin, callbacks, gate.cache)
            routes = authorization_app(provider, settings)
            app.state.gate = gate
            app.state.oauth = provider
            yield

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)

    async def delegate(scope: Scope, receive: Receive, send: Send) -> None:
        await routes(scope, receive, send)

    app.mount("/", delegate)
    return app
