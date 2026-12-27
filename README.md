# AetherMCP Cloud


[Live Cloudflare playground](https://aether-mcp.aethermcp-akshith1560.workers.dev/) · [Edge deployment guide](apps/mcp-server-ts/README.md)

The public deployment serves three read-only tools through a private service binding. The Python service below is a separate deployment option.
A cloud-native Model Context Protocol (MCP) platform for remote AI clients.

**Early development** · Python 3.12 · MIT

The Python service supports Streamable HTTP at `/mcp` and local stdio.
See the [Antigravity handoff](ANTIGRAVITY_HANDOFF.md) for source, checks and remaining work.

## Run the service

From `apps/mcp-server-py`, export the settings in the root .env.example using
a private secret manager. Set AETHER_KEY_HASH, AETHER_ORIGIN (public HTTPS
origin without a path) and AETHER_CALLBACKS (exact trusted redirects).
Run `PYTHONPATH=src uv run --locked python -m aether_mcp`. The default
listener is 127.0.0.1:8000. Terminate TLS at a reverse proxy that preserves
Host and streams responses without buffering. Check /healthz and /readyz.
Use a bearer token on /mcp. The admin scope protects /metrics.

For local stdio also set AETHER_MCP_TOKEN to the key matching the digest
and append `--transport stdio`. The same catalog and scopes apply.
Stateless HTTP is the default. Session IDs in stateful mode live in one process.

## Run the checks

Install Git, Make, Python 3.12 and [uv](https://docs.astral.sh/uv/).
No API keys or external services are required for the tests.

```sh
git clone --branch integration/cloud-platform https://github.com/Akshith1560/aether-mcp-cloud.git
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
| [Rate limiting](apps/mcp-server-py/src/aether_mcp/security/rate_limit.py) | Tracks accepted calls over a rolling minute in memory or across replicas with Redis |
| [Request gate](apps/mcp-server-py/src/aether_mcp/security/gate.py) | Applies authorization and quota checks, then writes JSON decisions to stderr |
| [URL screening](apps/mcp-server-py/src/aether_mcp/security/ssrf.py) | Rejects restricted addresses, including mixed public and private DNS results |

See [.env.example](.env.example) for environment variables. Keep credentials
outside Git. URL screening alone cannot secure outbound requests. Keep outbound profiles restricted to trusted destinations.

## Roadmap

1. Harden the standalone OAuth service and project memory for deployment.
2. Add tools, resources and prompts for APIs, GitHub, databases and media jobs.
3. Serve MCP over Streamable HTTP and verify client compatibility.
4. Build the TypeScript edge service and web control plane.
5. Validate containers, deployment workflows and end-to-end setup.

## Contributing

Read [AGENTS.md](AGENTS.md), include tests for behavior changes and run
`make check` before opening a pull request. See the [MIT license](LICENSE).

## Auditing requests

Use one `async with open_gate(settings, Audit()) as gate` per process. Call
`await gate.check(authorization_header, required_scope)` with a server-selected
scope before dispatch. Successful checks return a request UUID. Denied
requests leave the quota intact. Each decision emits one JSON line with
the timestamp, request UUID, scope and outcome. Configure a log collector
for retention. These events describe authorization, not tool completion.

Use `SafeFormatter` on diagnostic handlers to mask common credential
patterns after interpolation. Filtering is best effort. Keep raw bodies,
credentials and untrusted exception text out of diagnostic messages.

## Optional storage

Export `DATABASE_URL` for PostgreSQL audit persistence. From
`apps/mcp-server-py`, run `PYTHONPATH=src uv run --locked python -m aether_mcp.storage.postgres`
once with schema creation privileges. Use a runtime role with INSERT on
`aether_decisions`. Set a retention policy appropriate to your deployment.

Export `REDIS_URL` to share a 60-second window across replicas. Redis must
support Lua scripts. Use TLS for remote services. Leave either variable
unset to disable that backend. Configured backend errors propagate and
prevent dispatch. Redis admission and PostgreSQL logging are separate
operations, so a failed audit write can still consume quota.

To run the integration test, set `TEST_DATABASE_URL` and `TEST_REDIS_URL`
to fresh disposable instances before running `make check`. The test creates
a table and writes records. Without both variables the test skips.

## Browser playground

[Open in Codespaces](https://codespaces.new/Akshith1560/aether-mcp-cloud) ·
[Deploy the demo to Vercel](https://vercel.com/new/clone?repository-url=https%3A%2F%2Fgithub.com%2FAkshith1560%2Faether-mcp-cloud%2Ftree%2Fmain%2Fapps%2Fcontrol-plane)

Use Node 24 and pnpm 11.25.0 in `apps/control-plane`. Run
`pnpm install --frozen-lockfile` and `pnpm dev`. For verification run
`pnpm typecheck && pnpm lint && pnpm test && pnpm build`, then
`pnpm exec playwright install chromium` and `pnpm test:e2e`.

The sandbox defaults to `NEXT_PUBLIC_DEMO_MODE=true`. Choose system.echo,
enter a message and run it. Switch to tools/list to see the sample schemas.
History restores requests until reload. All responses come from a browser
simulation. Use sample data only. Set the Vercel root to `apps/control-plane`.

Control Center switches between regular, clear and tinted glass.
On capable devices, select **Rotate logo in 3D** and drag the layers.
Select **Show static logo** to return. Reduced motion keeps the static
version. This is a visual feature with no effect on the JSON-RPC demo.

### Playground shortcuts

Press **⌘K** or **Ctrl+K** to search tools and commands. Press Enter to
choose the first match, or Escape to close. Choosing a tool changes the
editor without executing a request. The sliders button opens Control
Center with theme, glass, JSON size, reduced motion and static logo options.
System accessibility preferences still apply. Settings reset on reload.

Open History to search by tool name, message or request number. Restoring
a past exchange displays its original request and simulated response.
The editor keeps request contents in tab memory until reload. Never paste
credentials or private data into the playground.

### Client configuration

Open **Connect a client** from the playground footer or visit `/connect`.
Enter the HTTPS origin of a trusted server or its exact `/mcp` address.
Choose a client and copy the generated snippet. Downloaded files are
templates to merge into your existing settings. Never overwrite a client
configuration without checking it first.

The generator runs entirely in the loaded tab. It does not probe the host,
issue credentials or configure an account. The Antigravity template needs
a private token substitution. Claude Code requires a server with OAuth.
The browser demo cannot be used as a live MCP endpoint. Client templates
have automated format checks but still need live interoperability testing.

## Project memory

The PostgreSQL migration also creates a full-text index on project notes.
For optional cosine similarity, have an administrator enable the vector
extension in the target database and rerun the migration. The migration
does not install extensions. Grant the runtime role SELECT, INSERT and
UPDATE on aether_notes and SELECT, INSERT, UPDATE and DELETE on
aether_embeddings when present.

Construct Memory with a trusted project ID derived from authorization.
Supply an Embedding with the same model and dimension for storage and
retrieval, or omit it to use PostgreSQL full-text search. Replacing a note
without a vector removes its old embedding. These are storage APIs. They
do not contact an embedding service. Set TEST_PGVECTOR=1 with a disposable
test database to exercise extension creation and similarity search.

## Single-owner OAuth service

Run the authorization component independently from `apps/mcp-server-py`.
The MCP resource at `/mcp` is still under development. The authorization
service alone cannot run tools.

1. Generate a high-entropy owner key in a password manager. Set
   `AETHER_KEY_HASH` to its lowercase SHA-256 hex digest. Keep the raw
   key private. It can both approve grants and authenticate direct calls.
2. Set `AETHER_ORIGIN` to the public HTTPS origin without a path. Set
   `AETHER_CALLBACKS` to a comma-separated list of exact trusted callback
   URLs. Use HTTPS or an HTTP loopback IP with the client's fixed port.
   Queries, fragments and wildcards are unsupported.
3. Set `AETHER_SCOPES` explicitly and keep permissions minimal. Use Redis
   6.2+ with GETDEL for multiple replicas. Without Redis, a restart loses
   registrations and grants, and all requests must reach the same process.
4. Run behind a trusted TLS proxy. Disable URL query and body logging at
   every layer. Apply ingress rate limits to registration and consent.

```sh
PYTHONPATH=src uv run --locked uvicorn aether_mcp.auth_service:create_app \
  --factory --no-access-log --host 0.0.0.0 --port "${PORT:-8000}"
```

Discover the issuer at `/.well-known/oauth-authorization-server/oauth`
and resource metadata at `/.well-known/oauth-protected-resource/mcp`.
Public clients register at `/oauth/register` with token endpoint auth
method `none`. Use authorization code with S256 PKCE at `/oauth/authorize`.
Verify the origin, callback and scopes before approving a connection.
Consent requests expire after five minutes. Codes are single-use and
expire after 60 seconds. Exchange at `/oauth/token`. Access tokens last
up to 15 minutes. Refresh tokens rotate on use. All tokens from one
approval expire at most 24 hours after the initial exchange. Reusing a
spent refresh token or calling `/oauth/revoke` with a valid token invalidates
the whole grant, including its rotated tokens. Serialize refreshes per
client session. This service is intended for development.

Call `await gate.check(header, required_scope, oauth=provider)` using the
provider initialized for the same deployment. The owner's quota is shared
across clients. Only the deployment's configured scopes can be granted.

## Read-only reports

Construct `Reports` with a separate, read-only PostgreSQL connection pool
and a frozen set of allowed (schema, relation) pairs. Use a non-owner
role with SELECT only on reviewed reporting views and USAGE on their
schemas. Exclude private application tables, untrusted functions and
unreviewed views. The allowlist works at relation level. Enforce column
and tenant restrictions in the database.

`sql_query_readonly` supports a restricted SELECT grammar and plain
EXPLAIN SELECT. Qualify relations, omit semicolons and bind scalar values
as `$1`, `$2`, etc. Default limits are 100 rows and 5 seconds, with a
maximum of 500 rows. The result includes columns, rows and a truncation
flag. `sql_schema_introspect` returns readable columns, indexes and foreign
key targets within the same allowlist. Both run inside rollback-only
read-only transactions. Set AETHER_REPORT_DATABASE_URL to enable reporting.

### Tool registration

Create a single `Registry(gate, oauth=provider)` per authorized project.
Use `register_database(registry, reports=reports, memory=memory)` to
enable the following operations. Omitting either backend removes its
tools. Bind the project and reporting allowlist on the server, independently
of caller arguments.

| Operation | Required scope | Input |
| --- | --- | --- |
| `sql_schema_introspect` | read | Empty object |
| `sql_query_readonly` | read | Statement, optional parameters, limit and timeout_ms |
| `memory_upsert` | write | Key, body and optional embedding |
| `memory_semantic_search` | read | Query, optional limit and embedding |

Dispatch with `await registry.run(name, arguments, authorization_header)`.
The result includes a request ID and duration. Tool completion events go
to the audit stream. Their request IDs correlate with gate decisions.
Caller and argument fingerprints use a random registry-local HMAC key.
They cannot correlate calls across restarts or replicas. The PostgreSQL
audit table stores gate decisions only. Both transports use the same registry.

## Container checks

Run `bash scripts/test-container.sh` from the repository root with Docker
and OpenSSL installed. The script builds the backend, starts it without
root privileges on a read-only filesystem, checks readiness and verifies
that anonymous MCP requests return HTTP 401. It removes the test container.
For a corporate TLS proxy, pass `--secret id=ca,src=/path/to/trusted-ca-bundle.pem`.
The optional CA bundle is available only during dependency installation.

For a local stack, export the three required settings described above and run
`docker compose up --build -d`. The API listens on loopback port 8000.
Redis runs on an internal network with a persistent volume. This configuration
uses stderr auditing and leaves PostgreSQL features disabled. Stop with
`docker compose down`. Keep the Redis volume private because it contains
authorization state.

## Managed media jobs

Use Redis 7 and a shared media directory across worker replicas. Set AETHER_MEDIA_ROOT to an absolute
directory dedicated to this project. Create inputs and outputs inside it.
Give UID 65532 read access to inputs and write access to outputs. Use only
administrator-reviewed, self-contained assets. Blender scenes can reference
other files even with auto-execution disabled. Never mount untrusted uploads,
credentials or private project files in this container.

```sh
docker compose -f compose.yaml -f compose.media.yaml up --build -d
```

The worker has no public port and only joins the internal Redis network.
For a native development run with FFmpeg and Blender installed, set REDIS_URL,
AETHER_PROJECT and AETHER_MEDIA_ROOT and run
`PYTHONPATH=src uv run --locked python -m aether_mcp.worker` in apps/mcp-server-py.

With write scope, call media_job_submit with
`{"asset":"demo","preset":"thumbnail"}` for inputs/demo.mp4.
Vertical crops to 1080×1920, master encodes H.264, and thumbnail saves a PNG.
The cycles preset renders frame 1 of inputs/demo.blend on CPU with denoising disabled for compatibility with distribution Blender builds.
With read scope, poll media_job_status with the returned job_id.
The completed record names the file under outputs. Unique attempt IDs prevent concurrent
submissions for one asset from overwriting each other. Job records expire
after 24 hours. Manage output retention separately. Interrupted renders retry
on restart. Rendering times out after ten minutes. Redis leases expire after 15 minutes. Workers for the
same project must share storage and the Redis instance.
