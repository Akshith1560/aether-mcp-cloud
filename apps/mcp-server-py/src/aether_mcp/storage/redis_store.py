from hashlib import sha256
from uuid import UUID

from redis.asyncio import Redis

# Use a single server clock and atomic check/insert across all replicas.
_WINDOW = """
local t = redis.call('TIME')
local now = tonumber(t[1])*1000000 + tonumber(t[2])
redis.call('ZREMRANGEBYSCORE', KEYS[1], '-inf', now - 60000000)
if redis.call('ZCARD', KEYS[1]) >= tonumber(ARGV[1]) then return 0 end
redis.call('ZADD', KEYS[1], now, ARGV[2])
redis.call('EXPIRE', KEYS[1], 61)
return 1
"""


async def admit(client: Redis, digest: str, limit: int, request_id: UUID) -> bool:
    key = "aether:quota:" + sha256(digest.encode()).hexdigest()
    result = await client.execute_command(  # type: ignore[no-untyped-call]
        "EVAL", _WINDOW, 1, key, limit, str(request_id)
    )
    return bool(result)
