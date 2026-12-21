"""Project-scoped notes with optional caller-supplied embeddings."""

import json
import math
from dataclasses import dataclass

from psycopg_pool import AsyncConnectionPool


@dataclass(frozen=True)
class Embedding:
    model: str
    values: tuple[float, ...]

    def serialize(self) -> str:
        if (
            not self.model.strip()
            or len(self.model) > 128
            or not 1 <= len(self.values) <= 16000
        ):
            raise ValueError("Invalid embedding model or dimensions")
        if (
            not all(math.isfinite(v) and abs(v) <= 1e10 for v in self.values)
            or max(map(abs, self.values)) < 1e-12
        ):
            raise ValueError("Invalid embedding values")
        return json.dumps(self.values, allow_nan=False)


@dataclass(frozen=True)
class Match:
    key: str
    body: str
    score: float


@dataclass(frozen=True)
class Memory:
    pool: AsyncConnectionPool
    project: str

    def __post_init__(self) -> None:
        if not self.project.strip() or len(self.project) > 128:
            raise ValueError("Invalid project")

    async def upsert(
        self, key: str, body: str, embedding: Embedding | None = None
    ) -> None:
        if not key.strip() or len(key) > 256 or not body.strip() or len(body) > 64000:
            raise ValueError("Invalid note")
        vector = embedding.serialize() if embedding else None
        async with self.pool.connection() as conn:
            await conn.execute(
                """
                INSERT INTO aether_notes(project,note_key,body) VALUES (%s,%s,%s)
                ON CONFLICT (project,note_key) DO UPDATE SET body=excluded.body
            """,
                (self.project, key, body),
            )
            if embedding:
                await conn.execute(
                    """
                    INSERT INTO aether_embeddings(project,note_key,model,embedding)
                    VALUES (%s,%s,%s,%s::vector)
                    ON CONFLICT (project,note_key) DO UPDATE
                    SET model=excluded.model,embedding=excluded.embedding
                """,
                    (self.project, key, embedding.model, vector),
                )
            else:
                row = await (
                    await conn.execute(
                        "SELECT to_regclass('aether_embeddings') IS NOT NULL"
                    )
                ).fetchone()
                if row and row[0]:
                    await conn.execute(
                        "DELETE FROM aether_embeddings WHERE project=%s AND note_key=%s",
                        (self.project, key),
                    )

    async def search(
        self, query: str, *, limit: int = 10, embedding: Embedding | None = None
    ) -> list[Match]:
        if not 1 <= limit <= 50 or not query.strip() or len(query) > 2048:
            raise ValueError("Invalid query or limit")
        async with self.pool.connection() as conn:
            await conn.execute("SET TRANSACTION READ ONLY")
            await conn.execute("SET LOCAL statement_timeout='5s'")
            if embedding:
                rows = await conn.execute(
                    """
                  SELECT note_key,body,1-(embedding <=> %s::vector) AS score
                  FROM aether_notes JOIN aether_embeddings USING(project,note_key)
                  WHERE project=%s AND model=%s AND vector_dims(embedding)=%s
                  ORDER BY score DESC,note_key LIMIT %s
                """,
                    (
                        embedding.serialize(),
                        self.project,
                        embedding.model,
                        len(embedding.values),
                        limit,
                    ),
                )
            else:
                rows = await conn.execute(
                    """
                  SELECT note_key,body,ts_rank_cd(tokens,q) AS score
                  FROM aether_notes,plainto_tsquery('simple',%s) AS q
                  WHERE project=%s AND tokens @@ q
                  ORDER BY score DESC,note_key LIMIT %s
                """,
                    (query, self.project, limit),
                )
            return [Match(*row) for row in await rows.fetchall()]
