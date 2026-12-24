# Security Policy

## Supported Branches

| Branch | Security Support |
| --- | --- |
| `main` / `integration/cloud-platform` | Active |

## Reporting a Vulnerability

Please **do not** open public GitHub issues for security vulnerabilities, OAuth/scope bypasses, SSRF findings, or credential leaks.

Report vulnerabilities privately via GitHub Security Advisories (`Security` -> `Advisories` -> `Report a vulnerability`) on `Akshith1560/aether-mcp-cloud`.

## MCP & Cloud Security Invariants

- **SSRF Pinning**: Outbound HTTP integrations resolve and pin public IP addresses via `security/ssrf.py` (`public_addresses`) and enforce a 1 MiB response cap.
- **Scoped Tool Dispatch**: Tools execute only through registered schemas (`tools/registry.py`) without logging raw inputs or secrets; arithmetic uses a bounded 128-node AST evaluator without exponentiation.
- **OAuth & MCP 2026-07-28 Roadmap**: Consent responses enforce strict CSP, `Cache-Control: no-store`, `X-Frame-Options: DENY`, and `X-Content-Type-Options: nosniff`. Dynamic Client Registration (`register_client`) is scheduled for migration to OAuth Client ID Metadata Documents (CIMD) with SSRF controls ahead of the July 2027 MCP 2026-07-28 removal floor.
