"""HTTPS integrations restricted to operator-provisioned destinations."""

import asyncio
import hmac
import json
import secrets
import socket
import ssl
from dataclasses import dataclass, field
from http.client import HTTPSConnection
from time import monotonic
from typing import Literal
from urllib.parse import urlsplit

from pydantic import Field

from aether_mcp.security.ssrf import public_addresses
from aether_mcp.tools.registry import Arguments, Registry
from aether_mcp.tools.response_contracts import ConnectorError, reject_partial_failure

MAX_BYTES = 1_048_576


@dataclass(frozen=True)
class Endpoint:
    url: str = field(repr=False)
    token: str = field(default="", repr=False)
    query: str = ""
    signing_key: str = field(default="", repr=False)
    methods: tuple[str, ...] = ("GET", "HEAD")


class Request(Arguments):
    profile: str = Field(min_length=1, max_length=80, description="Named REST endpoint")
    cache_ttl_sec: int = Field(default=0, ge=0, le=300)
    method: Literal["GET", "HEAD"] = "GET"


class Mutation(Arguments):
    profile: str = Field(min_length=1, max_length=80)
    method: Literal["POST", "PUT", "PATCH", "DELETE"]
    body: dict[str, object] = Field(default_factory=dict)


class Graph(Arguments):
    profile: str = Field(min_length=1, max_length=80)
    variables: dict[str, object] = Field(default_factory=dict)


class Webhook(Arguments):
    profile: str = Field(min_length=1, max_length=80)
    payload: dict[str, object]


class Retryable(ConnectorError):
    def __init__(
        self, code: Literal["RATE_LIMITED", "TRANSIENT_FAILURE"] = "TRANSIENT_FAILURE"
    ):
        super().__init__(code)


def send(
    endpoint: Endpoint, method: str, payload: dict[str, object] | None = None
) -> object:
    parts = urlsplit(endpoint.url)
    host = parts.hostname
    if (
        not host
        or parts.scheme != "https"
        or parts.fragment
        or parts.port not in (443, None)
    ):
        raise ValueError("Invalid endpoint")
    address = min(public_addresses(endpoint.url))
    body = None if payload is None else json.dumps(payload, allow_nan=False).encode()
    if body and len(body) > MAX_BYTES:
        raise ValueError("Oversized body")
    headers = {"Accept": "application/json", "User-Agent": "AetherMCP"}
    if body:
        headers["Content-Type"] = "application/json"
    if endpoint.token:
        headers["Authorization"] = "Bearer " + endpoint.token
    if endpoint.signing_key and body:
        signature = hmac.new(endpoint.signing_key.encode(), body, "sha256").hexdigest()
        headers["X-Hub-Signature-256"] = "sha256=" + signature

    # Connect to the checked address. Verify TLS against the original hostname.
    context = ssl.create_default_context()
    conn = HTTPSConnection(host, timeout=8, context=context)
    try:
        with socket.create_connection((address, 443), timeout=8) as sock:
            conn.sock = context.wrap_socket(sock, server_hostname=host)
            target = (parts.path or "/") + ("?" + parts.query if parts.query else "")
            conn.request(method, target, body, headers)
            response = conn.getresponse()
            if response.status == 429:
                raise Retryable("RATE_LIMITED")
            if response.status >= 500:
                raise Retryable()
            if response.status in (401, 403):
                raise ConnectorError("AUTHORIZATION_DENIED")
            if not 200 <= response.status < 300:
                raise ConnectorError("SCHEMA_MISMATCH")
            raw = response.read(MAX_BYTES + 1)
            if len(raw) > MAX_BYTES:
                raise ValueError("Oversized response")
            if response.status == 204 or method == "HEAD":
                return {"status": response.status}
            try:
                payload = json.loads(raw)
            except (json.JSONDecodeError, UnicodeDecodeError):
                raise ConnectorError("SCHEMA_MISMATCH") from None
            reject_partial_failure(payload)
            return payload
    finally:
        conn.close()


async def read(endpoint: Endpoint, method: str = "GET") -> object:
    for attempt in range(3):
        try:
            return await asyncio.to_thread(send, endpoint, method)
        except Retryable:
            if attempt == 2:
                raise
            await asyncio.sleep(0.25 * 2**attempt + secrets.randbelow(100) / 1000)
    raise RuntimeError("Request failed")


def register_gateway(registry: Registry, endpoints: dict[str, Endpoint]) -> None:
    cache: dict[tuple[str, str], tuple[float, object]] = {}

    def resolve(name: str, kind: str) -> Endpoint:
        entry = endpoints.get(name)
        if entry is None or kind not in entry.methods:
            raise ValueError("Profile unavailable")
        return entry

    async def get(args: Request) -> object:
        """Retrieve JSON or status from a configured HTTPS endpoint."""
        endpoint = resolve(args.profile, args.method)
        key = (args.profile, args.method)
        item = cache.get(key)
        if args.cache_ttl_sec and item and item[0] > monotonic():
            return item[1]
        value = await read(endpoint, args.method)
        if args.cache_ttl_sec:
            cache[key] = (monotonic() + args.cache_ttl_sec, value)
        return value

    async def mutate(args: Mutation) -> object:
        """Send a single authorized REST mutation. Writes are never retried."""
        endpoint = resolve(args.profile, args.method)
        result = await asyncio.to_thread(send, endpoint, args.method, args.body)
        cache.clear()
        return result

    async def graph(args: Graph) -> object:
        """Run an operator-reviewed, fixed GraphQL query with supplied variables."""
        endpoint = resolve(args.profile, "GRAPHQL")
        if not endpoint.query.lstrip().startswith("query "):
            raise ValueError("Missing query")
        data: dict[str, object] = {"query": endpoint.query, "variables": args.variables}
        return await asyncio.to_thread(send, endpoint, "POST", data)

    async def dispatch(args: Webhook) -> object:
        """Deliver a signed JSON event once to an approved destination."""
        endpoint = resolve(args.profile, "WEBHOOK")
        if not endpoint.signing_key:
            raise ValueError("Missing signature key")
        return await asyncio.to_thread(send, endpoint, "POST", args.payload)

    registry.add("http_request_json", "read", Request, get)
    registry.add("http_mutate_json", "write", Mutation, mutate)
    registry.add("graphql_query", "read", Graph, graph)
    registry.add("dispatch_webhook", "write", Webhook, dispatch)
