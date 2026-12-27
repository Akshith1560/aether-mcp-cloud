"""OAuth Client ID Metadata Document (CIMD) resolution with SSRF pinning.

Implements draft-ietf-oauth-client-id-metadata-document-03 and MCP 2026-07-28:
- HTTPS-only client_id URLs with non-empty path and no query, fragment, userinfo,
  or dot-segments.
- Optional operator host allowlist for private deployments.
- DNS resolution and IP pinning via public_addresses() to prevent SSRF/DNS rebinding.
- Strict 32 KiB body cap, 3-second timeout, no automatic redirects.
- Exact byte-for-byte client_id comparison without URL normalization.
- Public PKCE-only enforcement (token_endpoint_auth_method == "none", no secret).
"""

import asyncio
import json
import re
import socket
import ssl
from dataclasses import dataclass
from http.client import HTTPSConnection
from urllib.parse import urlsplit

from aether_mcp.security.ssrf import public_addresses

MAX_METADATA_BYTES = 32_768
FETCH_TIMEOUT_SECONDS = 3.0
MIN_CACHE_TTL = 60
MAX_CACHE_TTL = 3600
DEFAULT_CACHE_TTL = 300
_MAX_AGE_RE = re.compile(r"(?:^|,)\s*max-age\s*=\s*(\d+)", re.IGNORECASE)


@dataclass(frozen=True)
class ResolvedClientMetadata:
    client_id: str
    redirect_uris: tuple[str, ...]
    client_name: str | None
    token_endpoint_auth_method: str
    ttl_seconds: int


def is_cimd_client_id(client_id: str) -> bool:
    return client_id.startswith("https://")


def validate_client_id_url(
    client_id: str, allowed_hosts: frozenset[str] = frozenset()
) -> tuple[str, int, str]:
    """Validate a CIMD client_id URL and return (host, port, request_target)."""
    if not client_id or len(client_id) > 2048 or any(c.isspace() for c in client_id):
        raise ValueError("Invalid CIMD client_id URL")
    parts = urlsplit(client_id)
    if (
        parts.scheme != "https"
        or not parts.hostname
        or parts.username is not None
        or parts.password is not None
        or parts.query != ""
        or parts.fragment != ""
        or "\\" in client_id
        or "%" in parts.netloc
    ):
        raise ValueError(
            "CIMD client_id must be a clean HTTPS URL without query or fragment"
        )
    if not parts.path or parts.path == "/":
        raise ValueError("CIMD client_id URL must include a non-root path")
    segments = parts.path.split("/")
    if any(seg in {".", ".."} for seg in segments):
        raise ValueError("CIMD client_id path must not contain dot-segments")
    host = parts.hostname.lower()
    if allowed_hosts and host not in allowed_hosts:
        raise ValueError("CIMD host is not in the configured allowlist")
    port = parts.port or 443
    return host, port, parts.path


def parse_cache_ttl(cache_control: str | None) -> int:
    if not cache_control:
        return DEFAULT_CACHE_TTL
    lowered = cache_control.lower()
    if "no-store" in lowered or "no-cache" in lowered:
        return MIN_CACHE_TTL
    match = _MAX_AGE_RE.search(cache_control)
    if not match:
        return DEFAULT_CACHE_TTL
    return max(MIN_CACHE_TTL, min(MAX_CACHE_TTL, int(match.group(1))))


def validate_metadata_payload(
    client_id: str, raw_body: bytes, cache_control: str | None = None
) -> ResolvedClientMetadata:
    if len(raw_body) > MAX_METADATA_BYTES:
        raise ValueError("CIMD metadata document exceeds 32 KiB limit")
    try:
        data = json.loads(raw_body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("CIMD metadata document is not valid UTF-8 JSON") from exc
    if not isinstance(data, dict):
        raise TypeError("CIMD metadata document must be a JSON object")
    # Exact byte-for-byte comparison with no URL normalization (IETF CIMD draft Section 3/4)
    if data.get("client_id") != client_id:
        raise ValueError(
            "CIMD document client_id does not match request client_id exactly"
        )
    auth_method = data.get("token_endpoint_auth_method", "none")
    if auth_method != "none" or data.get("client_secret"):
        raise ValueError(
            "Only public PKCE clients (token_endpoint_auth_method=none) are supported"
        )
    raw_uris = data.get("redirect_uris")
    if (
        not isinstance(raw_uris, list)
        or not raw_uris
        or not all(isinstance(u, str) and u for u in raw_uris)
    ):
        raise ValueError("CIMD metadata document must include non-empty redirect_uris")
    client_name = data.get("client_name")
    if client_name is not None and not isinstance(client_name, str):
        raise ValueError("CIMD client_name must be a string")
    return ResolvedClientMetadata(
        client_id=client_id,
        redirect_uris=tuple(raw_uris),
        client_name=client_name[:120] if client_name else None,
        token_endpoint_auth_method="none",
        ttl_seconds=parse_cache_ttl(cache_control),
    )


def _fetch_sync(
    client_id: str, allowed_hosts: frozenset[str] = frozenset()
) -> ResolvedClientMetadata:
    host, port, path = validate_client_id_url(client_id, allowed_hosts)
    addresses = public_addresses(client_id)
    pinned_ip = min(addresses)

    context = ssl.create_default_context()
    conn = HTTPSConnection(host, port, timeout=FETCH_TIMEOUT_SECONDS, context=context)
    try:
        raw_sock = socket.create_connection(
            (pinned_ip, port), timeout=FETCH_TIMEOUT_SECONDS
        )
        conn.sock = context.wrap_socket(raw_sock, server_hostname=host)
        conn.request(
            "GET",
            path,
            headers={
                "Host": host if port == 443 else f"{host}:{port}",
                "Accept": "application/json",
                "User-Agent": "AetherMCP-CIMD/1.0",
            },
        )
        res = conn.getresponse()
        if res.status != 200:
            raise ValueError(f"CIMD fetch returned unexpected status {res.status}")
        ctype = (res.getheader("Content-Type") or "").split(";")[0].strip().lower()
        if ctype != "application/json":
            raise ValueError("CIMD response must have Content-Type application/json")
        body = res.read(MAX_METADATA_BYTES + 1)
        return validate_metadata_payload(
            client_id, body, res.getheader("Cache-Control")
        )
    finally:
        conn.close()


async def fetch_client_metadata(
    client_id: str, allowed_hosts: frozenset[str] = frozenset()
) -> ResolvedClientMetadata:
    return await asyncio.to_thread(_fetch_sync, client_id, allowed_hosts)
