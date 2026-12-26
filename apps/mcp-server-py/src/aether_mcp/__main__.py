"""Run the combined HTTP service or a single trusted local stdio session."""

import argparse
import asyncio
import os
from typing import cast

import uvicorn
from mcp.server.stdio import stdio_server

from aether_mcp.config import Scope
from aether_mcp.main import runtime
from aether_mcp.protocol import build_server
from aether_mcp.security.auth import authorize


async def stdio() -> None:
    token = os.environ["AETHER_MCP_TOKEN"]
    async with runtime() as catalog:
        settings = catalog.registry.gate.settings
        authorize(
            "Bearer " + token, cast(Scope, settings.scopes.split(",")[0]), settings
        )
        server = build_server(catalog, token)
        async with stdio_server() as (read, write):
            await server.run(read, write, server.create_initialization_options())


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--transport", choices=["http", "stdio"], default="http")
    if parser.parse_args().transport == "stdio":
        asyncio.run(stdio())
    else:
        uvicorn.run(
            "aether_mcp.main:create_app",
            factory=True,
            host=os.getenv("HOST", "127.0.0.1"),
            port=int(os.getenv("PORT", "8000")),
            access_log=False,
        )
