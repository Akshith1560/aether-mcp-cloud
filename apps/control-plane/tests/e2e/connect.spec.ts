import { expect, test } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";
test("client config generation stays offline and recovers from invalid input", async ({
  page,
  context,
}) => {
  await page.setViewportSize({ width: 320, height: 780 });
  await page.goto("/connect", { waitUntil: "networkidle" });
  await context.setOffline(true);
  const url = page.getByLabel("HTTPS server URL");
  await url.fill("https://example.org?token=value");
  await expect(page.getByText(/without credentials/)).toBeVisible();
  await expect(page.locator("pre")).toHaveCount(0);
  await url.fill("https://example.org");
  await expect(page.locator("pre")).toContainText(
    'url = "https://example.org/mcp"',
  );
  await page.getByRole("button", { name: "VS Code" }).click();
  const download = page.waitForEvent("download");
  await page.getByText("Download").click();
  const file = await download;
  expect(file.suggestedFilename()).toBe("mcp.json");
  const stream = await file.createReadStream();
  let text = "";
  for await (const chunk of stream) text += chunk.toString();
  expect(JSON.parse(text).servers.aether_cloud.url).toBe(
    "https://example.org/mcp",
  );
  await page.getByRole("button", { name: "Claude Code" }).click();
  await expect(page.getByText("Download")).toHaveCount(0);
  await expect(page.locator("pre")).toContainText("claude mcp add");
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(
    320,
  );
  await context.setOffline(false);
  // Wait for finite CSS transitions (e.g. .connect .clients button 140ms swap)
  // to finish before running axe color-contrast checks.
  await page.evaluate(async () => {
    await new Promise<void>((resolve) => requestAnimationFrame(() => resolve()));
    await Promise.all(
      document
        .getAnimations({ subtree: true })
        .filter((a) => a.effect?.getComputedTiming().iterations !== Infinity)
        .map((a) => a.finished.catch(() => undefined)),
    );
  });
  const report = await new AxeBuilder({ page }).analyze();
  expect(
    report.violations
      .filter((v) => ["serious", "critical"].includes(v.impact ?? ""))
      .map((v) => v.id),
  ).toEqual([]);
});
