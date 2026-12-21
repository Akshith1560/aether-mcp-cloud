import { test, expect } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";
test("command search supports quick toggles, keyboard selection and Escape", async ({
  page,
}) => {
  await page.goto("/");
  const trigger = page.getByRole("button", { name: "Search commands" });
  await trigger.click();
  for (let i = 0; i < 10; i++) await page.keyboard.press("Control+k");
  const search = page.getByLabel("Search tools and commands");
  await expect(search).toBeFocused();
  await search.fill("missing");
  await expect(page.getByText("No matching commands.")).toBeVisible();
  await search.fill("status");
  await search.press("Enter");
  await expect(page.getByLabel("Operation")).toHaveValue("system.status");
  await expect(trigger).toBeFocused();
  await page.keyboard.press("Meta+k");
  await expect(search).toBeFocused();
  await page.keyboard.press("Escape");
  await expect(trigger).toBeFocused();
});
test("appearance settings change and reset at 320px", async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 640 });
  await page.emulateMedia({ colorScheme: "light" });
  await page.goto("/");
  await page.getByRole("button", { name: "Control Center" }).click();
  const panel = page.getByRole("dialog");
  await panel.getByLabel("Theme").selectOption("dark");
  await expect(page.locator("html")).toHaveCSS("color-scheme", "dark");
  await panel.getByRole("switch", { name: "Reduce motion" }).click();
  await expect(panel.locator(".toggle span").first()).toBeVisible();
  await expect(page.getByLabel("Rotate logo in 3D")).toHaveCount(0);
  await panel.getByRole("slider").press("End");
  await expect(page.locator("pre").first()).toHaveCSS("font-size", "22px");
  expect(await panel.evaluate((el) => el.scrollWidth - el.clientWidth)).toBe(0);
  const report = await new AxeBuilder({ page }).analyze();
  expect(
    report.violations
      .filter((v) => ["serious", "critical"].includes(v.impact ?? ""))
      .map((v) => v.id),
  ).toEqual([]);
  await panel.getByText("Reset settings").click();
  await expect(page.locator("html")).toHaveCSS("color-scheme", "light");
  await page.keyboard.press("Escape");
  await expect(panel).toHaveCount(0);
});
