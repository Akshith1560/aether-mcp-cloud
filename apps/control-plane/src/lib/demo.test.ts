import { expect, test } from "vitest";
import { request, respond } from "./demo";
test("discovery", () =>
  expect(respond(request("tools/list", "", 1))).toMatchObject({
    id: 1,
    result: { tools: [{ name: "system.echo" }, { name: "system.status" }] },
  }));
test("echo preserves Unicode", () =>
  expect(respond(request("system.echo", "東京", 2))).toMatchObject({
    result: { content: [{ text: "東京" }] },
  }));
test("rejects oversized input", () =>
  expect(respond(request("system.echo", "a".repeat(513), 3))).toMatchObject({
    error: { code: -32602 },
  }));
test("rejects unknown methods", () =>
  expect(respond({ jsonrpc: "2.0", method: "unknown", id: 4 })).toMatchObject({
    error: { code: -32601 },
  }));
