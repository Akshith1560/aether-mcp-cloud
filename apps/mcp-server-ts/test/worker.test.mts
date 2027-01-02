import test from "node:test";
import assert from "node:assert/strict";
import worker from "../src/index.ts";

const PUBLIC_ORIGIN = "https://mcp.example.org";
type Backend = Parameters<typeof worker.fetch>[1]["BACKEND"]["fetch"];
const invoke = (init: RequestInit, fetch: Backend, path = "/mcp") =>
  worker.fetch(new Request(PUBLIC_ORIGIN + path, init), { PUBLIC_ORIGIN, BACKEND: { fetch } });

test("reject invalid requests before forwarding credentials", async () => {
  let calls = 0;
  for (const [init, path, status] of [
    [{ method: "PUT" }, "/mcp", 405],
    [{ headers: { origin: "https://other.example.org" } }, "/mcp", 403],
    [{ headers: { "content-length": "1048577" } }, "/mcp", 413],
    [{}, "/mcp?token=x", 404],
    [{}, "/metrics", 404],
  ] satisfies [RequestInit, string, number][]) assert.equal((await invoke(init, async () => { calls++; return new Response(); }, path)).status, status);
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
    async () => Response.redirect("https://other.example.org"),
    () => { throw Error("private"); },
  ]) {
    const result = await invoke({}, fetch);
    assert.equal(result.status, 502);
    assert.equal(await result.text(), "");
  }
});

test("reject oversized bodies without a declared length", async () => {
  const result = await invoke({method:"POST",body:"a".repeat(1048577)}, () => { throw Error(); });
  assert.equal(result.status,413);
});

test("serve static assets without forwarding credentials", async () => {
  const result = await worker.fetch(new Request(PUBLIC_ORIGIN,{headers:{authorization:"Bearer test"}}), {
    PUBLIC_ORIGIN, BACKEND: {fetch() { throw Error("Unexpected backend call"); }}, ASSETS:{async fetch(request){assert.equal(request.headers.get("authorization"),null);return new Response("ok");}},
  });
  assert.equal(await result.text(),"ok");
  assert.match(result.headers.get("Content-Security-Policy") ?? "",/frame-ancestors 'none'/);
});

test("the actual service binding checks credentials and executes MCP calls", async () => {
  const { default: core } = await import("../src/backend.ts");
  const { createHash } = await import("node:crypto");
  const env = { KEY_HASH:createHash("sha256").update("test").digest("hex") };
  const backend: Backend = request => core.fetch(request,env);
  const init: RequestInit & {headers: Record<string,string>} = {method:"POST",headers:{"content-type":"application/json",accept:"application/json, text/event-stream"},
    body:JSON.stringify({jsonrpc:"2.0",id:1,method:"tools/call",params:{name:"text_statistics",arguments:{text:"Hello 🌍"}}})};
  assert.equal((await invoke(init,backend)).status,401);
  init.headers.authorization="Bearer incorrect";
  assert.equal((await invoke(init,backend)).status,401);
  init.headers.authorization="Bearer test";
  const response=await invoke(init,backend);
  assert.equal(response.status,200);
  assert.deepEqual((await response.json()).result.structuredContent.data,{words:2,characters:7,bytes:10});
});
