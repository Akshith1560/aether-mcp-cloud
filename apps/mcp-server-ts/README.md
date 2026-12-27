# AetherMCP on Cloudflare

The public Worker serves the static Next.js playground and passes /mcp to
the private aether-mcp-core Worker over the BACKEND service binding. The core
uses the official MCP TypeScript SDK with stateless HTTP, JSON responses and a
single read-only bearer credential. It exposes server_health, text_statistics
and convert_time. It has no access to the Python registry, Redis or media files.

## Rebuild

Use Node 24 and pnpm 11.25.0. From apps/mcp-server-ts run

```sh
npm ci
npm run build && npm test
(cd ../control-plane && pnpm install --frozen-lockfile && NEXT_PUBLIC_DEMO_MODE=false AETHER_STATIC=true pnpm build)
```

For an authenticated Cloudflare account with a workers.dev subdomain,
check PUBLIC_ORIGIN in wrangler.jsonc against the desired HTTPS origin.
Deploy the private worker first. On a new account or for rotation, use
`npx wrangler secret put KEY_HASH --config wrangler.core.jsonc` and supply
the lowercase SHA-256 hex digest of a new high-entropy key without a newline.
Store the original key privately. Changing the digest invalidates the old key.
Wrangler preserves existing secrets during normal deployments.

```sh
npx wrangler deploy --config wrangler.core.jsonc
# Set the digest here for the first deployment.
npx wrangler deploy --config wrangler.jsonc
```

Check that an anonymous POST to /mcp returns 401, then use the browser
playground to call server_health. To roll back, restore a compatible version
of each Worker in Cloudflare's deployment history. The public Worker checks
the request origin, caps bodies at 1 MiB, strips cookies and refuses redirects.
Keep the core private. A Python backend with OAuth requires separate hosting
and forwarding of authorization and discovery routes.
