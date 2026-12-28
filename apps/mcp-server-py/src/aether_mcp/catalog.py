"""Server-selected tools and resources for one trusted project."""

import json
import os
import re
from importlib.metadata import entry_points

from psycopg_pool import AsyncConnectionPool

from aether_mcp.security.gate import Gate
from aether_mcp.security.oauth import Provider
from aether_mcp.storage.memory import Memory
from aether_mcp.tools.api_gateway import Endpoint, register_gateway
from aether_mcp.tools.database import Reports, register_database
from aether_mcp.tools.expression import Expression, evaluate
from aether_mcp.tools.github_cloud import register_github
from aether_mcp.tools.meta_tools import register_meta
from aether_mcp.tools.registry import Registry
from aether_mcp.tools.workspace import Workspace, register_workspace

PROMPTS = {
    "api_audit": "Inspect the named HTTP profile using read operations. Summarize response structure and errors. Do not send writes.",
    "db_explorer": "Inspect the reporting schema before proposing a bounded read-only query. Bind values separately.",
    "repo_release_check": "Review repository commits, open pull requests and workflow results. List blockers without dispatching workflows.",
    "media_pipeline_plan": "Choose a render preset for the managed asset and describe its manifest. Ask before submitting a job.",
}


def names(variable: str) -> frozenset[str]:
    return frozenset(p.strip() for p in os.getenv(variable, "").split(",") if p.strip())


class Catalog:
    def __init__(
        self, gate: Gate, provider: Provider, reports: AsyncConnectionPool | None
    ):
        self.provider = provider
        self.registry = registry = Registry(gate, provider)
        project = os.getenv("AETHER_PROJECT", "default")
        self.workspace = Workspace(project, gate.cache)
        register_workspace(registry, self.workspace)
        register_meta(registry, gate.settings.name)
        registry.add("evaluate_safe_expression", "read", Expression, evaluate)
        self.reports: Reports | None = None
        if reports is not None:
            pairs: set[tuple[str, str]] = set()
            for item in names("AETHER_REPORT_TABLES"):
                schema, table = item.split(".")
                pairs.add((schema, table))
            self.reports = Reports(reports, frozenset(pairs))
        register_database(
            registry,
            memory=Memory(gate.pool, project) if gate.pool is not None else None,
            reports=self.reports,
        )
        repos = names("AETHER_GITHUB_REPOS")
        if repos:
            register_github(
                registry,
                repos,
                os.getenv("AETHER_GITHUB_TOKEN", ""),
                names("AETHER_WORKFLOWS"),
            )
        profiles = json.loads(os.getenv("AETHER_ENDPOINTS", "{}"))
        if profiles:
            register_gateway(registry, {k: Endpoint(**v) for k, v in profiles.items()})
        allowed = names("AETHER_PLUGINS")
        for plugin in entry_points(group="aether_mcp.tools"):
            if plugin.name in allowed:
                plugin.load()(registry)

    async def resource(self, uri: str) -> object:
        gate = self.registry.gate
        if uri == "cloud://config":
            return {"name": gate.settings.name, "tools": sorted(self.registry.tools)}
        if uri == "cloud://audit/recent" and gate.pool is not None:
            async with gate.pool.connection() as conn:
                rows = await conn.execute(
                    """SELECT request_id::text,recorded_at::text,scope,decision FROM aether_decisions ORDER BY recorded_at DESC LIMIT 50"""
                )
                return await rows.fetchall()
        if re.fullmatch("cloud://jobs/[0-9a-f]{32}", uri):
            record = await self.workspace.get("job:" + uri.split("/")[-1])
            if record:
                return json.loads(record)
        if uri.startswith("cloud://schema/") and self.reports:
            key = uri.removeprefix("cloud://schema/")
            result = await self.reports.sql_schema_introspect()
            visible = [r for r in result.rows if f"{r[0]}.{r[1]}" == key]
            if visible:
                return {"columns": result.columns, "rows": visible}
        raise ValueError("Resource unavailable")
