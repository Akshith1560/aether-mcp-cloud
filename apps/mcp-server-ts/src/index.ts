/** Same-origin playground and authenticated MCP service binding. */
interface Bindings {
  ASSETS?: { fetch(request: Request): Promise<Response> };
  PUBLIC_ORIGIN: string;
  BACKEND: { fetch(request: Request): Promise<Response> };
}

function deny(status: number): Response {
  return new Response(null, { status, headers: { "Cache-Control": "no-store" } });
}

export default {
  async fetch(request: Request, env: Bindings): Promise<Response> {
    const url = new URL(request.url);
    if (url.protocol !== "https:" || url.origin !== env.PUBLIC_ORIGIN) return deny(403);
    if (url.pathname !== "/mcp") {
      if (!env.ASSETS || !["GET", "HEAD"].includes(request.method)) return deny(404);
      const asset = await env.ASSETS.fetch(new Request(url, { method: request.method }));
      const headers = new Headers(asset.headers);
      headers.set("X-Content-Type-Options", "nosniff");
      headers.set("Referrer-Policy", "no-referrer");
      headers.set("Content-Security-Policy", "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'");
      return new Response(asset.body, { status: asset.status, headers });
    }
    if (url.search) return deny(404);
    if (!["GET", "POST", "DELETE"].includes(request.method)) return deny(405);
    const origin = request.headers.get("origin");
    if (origin !== null && origin !== url.origin) return deny(403);
    if (Number(request.headers.get("content-length")) > 1048576) return deny(413);

    // Keep the original host for SDK validation. Never forward cookies or proxy hints.
    const headers = new Headers();
    for (const name of [
      "accept", "authorization", "content-type", "origin", "last-event-id",
      "mcp-session-id", "mcp-protocol-version", "mcp-method", "mcp-name",
    ]) {
      const value = request.headers.get(name);
      if (value !== null) headers.set(name, value);
    }
    try {
      const chunks: Uint8Array<ArrayBuffer>[] = [];
      if (request.body) {
        const reader = request.body.getReader();
        let size = 0;
        for (;;) {
          const {done, value} = await reader.read();
          if (done) break;
          size += value.byteLength;
          if (size > 1048576) {
            await reader.cancel();
            return deny(413);
          }
          chunks.push(new Uint8Array(value));
        }
      }
      const upstream = await env.BACKEND.fetch(new Request(url, {
        method: request.method, body: chunks.length ? new Blob(chunks) : undefined,
        headers, redirect: "manual",
      }));
      if (upstream.status >= 300 && upstream.status < 400) return deny(502);
      const out = new Headers(upstream.headers);
      out.delete("set-cookie");
      out.set("cache-control", "no-store");
      return new Response(upstream.body, { status: upstream.status, headers: out });
    } catch {
      return deny(502);
    }
  },
};
