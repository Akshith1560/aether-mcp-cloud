"""Tests for MCP 2026-07-28 Client ID Metadata Documents (CIMD) and RFC 9207 iss."""

import json

import pytest

from aether_mcp.security.cimd import (
    MAX_METADATA_BYTES,
    is_cimd_client_id,
    parse_cache_ttl,
    validate_client_id_url,
    validate_metadata_payload,
)


def test_cimd_url_validation_accepts_clean_https_path() -> None:
    client_id = "https://client.example.org/oauth/client-metadata.json"
    assert is_cimd_client_id(client_id) is True
    host, port, path = validate_client_id_url(client_id)
    assert (host, port, path) == (
        "client.example.org",
        443,
        "/oauth/client-metadata.json",
    )


@pytest.mark.parametrize(
    "bad_url",
    [
        "http://client.example.org/meta.json",
        "https://client.example.org",
        "https://client.example.org/",
        "https://client.example.org/meta.json?foo=bar",
        "https://client.example.org/meta.json#frag",
        "https://user:pass@client.example.org/meta.json",
        "https://client.example.org/../secret.json",
        "https://client.example.org/./meta.json",
        r"https://client.example.org\@evil.org/meta.json",
    ],
)
def test_cimd_url_validation_rejects_unsafe_urls(bad_url: str) -> None:
    with pytest.raises(ValueError):
        validate_client_id_url(bad_url)


def test_cimd_host_allowlist_enforced() -> None:
    url = "https://untrusted.example.org/meta.json"
    with pytest.raises(ValueError, match="allowlist"):
        validate_client_id_url(url, frozenset({"trusted.example.org"}))
    host, _, _ = validate_client_id_url(
        "https://trusted.example.org/meta.json", frozenset({"trusted.example.org"})
    )
    assert host == "trusted.example.org"


def test_cimd_payload_requires_exact_client_id_and_pkce_public() -> None:
    cid = "https://client.example.org/meta.json"
    valid = json.dumps(
        {
            "client_id": cid,
            "client_name": "Example Agent",
            "redirect_uris": ["http://127.0.0.1:8080/callback"],
            "token_endpoint_auth_method": "none",
        }
    ).encode("utf-8")
    meta = validate_metadata_payload(cid, valid, "public, max-age=600")
    assert meta.client_id == cid
    assert meta.client_name == "Example Agent"
    assert meta.redirect_uris == ("http://127.0.0.1:8080/callback",)
    assert meta.ttl_seconds == 600

    # No URL normalization permitted: trailing slash or case mismatch must fail
    mismatched = json.dumps(
        {
            "client_id": "https://CLIENT.example.org/meta.json",
            "redirect_uris": ["http://127.0.0.1:8080/callback"],
            "token_endpoint_auth_method": "none",
        }
    ).encode("utf-8")
    with pytest.raises(ValueError, match="does not match"):
        validate_metadata_payload(cid, mismatched)

    # Confidential clients rejected
    confidential = json.dumps(
        {
            "client_id": cid,
            "redirect_uris": ["http://127.0.0.1:8080/callback"],
            "token_endpoint_auth_method": "client_secret_basic",
            "client_secret": "not-allowed",
        }
    ).encode("utf-8")
    with pytest.raises(ValueError, match="public PKCE"):
        validate_metadata_payload(cid, confidential)

    # Oversized document rejected
    with pytest.raises(ValueError, match="32 KiB"):
        validate_metadata_payload(cid, b"x" * (MAX_METADATA_BYTES + 1))


def test_cimd_cache_ttl_clamping() -> None:
    assert parse_cache_ttl(None) == 300
    assert parse_cache_ttl("no-store") == 60
    assert parse_cache_ttl("max-age=5") == 60
    assert parse_cache_ttl("public, max-age=999999") == 3600
    assert parse_cache_ttl("max-age=420") == 420
