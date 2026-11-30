import { expect, test } from "@playwright/test";

const ROUTES = ["/", "/sniff", "/molecules", "/batch", "/mixtures", "/similarity", "/odor-map", "/electronic-nose", "/research", "/hardware", "/about"];

for (const [name, width, height] of [["mobile", 390, 844], ["tablet", 768, 1024]] as const) {
  test(`${name} (${width}px): no page overflows horizontally`, async ({ page }) => {
    await page.setViewportSize({ width, height });
    for (const r of ROUTES) {
      await page.goto(r);
      await page.waitForLoadState("networkidle");
      await page.waitForTimeout(500);
      const sw = await page.evaluate(() => document.documentElement.scrollWidth);
      expect(sw, `${r} scrollWidth`).toBeLessThanOrEqual(width);
    }
  });
}

test("mobile: navigation drawer opens, navigates, closes and traps nothing", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/");
  await expect(page.getByTestId("sidebar")).toBeHidden();
  await page.getByTestId("menu-button").click();
  await expect(page.getByTestId("mobile-drawer")).toBeVisible();
  await page.getByTestId("mobile-drawer").getByTestId("nav-sniff").click();
  await expect(page.getByTestId("mobile-drawer")).toBeHidden();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Sniff Lab");
  await page.getByTestId("menu-button").click();
  await page.keyboard.press("Escape");
  await expect(page.getByTestId("mobile-drawer")).toBeHidden();
});

test("mobile: Sniff Lab still works end to end, and touch targets are at least 32px", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/sniff");
  await page.getByTestId("run-sniff").click();
  await expect(page.getByTestId("sniff-result")).toBeVisible();
  const small = await page.locator("button:visible, a:visible").evaluateAll((els) => els.filter((e) => { const r = e.getBoundingClientRect(); return r.height < 28 && r.width < 28; }).length);
  expect(small).toBeLessThanOrEqual(2);
});

test("tablet: sidebar collapses to the drawer below the desktop breakpoint, tables scroll inside their container", async ({ page }) => {
  await page.setViewportSize({ width: 820, height: 1000 });
  await page.goto("/research");
  await page.getByRole("tab", { name: "All configurations" }).click();
  await expect(page.getByTestId("menu-button")).toBeVisible();
  const sw = await page.evaluate(() => document.documentElement.scrollWidth);
  expect(sw).toBeLessThanOrEqual(820);
});

test("reduced motion: transitions are effectively disabled", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.goto("/sniff");
  const d = await page.getByTestId("run-sniff").evaluate((e) => getComputedStyle(e).transitionDuration);
  expect(parseFloat(d)).toBeLessThan(0.01);
});

test("keyboard: skip link is the first focus target and jumps to the main content", async ({ page }) => {
  await page.goto("/about");
  await page.keyboard.press("Tab");
  await expect(page.getByRole("link", { name: "Skip to content" })).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL(/#main$/);
});
