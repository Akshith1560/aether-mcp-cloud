export const clients = [
  "OpenAI Codex",
  "VS Code",
  "Cursor",
  "Google Antigravity",
  "Claude Code",
] as const;
export type Client = (typeof clients)[number];

export function endpoint(input: string): string | null {
  const value = input.trim();
  // Only accept an origin and the fixed MCP path. Never copy URL credentials,
  // query values, or arbitrary shell syntax into a generated command.
  if (!/^https:\/\/[a-z0-9.-]+(?::[0-9]{1,5})?(?:\/mcp)?\/?$/i.test(value))
    return null;
  try {
    const url = new URL(value);
    if (!["/", "/mcp", "/mcp/"].includes(url.pathname) || url.port === "0")
      return null;
    return url.origin + "/mcp";
  } catch {
    return null;
  }
}
export function generate(client: Client, input: string) {
  const url = endpoint(input);
  if (!url) return null;
  const json = (obj: object) => JSON.stringify(obj, null, 2);
  const token = "AETHER_MCP_TOKEN";
  const name = "aether_cloud";
  switch (client) {
    case "OpenAI Codex":
      return {
        file: "config.toml",
        content: `[mcp_servers.${name}]
url = "${url}"
bearer_token_env_var = "${token}"
startup_timeout_sec = 20
tool_timeout_sec = 60`,
        note: "Merge into ~/.codex/config.toml and set AETHER_MCP_TOKEN in the Codex environment. Verify with codex mcp list.",
      };
    case "VS Code":
      return {
        file: "mcp.json",
        content: json({
          servers: {
            [name]: {
              type: "http",
              url,
              headers: { Authorization: "Bearer ${input:aether-token}" },
            },
          },
          inputs: [
            {
              type: "promptString",
              id: "aether-token",
              description: "AetherMCP access token",
              password: true,
            },
          ],
        }),
        note: "Merge into .vscode/mcp.json. VS Code prompts for the token when you start the server.",
      };
    case "Cursor":
      return {
        file: "mcp.json",
        content: json({
          mcpServers: {
            [name]: {
              url,
              headers: { Authorization: "Bearer ${env:AETHER_MCP_TOKEN}" },
            },
          },
        }),
        note: "Merge into ~/.cursor/mcp.json. Set AETHER_MCP_TOKEN before starting Cursor.",
      };
    case "Google Antigravity":
      return {
        file: "mcp_config.json",
        content: json({
          mcpServers: {
            [name]: {
              serverUrl: url,
              headers: { Authorization: "Bearer <YOUR_TOKEN>" },
            },
          },
        }),
        note: "Replace the placeholder in your private Antigravity MCP configuration. Never commit a populated file.",
      };
    case "Claude Code":
      return {
        file: "Terminal",
        content: `claude mcp add --transport http ${name} ${url}
claude mcp list`,
        note: "For an OAuth-enabled server, run these commands and authenticate from /mcp in Claude Code.",
      };
  }
}
