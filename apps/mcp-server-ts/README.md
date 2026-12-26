# MCP edge adapter

Run `npm ci && npm run build && npm test && npm pack` on Node 24.
Use dist/index.js as the Worker entry point. Bind BACKEND to a separate
Worker service that serves the Python application or forwards to its fixed,
trusted origin while preserving Host. Set PUBLIC_ORIGIN to the exact HTTPS
origin used by AETHER_ORIGIN. Route only /mcp here. Route discovery and OAuth
to Python on that same origin.

The adapter passes bearer challenges and streams responses. Python remains
responsible for token verification, scopes, quotas and enforcing the body
limit for requests without Content-Length. The tests use a mock binding.
A production binding and Cloudflare deployment are still required.
