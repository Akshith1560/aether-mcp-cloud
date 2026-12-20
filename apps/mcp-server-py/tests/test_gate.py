import hashlib
import json
import logging
import secrets
from io import StringIO

import pytest

from aether_mcp.config import Settings
from aether_mcp.security.gate import Gate, RateLimited
from aether_mcp.security.redaction import SafeFormatter
from aether_mcp.storage.audit import Audit


@pytest.mark.asyncio
async def test_gate_audits_without_credentials() -> None:
    stream = StringIO()
    token = secrets.token_urlsafe()
    settings = Settings(
        database_url=None,
        redis_url=None,
        key_hash=hashlib.sha256(token.encode()).hexdigest(),
        scopes="read",
        rate_limit=1,
    )
    gate = Gate(settings, Audit(stream))
    header = "Bearer " + token
    with pytest.raises(PermissionError):
        await gate.check("", "read")
    with pytest.raises(PermissionError):
        await gate.check(header, "admin")
    request_id = await gate.check(header, "read")
    with pytest.raises(RateLimited):
        await gate.check(header, "read")
    assert token not in stream.getvalue()
    assert settings.key_hash not in stream.getvalue()
    events = [json.loads(line) for line in stream.getvalue().splitlines()]
    assert [e["decision"] for e in events] == [
        "denied",
        "denied",
        "allowed",
        "rate_limited",
    ]
    assert events[2]["request_id"] == str(request_id)
    assert len({e["request_id"] for e in events}) == 4


@pytest.mark.parametrize(
    "template",
    [
        "Bearer %s",
        "password=%s",
        '{"api_key": "%s"}',
        "postgresql://user:%s@host/db",
        "Cookie: session=%s",
    ],
)
def test_log_filter(template: str) -> None:
    secret = secrets.token_hex(6)
    stream = StringIO()
    logger = logging.getLogger("test.redaction")
    logger.propagate = False
    handler = logging.StreamHandler(stream)
    handler.setFormatter(SafeFormatter())
    logger.addHandler(handler)
    try:
        raise ValueError("client_secret=" + secret)
    except ValueError:
        logger.exception(template, secret)
    logger.removeHandler(handler)
    assert secret not in stream.getvalue()
    assert "[REDACTED]" in stream.getvalue()
