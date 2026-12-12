import { expect, test } from "@playwright/test";

const SECTIONS: Array<[string, string, string]> = [
  ["home", "/", "AI Smell Lab"], ["sniff", "/sniff", "Sniff Lab"], ["molecules", "/molecules", "Molecule Explorer"], ["batch", "/batch", "Batch Analyzer"],
  ["mixtures", "/mixtures", "Mixture Lab"], ["similarity", "/similarity", "Molecular Similarity"], ["odor-map", "/odor-map", "Odor Map"],
  ["electronic-nose", "/electronic-nose", "Electronic Nose"], ["research", "/research", "Research Dashboard"], ["hardware", "/hardware", "Hardware Lab"], ["about", "/about", "About & Limitations"],
];
const theme = (page: import("@playwright/test").Page) => page.evaluate(() => document.documentElement.dataset.theme);

test("every one of the 11 sections is reachable from the sidebar and has its own heading and title", async ({ page }) => {
  await page.goto("/");
  for (const [id, path, title] of SECTIONS) {
    await page.getByTestId(`nav-${id}`).click();
    await expect(page).toHaveURL(new RegExp(`${path === "/" ? "/$" : path}$`));
    await expect(page.getByRole("heading", { level: 1 })).toHaveText(title);
    await expect(page.getByTestId(`nav-${id}`)).toHaveAttribute("aria-current", "page");
    if (path !== "/") await expect(page).toHaveTitle(`${title} · AI Smell Lab`);
  }
});

test("breadcrumb and API status are shown and the API reports online", async ({ page }) => {
  await page.goto("/sniff");
  await expect(page.getByRole("navigation", { name: "Breadcrumb" })).toContainText("Sniff Lab");
  await expect(page.getByTestId("api-status")).toContainText("API online");
});

test.describe("theme", () => {
  test.use({ colorScheme: "dark" });
  test("a first-time visitor gets LIGHT mode even when the operating system prefers dark", async ({ page }) => {
    await page.goto("/");
    expect(await theme(page)).toBe("light");
    await expect(page.getByTestId("theme-light")).toHaveAttribute("aria-pressed", "true");
  });
});

test("night mode applies everywhere, persists across navigation and reload, and is applied before first paint", async ({ page }) => {
  await page.addInitScript(() => { document.addEventListener("DOMContentLoaded", () => { (window as unknown as Record<string, unknown>).__themeAtDCL = document.documentElement.dataset.theme; }); });
  await page.goto("/");
  expect(await theme(page)).toBe("light");
  const lightBg = await page.evaluate(() => getComputedStyle(document.body).backgroundColor);
  const lightFg = await page.evaluate(() => getComputedStyle(document.body).color);
  await page.getByTestId("theme-dark").click();
  expect(await theme(page)).toBe("dark");
  // body transitions background-color/color over 0.25s; poll until the transition settles to the dark palette
  await expect.poll(() => page.evaluate(() => getComputedStyle(document.body).backgroundColor)).toBe("rgb(21, 25, 23)");
  await expect.poll(() => page.evaluate(() => getComputedStyle(document.body).color)).toBe("rgb(240, 242, 236)");
  const darkBg = await page.evaluate(() => getComputedStyle(document.body).backgroundColor);
  expect(darkBg).not.toBe(lightBg);
  expect(await page.evaluate(() => getComputedStyle(document.body).color)).not.toBe(lightFg);
  expect(await page.evaluate(() => localStorage.getItem("asl-theme"))).toBe("dark");
  for (const id of ["research", "odor-map", "hardware"]) { await page.getByTestId(`nav-${id}`).click(); expect(await theme(page)).toBe("dark"); }
  await page.reload();
  expect(await theme(page)).toBe("dark");
  expect(await page.evaluate(() => (window as unknown as Record<string, unknown>).__themeAtDCL)).toBe("dark");   // no flash of the wrong theme
  await page.getByTestId("theme-light").click();
  expect(await theme(page)).toBe("light");
});

test("the system option follows the OS preference once chosen", async ({ page }) => {
  await page.emulateMedia({ colorScheme: "dark" });
  await page.goto("/");
  await page.getByTestId("theme-system").click();
  expect(await theme(page)).toBe("dark");
  await page.emulateMedia({ colorScheme: "light" });
  await expect.poll(() => theme(page)).toBe("light");
});

test("charts and canvas respect the theme (odor map redraws with theme-specific colours)", async ({ page }) => {
  await page.goto("/odor-map");
  const canvas = page.getByTestId("odor-canvas");
  await expect(canvas).toBeVisible();
  const sample = () => canvas.evaluate((c: HTMLCanvasElement) => { const g = c.getContext("2d")!; const d = g.getImageData(0, 0, c.width, c.height).data; let r = 0, n = 0; for (let i = 0; i < d.length; i += 4 * 97) { if ((d[i + 3] ?? 0) > 40) { r += (d[i] ?? 0) + (d[i + 1] ?? 0) + (d[i + 2] ?? 0); n++; } } return n ? r / n : 0; });
  await expect.poll(sample).toBeGreaterThan(0);
  const light = await sample();
  await page.getByTestId("theme-dark").click();
  await expect.poll(async () => Math.abs((await sample()) - light)).toBeGreaterThan(20);
});
