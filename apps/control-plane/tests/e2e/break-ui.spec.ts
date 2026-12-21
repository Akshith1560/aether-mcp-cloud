import { test, expect } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";
for (const width of [320, 1280]) {
  test("Playground at " + width, async ({ page }) => {
    await page.setViewportSize({ width, height: 840 });
    await page.goto("/");
    await page.getByRole("button", { name: "Control Center" }).click();
    await page.getByLabel("Glass appearance").selectOption("regular");
    await page.keyboard.press("Escape");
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
for (const colorScheme of ["light", "dark"] as const) {
  test(colorScheme + " theme", async ({ page }) => {
    await page.emulateMedia({ colorScheme, reducedMotion: "reduce" });
    await page.goto("/");
    await page.getByRole("button", { name: "Control Center" }).click();
    await page.getByLabel("Glass appearance").selectOption("regular");
    await page.keyboard.press("Escape");
    await expect(page.locator("html")).toHaveCSS("color-scheme", colorScheme);
    await page.getByLabel("Message").press("Enter");
    await expect(page.getByRole("status")).toContainText("#1");
    const report = await new AxeBuilder({ page }).analyze();
    expect(
      report.violations
        .filter((v) => ["critical", "serious"].includes(v.impact ?? ""))
        .map((v) => v.id),
    ).toEqual([]);
  });
}
for (const colorScheme of ["light", "dark"] as const) {
  for (const variant of ["clear", "tinted"]) {
    test(colorScheme + " " + variant, async ({ page }) => {
      await page.emulateMedia({ colorScheme });
      await page.goto("/");
      await page.getByRole("button", { name: "Control Center" }).click();
      await page.getByLabel("Glass appearance").selectOption(variant);
      await page.keyboard.press("Escape");
      await expect(page.locator("header")).toHaveAttribute(
        "data-glass",
        variant,
      );
      const report = await new AxeBuilder({ page }).analyze();
      expect(
        report.violations
          .filter((v) => ["critical", "serious"].includes(v.impact ?? ""))
          .map((v) => v.id),
      ).toEqual([]);
    });
  }
}
