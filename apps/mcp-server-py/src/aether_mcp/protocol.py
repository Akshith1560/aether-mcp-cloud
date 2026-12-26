"""MCP SDK handlers. Requests are authorized using the current transport headers."""

import json
from typing import Any, cast

import mcp_types as t
from mcp.server import Server, ServerRequestContext
from mcp.server.auth.provider import AccessToken
from starlette.requests import Request

from aether_mcp.catalog import PROMPTS, Catalog
from aether_mcp.config import Scope
from aether_mcp.security.auth import authorize


class Verifier:
    def __init__(self, catalog: Catalog):
        self.catalog = catalog

    async def verify_token(self, token: str) -> AccessToken | None:
        provider = self.catalog.provider
        settings = self.catalog.registry.gate.settings
        try:
            authorize(
                "Bearer " + token, cast(Scope, settings.scopes.split(",")[0]), settings
            )
        except PermissionError:
            return await provider.load_access_token(token)
        return AccessToken(
            token=token,
            scopes=settings.scopes.split(","),
            client_id="owner",
            resource=provider.resource,
        )


def build_server(catalog: Catalog, stdio_key: str | None = None) -> Server[Any]:
    registry = catalog.registry

    def header(ctx: ServerRequestContext[Any]) -> str:
        if stdio_key:
            return "Bearer " + stdio_key
        if isinstance(ctx.request, Request):
            return ctx.request.headers.get("authorization", "")
        raise PermissionError("Missing authentication")

    async def tools(
        ctx: ServerRequestContext[Any], params: t.PaginatedRequestParams | None
    ) -> t.ListToolsResult:
        return t.ListToolsResult(
            tools=[
                t.Tool(
                    name=tool.name,
                    description=tool.description + " Required scope: " + tool.scope,
                    input_schema=tool.schema.model_json_schema(),
                )
                for tool in registry.tools.values()
            ]
        )

    async def call(
        ctx: ServerRequestContext[Any], params: t.CallToolRequestParams
    ) -> t.CallToolResult:
        progress = ctx.meta.get("progress_token") if ctx.meta else None
        if progress is not None:
            await ctx.session.send_progress_notification(
                progress, 0, 1, "Started", str(ctx.request_id)
            )
        result = await registry.run(params.name, params.arguments or {}, header(ctx))
        if progress is not None:
            await ctx.session.send_progress_notification(
                progress, 1, 1, "Finished", str(ctx.request_id)
            )
        return t.CallToolResult(
            content=[t.TextContent(text=json.dumps(result))],
            structured_content=result,
            is_error=not result["ok"],
        )

    async def resources(
        ctx: ServerRequestContext[Any], params: t.PaginatedRequestParams | None
    ) -> t.ListResourcesResult:
        items = [
            t.Resource(
                name="Configuration", uri="cloud://config", mime_type="application/json"
            )
        ]
        if registry.gate.pool is not None:
            items.append(
                t.Resource(
                    name="Recent decisions",
                    uri="cloud://audit/recent",
                    mime_type="application/json",
                )
            )
        return t.ListResourcesResult(resources=items)

    async def templates(
        ctx: ServerRequestContext[Any], params: t.PaginatedRequestParams | None
    ) -> t.ListResourceTemplatesResult:
        items = [t.ResourceTemplate(name="Media job", uri_template="cloud://jobs/{id}")]
        if catalog.reports:
            items.append(
                t.ResourceTemplate(
                    name="Reporting table", uri_template="cloud://schema/{table}"
                )
            )
        return t.ListResourceTemplatesResult(resource_templates=items)

    async def read(
        ctx: ServerRequestContext[Any], params: t.ReadResourceRequestParams
    ) -> t.ReadResourceResult:
        await registry.gate.check(
            header(ctx),
            "admin" if params.uri == "cloud://audit/recent" else "read",
            oauth=catalog.provider,
        )
        value = await catalog.resource(params.uri)
        return t.ReadResourceResult(
            contents=[
                t.TextResourceContents(
                    uri=params.uri, mime_type="application/json", text=json.dumps(value)
                )
            ]
        )

    async def prompts(
        ctx: ServerRequestContext[Any], params: t.PaginatedRequestParams | None
    ) -> t.ListPromptsResult:
        return t.ListPromptsResult(
            prompts=[t.Prompt(name=k, description=v) for k, v in PROMPTS.items()]
        )

    async def prompt(
        ctx: ServerRequestContext[Any], params: t.GetPromptRequestParams
    ) -> t.GetPromptResult:
        await registry.gate.check(header(ctx), "read", oauth=catalog.provider)
        if params.name not in PROMPTS:
            raise ValueError("Unknown prompt")
        return t.GetPromptResult(
            messages=[
                t.PromptMessage(
                    role="user", content=t.TextContent(text=PROMPTS[params.name])
                )
            ]
        )

    return Server(
        registry.gate.settings.name,
        version="0.1.0",
        on_list_tools=tools,
        on_call_tool=call,
        on_list_resources=resources,
        on_list_resource_templates=templates,
        on_read_resource=read,
        on_list_prompts=prompts,
        on_get_prompt=prompt,
    )
