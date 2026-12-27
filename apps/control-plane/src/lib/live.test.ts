import { afterEach, expect, test, vi } from "vitest";
import { connect, decode } from "./live";

afterEach(() => vi.unstubAllGlobals());

test("selects the matching event after progress notifications", () => {
  const text = 'data: {"method":"notifications/progress"}\r\n\r\ndata: {"id":3,"result":{"tools":[]}}\r\n\r\n';
  expect(decode(text, 3, true).result).toEqual({ tools: [] });
  expect(() => decode(text, 4, true)).toThrow();
});

test("initializes before listing, retaining the server session only on this client", async () => {
  const methods: string[] = [];
  vi.stubGlobal("fetch", async (url: string, init: RequestInit) => {
    expect(url).toBe("/mcp");
    expect(init.redirect).toBe("error");
    expect(init.credentials).toBe("omit");
    const headers = new Headers(init.headers);
    expect(headers.get("authorization")).toBe("Bearer test-key");
    expect(String(init.body)).not.toContain("test-key");
    const { id, method } = JSON.parse(String(init.body));
    methods.push(method);
    if (method === "initialize") return Response.json({ id, result: { protocolVersion: "2025-11-25" } }, {headers: {"Mcp-Session-Id":"session"}});
    expect(headers.get("Mcp-Session-Id")).toBe("session");
    if (!id) return new Response(null, {status:202});
    return Response.json({id,result:{tools:[]}});
  });
  const client = connect("test-key");
  expect(await client.list()).toEqual([]);
  await client.call("server_health", {});
  expect(methods).toEqual(["initialize","notifications/initialized","tools/list","tools/call"]);
});
