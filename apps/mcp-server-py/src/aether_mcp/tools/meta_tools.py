"""Built-in diagnostics with no external service dependencies."""

from time import monotonic

from aether_mcp.tools.registry import Arguments, Registry


def register_meta(registry: Registry, name: str) -> None:
    started = monotonic()

    async def health(_: Arguments) -> dict[str, object]:
        """Report server identity, uptime and active tool count."""
        return {
            "name": name,
            "uptime_seconds": int(monotonic() - started),
            "tools": len(registry.tools),
        }

    async def discover(_: Arguments) -> list[dict[str, str]]:
        """List installed capabilities and their required permissions."""
        return [
            {"name": t.name, "scope": t.scope, "description": t.description}
            for t in registry.tools.values()
        ]

    registry.add("server_health", "read", Arguments, health)
    registry.add("discover_tools", "read", Arguments, discover)
