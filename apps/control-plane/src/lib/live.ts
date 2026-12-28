type Rpc = { id?: number; result?: Record<string, unknown>; error?: { code: number } };
export type Tool = { name: string; description?: string; inputSchema: Record<string, unknown> };

export function decode(text: string, id: number, stream: boolean): Rpc {
  const frames = stream
    ? text.split(/\r?\n\r?\n/).map(block => block.split(/\r?\n/)
        .filter(line => line.startsWith("data:")).map(line => line.slice(5)).join("\n"))
    : [text];
  for (const frame of frames) {
    if (!frame.trim()) continue;
    const value = JSON.parse(frame);
    if (value.id === id) return value;
  }
  throw new Error("Missing MCP reply");
}

export function connect(token: string) {
  let id = 0;
  let version = "2025-11-25";
  let session = "";
  async function send(method: string, params: object, notify = false) {
    const current = ++id;
    const headers = new Headers({
      Authorization: "Bearer " + token, "Content-Type": "application/json",
      Accept: "application/json, text/event-stream",
    });
    if (session) headers.set("Mcp-Session-Id", session);
    if (method !== "initialize") headers.set("MCP-Protocol-Version", version);
    const response = await fetch("/mcp", {
      method: "POST", headers, cache: "no-store", credentials: "omit", redirect: "error",
      signal: AbortSignal.timeout(30000),
      body: JSON.stringify({ jsonrpc: "2.0", id: notify ? undefined : current, method, params }),
    });
    if (!response.ok) throw new Error("HTTP " + response.status);
    session = response.headers.get("Mcp-Session-Id") || session;
    if (notify) return {};
    const reply = decode(await response.text(), current, response.headers.get("content-type")?.includes("text/event-stream") ?? false);
    if (reply.error || !reply.result) throw new Error("MCP request failed");
    return reply.result;
  }
  return {
    async list() {
      const init = await send("initialize", { protocolVersion: version, capabilities: {}, clientInfo: { name: "Aether Playground", version: "1.0" } });
      if (typeof init.protocolVersion !== "string") throw new Error("Invalid handshake");
      version = init.protocolVersion;
      await send("notifications/initialized", {}, true);
      const { tools } = await send("tools/list", {});
      if (!Array.isArray(tools)) throw new Error("Invalid catalog");
      return tools as Tool[];
    },
    call: (name: string, args: object) => send("tools/call", { name, arguments: args }),
  };
}
