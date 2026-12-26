/** Cloudflare Worker for the /mcp route. OAuth stays on the same public origin. */
interface Bindings {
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
    if (url.pathname !== "/mcp" || url.search) return deny(404);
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
      const upstream = await env.BACKEND.fetch(new Request(request, {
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
