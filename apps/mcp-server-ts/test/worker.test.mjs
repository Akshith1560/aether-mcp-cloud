import test from "node:test";
import assert from "node:assert/strict";
import worker from "../src/index.ts";

const PUBLIC_ORIGIN = "https://mcp.example.org";
const invoke = (init, fetch, path = "/mcp") =>
  worker.fetch(new Request(PUBLIC_ORIGIN + path, init), { PUBLIC_ORIGIN, BACKEND: { fetch } });

test("reject invalid requests before forwarding credentials", async () => {
  let calls = 0;
  for (const [init, path, status] of [
    [{ method: "PUT" }, "/mcp", 405],
    [{ headers: { origin: "https://other.example.org" } }, "/mcp", 403],
    [{ headers: { "content-length": "1048577" } }, "/mcp", 413],
    [{}, "/mcp?token=x", 404],
    [{}, "/metrics", 404],
  ]) assert.equal((await invoke(init, () => calls++, path)).status, status);
  assert.equal(calls, 0);
});

test("stream the backend result and preserve MCP session headers", async () => {
  const result = await invoke({
    method: "POST", body: "{}", headers: { cookie: "private", authorization: "Bearer test" },
  }, async request => {
    assert.equal(request.headers.get("authorization"), "Bearer test");
    assert.equal(request.headers.get("cookie"), null);
    assert.equal(request.redirect, "manual");
    assert.equal(await request.text(), "{}");
    return new Response("data: ok\n\n", { headers: {
      "mcp-session-id": "session", "set-cookie": "private", "content-type": "text/event-stream",
    } });
  });
  assert.equal(result.headers.get("mcp-session-id"), "session");
  assert.equal(result.headers.get("set-cookie"), null);
  assert.equal(result.headers.get("cache-control"), "no-store");
  assert.equal(await result.text(), "data: ok\n\n");
});

test("block redirects and hide failure details", async () => {
  for (const fetch of [
    () => Response.redirect("https://other.example.org"),
    () => { throw Error("private"); },
  ]) {
    const result = await invoke({}, fetch);
    assert.equal(result.status, 502);
    assert.equal(await result.text(), "");
  }
});
