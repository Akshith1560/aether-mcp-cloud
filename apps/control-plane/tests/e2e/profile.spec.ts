import { expect, test } from "@playwright/test";

test("preferences fit narrow screens and survive a reload", async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 720 });
  await page.goto("/");
  await page.getByRole("button", { name: /· Profile$/ }).click();
  const field = page.getByLabel("Display name", { exact: true });
  await field.fill("Reader");
  await page.getByRole("button", { name: "Save preferences" }).click();
  await page.reload();
  await page.getByRole("button", { name: "Reader · Profile" }).click();
  await expect(field).toHaveValue("Reader");
  for (const width of [320, 390, 430]) {
    await page.setViewportSize({ width, height: 740 });
    expect(await page.locator("dialog.device-profile").evaluate(el => el.scrollWidth - el.clientWidth)).toBe(0);
  }
});
