Follow the README roadmap in order. Use Python 3.12 and uv.
Run make check before committing. Commit each behavior with its tests.
Never log credentials or request bodies. Require explicit scopes, validate every
outbound destination including redirects, and enforce read-only SQL in Postgres.
Keep stdio stdout reserved for protocol frames. Document incomplete gates.
