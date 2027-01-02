# AetherMCP Cloud · Antigravity handoff

Open [the integration branch](https://github.com/Akshith1560/aether-mcp-cloud/tree/integration/cloud-platform) in Antigravity. Use the actual files and lockfiles in this checkout. No ZIP, chat transcript or local Codex state is needed.

```sh
git clone --branch integration/cloud-platform https://github.com/Akshith1560/aether-mcp-cloud.git
cd aether-mcp-cloud
git status -sb
git log -8 --oneline
```

For an existing checkout, save any local work first, fetch origin and switch to integration/cloud-platform. Read AGENTS.md before modifying code. Do not copy secrets into this public repo.

## History in UTC

| When | Commit | Work and reasoning |
| --- | --- | --- |
| 2026-12-20 19:16 | 8bcac41 | Initialized the Python security layer with scoped keys, URL screening and local quota checks. |
| 2026-12-20 19:27 | 957dcae | Added PostgreSQL decisions and an atomic Redis window for multiple replicas. |
| 2026-12-20 19:48 | 900009c | Built the Next.js playground. Keep the 3D mark opt-in to protect first paint and reduced motion. |
| 2026-12-21 09:32 | 3d29c91 | Added command search, keyboard focus restoration, settings and searchable history. |
| 2026-12-21 | eb7a9a8 | Added /connect. It generates settings locally and never tests credentials. |
| 2026-12-21 18:18 | 1908142 | Added PostgreSQL project memory with full-text fallback and optional pgvector. |
| 2026-12-21 18:24 | dbb6d48 | Added single-owner OAuth via MCP SDK, PKCE S256, dynamic registration and consent. |
| 2026-12-21 23:38 | b31ecf0 | Refresh replay now invalidates the grant. Clients must serialize refreshes. |
| 2026-12-21 23:43 | acf84b3 | Added PostgreSQL AST validation, read-only reports and tool dispatch with scope checks and audit events. Baseline passed 51 backend tests and all three CI workflows. |
| 2026-12-22 | integration/cloud-platform | Cloud workstation provisioning failed with HTTP 429. Work moved to GitHub Git objects and Actions on an isolated branch. Check the Actions runs for the exact revision. |

## Reproduce the baseline

Use Python 3.12 with uv, Node 24, pnpm 11.25.0 and Git. The source packages live under apps/. Third-party dependencies install from manifests and lockfiles. Do not commit .venv, node_modules, .env, private keys or browser caches.

```sh
make check
cd apps/control-plane
pnpm install --frozen-lockfile
pnpm typecheck && pnpm lint && pnpm test:unit && pnpm build
pnpm exec playwright install --with-deps chromium
pnpm test:e2e
```

For full integration coverage use **disposable** PostgreSQL with pgvector and Redis 7. Set TEST_DATABASE_URL, TEST_REDIS_URL and TEST_PGVECTOR=1. See .github/workflows/backend.yml. Tests create and remove database objects. Never run these against production. The browser test for 3D can skip on machines without WebGL2.

## Invariants

- The server chooses project, credential profiles, allowed tables and scopes. Never trust a client-supplied project ID.
- Keep PostgreSQL reporting roles separate from memory and audit writers. The query parser supplements database permissions.
- Keep raw credentials out of browser storage, logs, query strings and commits. Approval callbacks must be explicitly trusted.
- The playground uses simulated responses. Do not report live client interoperability based on the demo or generated snippets.
- No Vercel team was confirmed. No cloud credentials or production deployments are included.

## Integration update · 2026-12-26 UTC

- a95db97 and 7033d8a added pinned HTTPS profiles, GitHub operations, workspace state, arithmetic and media queueing. Inspect the server-side allowlists before enabling integrations. A queued job still needs a processing worker.
- 05d5a20 assembled the catalog and plugin registration. c2c8544 mounted the SDK transport and OAuth service together and added the local stdio entry point. See README for launch settings. The official SDK client tested both HTTP modes, progress, permission denial and local stdio. All 60 tests passed with temporary PostgreSQL, pgvector and Redis.
- Added the TypeScript edge adapter under apps/mcp-server-ts. Node 24 compiled it and three tests passed against a mock service binding. See its README for the binding contract. The backend workflow now packs compiled JS and declarations with npm.
- For a matching package set, select the latest successful [backend push run](https://github.com/Akshith1560/aether-mcp-cloud/actions/workflows/backend.yml?query=branch%3Aintegration%2Fcloud-platform+event%3Apush). Check the commit before downloading. The antigravity-handoff artifact contains tracked source including the frontend, Python wheel and sdist, edge tarball and SHA256SUMS. Run `sha256sum -c SHA256SUMS` from the extracted folder. Actions artifacts expire. The Git checkout remains the source of truth.
- Continue with a real backend binding, a restricted media worker and live playground integration. Validate each client against a staging HTTPS origin. Review the independent OAuth and CI hardening branches before merging. No production resources were provisioned.

### Container and artifact validation · 2026-12-26 UTC

7eccba9 passed the backend and control plane workflows. GitHub recorded the
[combined artifact](https://github.com/Akshith1560/aether-mcp-cloud/actions/runs/51922790186/artifacts/17902227127).
The Cloud workspace received HTTP 403 from artifact storage during download.
The backend workflow now downloads its own artifact and checks every digest,
the source archive, wheel and edge entry point on the runner.

Use the root README for the non-root Python image and local Redis Compose stack.
The local Docker builder required a trusted CA bundle via a BuildKit secret.
Check the separate container job before relying on the image. Compose has
been configuration-validated. The stack still needs a full TLS and OAuth test.

## Media worker · 2026-12-26 UTC

The 6b86ec5 backend run downloaded and verified the handoff on GitHub. The
local Redis Compose stack passed its health probe. The backend, frontend and
Lighthouse workflows all passed on that revision.

The new worker lives in apps/mcp-server-py/src/aether_mcp/worker.py.
Run one consumer per project with the optional compose.media.yaml overlay.
See the README for permissions, environment settings and a sample submission.
The worker uses Redis LMOVE to retain interrupted jobs and publishes the
output by atomic rename. Only operator-managed MP4 and Blender files are
supported. Use separate input and output directories for each project.
The CPU Cycles preset disables denoising because the Debian Blender build
lacks OpenImageDenoise. No user-supplied script or command is accepted.

tests/test_worker.py generates temporary inputs with FFmpeg and Blender.
The backend workflow runs Redis recovery in the integration job and
native rendering plus the media image build in the media job. Review both
before deployment. Remaining work includes multi-worker coordination,
output retention, live playground integration and the edge backend binding.

## 2026-12-27 UTC · Production and multi-worker update

- 506ee9e integrated main through af34c18, retaining the editorial design,
  current OAuth work and CI changes. 7d80b11 added Redis leases. Stop legacy
  consumers before switching. Start replicas against one Redis instance and
  shared output storage. The 15-minute lease exceeds the 10-minute rendering
  timeout. A fresh attempt gets a separate output filename. Expired attempts
  cannot overwrite the current status. All 78 integration tests passed,
  including concurrent consumption and recovery.
- The live Next.js client uses a same-origin /mcp handshake and discovers tools.
  Its key lives in memory. The default local build still runs the demo.
  See [deployment and rotation](apps/mcp-server-ts/README.md).
- [Production](https://aether-mcp.aethermcp-akshith1560.workers.dev/) is on
  Cloudflare Workers. The public Worker uses ASSETS for the static control
  plane and BACKEND for the private SDK service. Its workers.dev endpoint is
  disabled on the private service. The anonymous request returned 401.
  Chromium connected, called server_health and disconnected. The Python SDK
  also listed and called all three edge tools. No credentials belong in Git.
- This deployment is read-only. Python OAuth, database access, Redis and
  native FFmpeg/Blender processes remain outside the deployed Worker runtime.
  The multi-worker tests used local disposable services. No paid hosting or
  production data migration was performed.

### MCP worker test migration

The worker acceptance suite now uses TypeScript. In apps/mcp-server-ts, npm test checks types before running all six tests. All six passed under Node 24 and npm run build produced the worker bundle. Root make check passed lint, formatting, and mypy across 47 source files. Pytest reported 101 passed and 9 skipped. Skipped integrations remain unverified.
