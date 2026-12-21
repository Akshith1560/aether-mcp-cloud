import { test, expect } from "vitest";
import { generate, endpoint } from "./connect";
test.each([
  "https://example.org",
  "https://example.org/",
  "https://example.org/mcp/",
])("normalizes %s", (url) =>
  expect(endpoint(url)).toBe("https://example.org/mcp"),
);
test.each([
  "http://example.org",
  "https://user@example.org",
  "https://example.org?token=value",
  "https://example.org/#secret",
  "https://example.org:99999",
  "https://example.org/mcp;exit",
  "https://example.org\ncommand",
])("rejects %s", (url) => expect(generate("Claude Code", url)).toBeNull());
test("client templates use the expected configuration roots", () => {
  const url = "https://example.org:8080/mcp";
  expect(generate("OpenAI Codex", url)?.content).toContain(
    'bearer_token_env_var = "AETHER_MCP_TOKEN"',
  );
  expect(
    JSON.parse(generate("VS Code", url)!.content).servers.aether_cloud.url,
  ).toBe(url);
  expect(
    JSON.parse(generate("Cursor", url)!.content).mcpServers.aether_cloud.url,
  ).toBe(url);
  expect(
    JSON.parse(generate("Google Antigravity", url)!.content).mcpServers
      .aether_cloud.serverUrl,
  ).toBe(url);
  expect(generate("Claude Code", url)?.content).toContain(
    "--transport http aether_cloud " + url,
  );
});
