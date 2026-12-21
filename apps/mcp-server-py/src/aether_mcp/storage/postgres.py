from uuid import UUID

from psycopg_pool import AsyncConnectionPool

from aether_mcp.config import Scope
from aether_mcp.storage.audit import Decision


async def migrate(pool: AsyncConnectionPool) -> None:
    async with pool.connection() as conn:
        await conn.execute("SELECT pg_advisory_xact_lock(72832103)")
        await conn.execute("""
            CREATE TABLE IF NOT EXISTS aether_notes (
                project text NOT NULL, note_key text NOT NULL, body text NOT NULL,
                tokens tsvector GENERATED ALWAYS AS (to_tsvector('simple',body)) STORED,
                PRIMARY KEY(project,note_key)
            )
        """)
        await conn.execute(
            "CREATE INDEX IF NOT EXISTS aether_terms ON aether_notes USING gin(tokens)"
        )
        vector = await (
            await conn.execute("SELECT 1 FROM pg_extension WHERE extname='vector'")
        ).fetchone()
        if vector:
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS aether_embeddings (
                    project text NOT NULL, note_key text NOT NULL,
                    model text NOT NULL, embedding vector NOT NULL,
                    PRIMARY KEY(project,note_key),
                    FOREIGN KEY(project,note_key) REFERENCES aether_notes ON DELETE CASCADE
                )
            """)
        await conn.execute("""
            CREATE TABLE IF NOT EXISTS aether_decisions (
                request_id uuid PRIMARY KEY,
                recorded_at timestamptz NOT NULL DEFAULT clock_timestamp(),
                scope text NOT NULL CHECK (scope IN ('read','write','admin')),
                decision text NOT NULL CHECK (decision IN ('allowed','denied','rate_limited'))
            )
        """)
        await conn.execute(
            "CREATE INDEX IF NOT EXISTS aether_recent ON aether_decisions(recorded_at DESC)"
        )


async def persist(
    pool: AsyncConnectionPool, request_id: UUID, scope: Scope, decision: Decision
) -> None:
    async with pool.connection() as conn:
        await conn.execute(
            "INSERT INTO aether_decisions(request_id,scope,decision) VALUES (%s,%s,%s)",
            (request_id, scope, decision),
        )


async def main() -> None:
    import os

    dsn = os.environ["DATABASE_URL"]
    if not dsn.strip():
        raise ValueError("DATABASE_URL must be set")
    async with AsyncConnectionPool(
        dsn, min_size=1, max_size=1, timeout=5, open=False
    ) as pool:
        await migrate(pool)


if __name__ == "__main__":
    import asyncio

    asyncio.run(main())
