import { test, expect } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";
for (const width of [320, 1280]) {
  test("Playground at " + width, async ({ page }) => {
    await page.setViewportSize({ width, height: 840 });
    await page.goto("/");
    const run = page.getByRole("button", { name: "Run request" });
    await page.getByLabel("Message").fill("x".repeat(512));
    await run.click();
    await expect(page.getByRole("status")).toContainText("#1");
    await expect(page.locator("section").last()).toContainText("x".repeat(512));
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth),
    ).toBe(width);
    await page.getByLabel("Operation").selectOption("tools/list");
    await run.click();
    await expect(page.locator("section").last()).toContainText("system.status");
    await page.getByLabel("Request history").click();
    await page.getByText("#1 · system.echo").click();
    await expect(page.getByLabel("Message")).toHaveValue("x".repeat(512));
    const violations = (
      await new AxeBuilder({ page }).analyze()
    ).violations.filter((v) =>
      ["serious", "critical"].includes(v.impact ?? ""),
    );
    expect(violations.map((v) => [v.id, v.nodes.map((n) => n.target)])).toEqual(
      [],
    );
  });
}
