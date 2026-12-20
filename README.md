# AetherMCP Cloud

A cloud-native Model Context Protocol (MCP) platform for remote AI clients.

**Early development** · Python 3.12 · MIT

AetherMCP aims to let clients such as Codex, VS Code, Cursor and Claude
use a shared set of tools through Streamable HTTP. The first release of the
source covers security primitives. There is no running MCP endpoint yet.

## Run the checks

Install Git, Make, Python 3.12 and [uv](https://docs.astral.sh/uv/).
No API keys or external services are required for the tests.

```sh
git clone https://github.com/Akshith1560/aether-mcp-cloud.git
cd aether-mcp-cloud
make check
```

The command installs locked dependencies, checks formatting, runs Ruff and
strict mypy, then executes pytest. Use `make test` to run only the tests.

## What works today

| Component | Behavior |
| --- | --- |
| [Configuration](apps/mcp-server-py/src/aether_mcp/config.py) | Validates the key digest, explicit permissions and request limit |
| [Authorization](apps/mcp-server-py/src/aether_mcp/security/auth.py) | Checks one bearer key against a SHA-256 digest and enforces the required scope |
| [Rate limiting](apps/mcp-server-py/src/aether_mcp/security/rate_limit.py) | Tracks accepted calls over a rolling minute within one process |
| [Request gate](apps/mcp-server-py/src/aether_mcp/security/gate.py) | Applies authorization and quota checks, then writes JSON decisions to stderr |
| [URL screening](apps/mcp-server-py/src/aether_mcp/security/ssrf.py) | Rejects restricted addresses, including mixed public and private DNS results |

See [.env.example](.env.example) for environment variables. Keep credentials
outside Git. URL screening alone cannot secure outbound requests. The future
transport must connect to a validated address and repeat checks on redirects.

## Roadmap

1. Finish the security and storage layer with OAuth, durable audit storage, Postgres and Redis.
2. Add tools, resources and prompts for APIs, GitHub, databases and media jobs.
3. Serve MCP over Streamable HTTP and verify client compatibility.
4. Build the TypeScript edge service and web control plane.
5. Validate containers, deployment workflows and end-to-end setup.

## Contributing

Read [AGENTS.md](AGENTS.md), include tests for behavior changes and run
`make check` before opening a pull request. See the [MIT license](LICENSE).

## Auditing requests

Create a single `Gate(settings, Audit())` per process. Call
`gate.check(authorization_header, required_scope)` with a server-selected
scope before dispatch. Successful checks return a request UUID. Denied
requests leave the quota intact. Each decision emits one JSON line with
the timestamp, request UUID, scope and outcome. Configure a log collector
for retention. These events describe authorization, not tool completion.

Use `SafeFormatter` on diagnostic handlers to mask common credential
patterns after interpolation. Filtering is best effort. Keep raw bodies,
credentials and untrusted exception text out of diagnostic messages.
