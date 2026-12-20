import { test, expect } from "@playwright/test";
test("reduced motion keeps the static layers", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.goto("/");
  await expect(page.locator(".plates i")).toHaveCount(3);
  await expect(page.locator("canvas")).toHaveCount(0);
  await expect(page.getByLabel("Rotate logo in 3D")).toHaveCount(0);
});
test("3D control degrades gracefully without a WebGL context", async ({
  page,
}) => {
  await page.addInitScript(() => {
    Object.defineProperty(navigator, "hardwareConcurrency", { get: () => 8 });
    Object.defineProperty(HTMLCanvasElement.prototype, "getContext", {
      value: () => null,
    });
  });
  await page.goto("/");
  await page.getByLabel("Rotate logo in 3D").click();
  await expect(page.getByText("3D unavailable")).toBeVisible();
  await expect(page.locator(".plates i")).toHaveCount(3);
});
test("orbit and return to static mode on a capable renderer", async ({
  page,
}) => {
  await page.addInitScript(() => {
    Object.defineProperty(navigator, "hardwareConcurrency", { get: () => 8 });
  });
  await page.goto("/");
  const supported = await page.evaluate(() =>
    Boolean(
      document
        .createElement("canvas")
        .getContext("webgl2", { failIfMajorPerformanceCaveat: true }),
    ),
  );
  test.skip(!supported, "No accelerated WebGL2 context");
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  await page.getByLabel("Rotate logo in 3D").click();
  const canvas = page.locator(".mark canvas");
  await expect(canvas).toBeVisible();
  await expect
    .poll(() => canvas.evaluate((el) => el.getAttribute("data-engine")))
    .toContain("three");
  await canvas.hover();
  await page.mouse.down();
  await page.mouse.move(810, 182, { steps: 4 });
  await page.mouse.up();
  await page.getByLabel("Show static logo").click();
  await expect(canvas).toHaveCount(0);
  expect(errors).toEqual([]);
});
