import { expect, test } from "@playwright/test";

test("playground presents the full AetherMCP workspace and runs its local demo", async ({
  page,
}) => {
  await page.goto("/");

  await expect(page.getByRole("link", { name: "AetherMCP Cloud" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "MCP Playground" })).toBeVisible();
  await expect(page.getByText("Explore tool calls in a browser-only sandbox.")).toBeVisible();
  await expect(page.getByRole("heading", { name: "Explore tool calls" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Keep the exchange close" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Prepare a client" })).toBeVisible();
  await expect(page.getByRole("contentinfo")).toContainText("This playground is a browser simulation.");

  await page.getByLabel("Message").fill("Editorial UI smoke test");
  await page.getByRole("button", { name: "Run request" }).click();
  await expect(page.getByRole("status")).toContainText("Request #1 completed");
  await expect(page.locator(".rpc-panel").nth(1).locator("pre")).toContainText(
    "Editorial UI smoke test",
  );
});

test("client setup keeps its offline flow clear in the editorial layout", async ({
  page,
}) => {
  await page.goto("/connect");

  await expect(page.getByRole("heading", { name: "Connect a client" })).toBeVisible();
  await expect(page.getByText("OFFLINE GENERATOR")).toBeVisible();
  await expect(page.getByText("The generator runs entirely in the loaded tab.")).toBeVisible();
  await page.getByLabel("HTTPS server URL").fill("https://example.org");
  await expect(page.locator("pre")).toContainText('url = "https://example.org/mcp"');
  await expect(page.getByRole("contentinfo")).toContainText("Client templates are for your review before use.");
});
