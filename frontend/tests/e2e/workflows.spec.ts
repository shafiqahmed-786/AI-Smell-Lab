import { expect, test } from "@playwright/test";

const CLASSES = ["Coffee", "Vanilla", "Mint", "Lemon", "Banana", "Wood Smoke", "Unknown / Insufficient confidence"];

test("Sniff Lab: Coffee sniff calls the real API and shows sensors, e-nose verdict and molecular profile", async ({ page }) => {
  const calls: string[] = [];
  page.on("request", (r) => { if (r.url().includes("/api/v1/sniff")) calls.push(r.method()); });
  await page.goto("/sniff");
  await page.getByTestId("sample-coffee").click();
  await page.getByTestId("run-sniff").click();
  await expect(page.getByTestId("sniff-result")).toBeVisible();
  expect(calls).toEqual(["OPTIONS", "POST"].filter((m) => calls.includes(m)));      // CORS preflight (cross-origin) then POST
  expect(calls).toContain("POST");
  for (let i = 1; i <= 8; i++) await expect(page.getByTestId(`channel-bar-${i}`)).toBeVisible();
  const heights = await page.getByTestId(/channel-bar-/).evaluateAll((els) => els.map((e) => (e as HTMLElement).style.height));
  expect(heights).toHaveLength(8);
  expect(heights.every((h) => parseFloat(h) > 0)).toBe(true);
  expect(CLASSES).toContain((await page.getByTestId("enose-prediction").innerText()).trim());
  await expect(page.getByText("Weighted mixture profile")).toBeVisible();
  await expect(page.getByText("2-Furfurylthiol").first()).toBeVisible();
  await expect(page.getByText("simulated").first()).toBeVisible();
  await expect(page.getByTestId("toast").first()).toContainText("Sniff complete");
});

test("Sniff Lab: the same seed reproduces the same readings; a different seed changes them", async ({ page }) => {
  await page.goto("/sniff");
  const readings = async () => (await page.getByTestId("sniff-result").locator("p.num.font-mono").allInnerTexts()).slice(0, 8).join(",");
  await page.getByTestId("run-sniff").click();
  await page.getByTestId("sniff-result").waitFor();
  const a = await readings();
  await page.getByTestId("run-sniff").click();
  await page.waitForTimeout(1500);
  expect(await readings()).toBe(a);
  await page.getByRole("button", { name: "Advanced controls" }).click();
  await page.locator("#seed").fill("123");
  await page.getByTestId("run-sniff").click();
  await expect.poll(readings).not.toBe(a);
});

test("Sniff Lab: backend failure shows an actionable error state and recovers on retry", async ({ page }) => {
  await page.goto("/sniff");
  await page.route("**/api/v1/sniff", (r) => r.abort("connectionrefused"));
  await page.getByTestId("run-sniff").click();
  await expect(page.getByTestId("error-state")).toContainText("Backend not reachable");
  await expect(page.getByTestId("error-state")).toContainText("run.bat");
  await page.unroute("**/api/v1/sniff");
  await page.getByTestId("error-state").getByRole("button", { name: "Try again" }).click();
  await expect(page.getByTestId("sniff-result")).toBeVisible();
});

test("Sniff Lab: a loading skeleton is shown while the request is in flight", async ({ page }) => {
  await page.goto("/sniff");
  await page.route("**/api/v1/sniff", async (r) => { await new Promise((x) => setTimeout(x, 1200)); await r.continue(); });
  await page.getByTestId("run-sniff").click();
  await expect(page.getByTestId("run-sniff")).toHaveAttribute("aria-busy", "true");
  await expect(page.getByTestId("sniff-result")).toBeVisible();
});

test("Molecule Explorer: valid SMILES gives formula, 138-descriptor ranking, attribution and neighbours", async ({ page }) => {
  await page.goto("/molecules");
  await expect(page.getByTestId("molecule-result")).toBeVisible();
  await expect(page.getByText("C8H8O3")).toBeVisible();
  await expect(page.getByText("152.15 g/mol")).toBeVisible();
  await expect(page.getByText("138 ranked")).toBeVisible();
  await expect(page.getByTestId("molecule-graph")).toBeVisible();
  await expect(page.getByTestId("molecule-result").getByText("In the reference set", { exact: true })).toBeVisible();
  await expect(page.getByText("not provided - a high attribution does not mean")).toBeVisible();
  await page.getByRole("button", { name: "Show all 138" }).click();
  await expect(page.getByLabel("Predicted odor descriptors").getByRole("listitem")).toHaveCount(138);
});

test("Molecule Explorer: client-side and server-side validation messages for invalid structures", async ({ page }) => {
  await page.goto("/molecules");
  await expect(page.getByTestId("molecule-result")).toBeVisible();
  await page.getByTestId("smiles-input").fill("C C");
  await page.getByTestId("predict").click();
  await expect(page.getByText("A SMILES string cannot contain spaces.", { exact: true })).toBeVisible();
  await page.getByTestId("smiles-input").fill("C1CC");
  await page.getByTestId("predict").click();
  await expect(page.getByRole("alert").first()).toContainText("Invalid SMILES");
  await page.getByTestId("smiles-input").fill("CCc1ccc(OC(C)=O)cc1");
  await page.getByTestId("predict").click();
  await expect(page.getByTestId("smiles-echo")).toHaveText("CCc1ccc(OC(C)=O)cc1");
  await expect(page.getByTestId("molecule-result").getByText("In the reference set", { exact: true })).toHaveCount(0);
});

test("Molecule Explorer: presets work", async ({ page }) => {
  await page.goto("/molecules");
  await page.getByTestId("preset").selectOption({ label: "Limonene" });
  await expect(page.getByText("C10H16")).toBeVisible();
});

test("Batch Analyzer: upload, validation counts, invalid-row report, distribution and CSV/JSON downloads", async ({ page }) => {
  await page.goto("/batch");
  await expect(page.getByTestId("run-batch")).toBeDisabled();
  await page.getByTestId("csv-input").setInputFiles({ name: "t.csv", mimeType: "text/csv", buffer: Buffer.from("name,smiles\nvanillin,COc1cc(C=O)ccc1O\nbad,zzz\nethanol,CCO\nlimonene,CC1=CCC(CC1)C(C)=C\n") });
  await page.getByRole("radio", { name: "Top 3" }).click();
  await page.getByTestId("run-batch").click();
  await expect(page.getByTestId("batch-result")).toBeVisible();
  await expect(page.getByTestId("batch-result").getByText("Rows processed").locator("..")).toContainText("4");
  await expect(page.getByTestId("invalid-rows")).toContainText("zzz");
  await expect(page.getByRole("columnheader", { name: "Top 3" })).toBeVisible();
  const [dl] = await Promise.all([page.waitForEvent("download"), page.getByTestId("download-csv").click()]);
  expect(dl.suggestedFilename()).toBe("smell-predictions.csv");
  const text = (await (await dl.createReadStream()).toArray()).map((b) => b.toString()).join("");
  expect(text.split("\n")[0]).toContain("top1_descriptor");
});

test("Batch Analyzer: rejects non-CSV files and shows server errors for CSVs without a SMILES column", async ({ page }) => {
  await page.goto("/batch");
  await page.getByTestId("csv-input").setInputFiles({ name: "notes.txt", mimeType: "text/plain", buffer: Buffer.from("hello") });
  await expect(page.getByText("Choose a .csv file.", { exact: true })).toBeVisible();
  await page.getByTestId("csv-input").setInputFiles({ name: "x.csv", mimeType: "text/csv", buffer: Buffer.from("a,b\n1,2\n") });
  await page.getByTestId("run-batch").click();
  await expect(page.getByTestId("error-state")).toContainText("no SMILES column");
});

test("Mixture Lab: edit weights, add and remove compounds, validation, live prediction and ratio sweep", async ({ page }) => {
  await page.goto("/mixtures");
  await expect(page.getByTestId("mixture-result")).toBeVisible();
  await expect(page.getByTestId("component-row")).toHaveCount(2);
  const before = await page.getByLabel("Mixture odor descriptors").innerText();
  await page.getByLabel("Weight of Vanillin").fill("9");
  await expect.poll(async () => page.getByLabel("Mixture odor descriptors").innerText(), { timeout: 15000 }).not.toBe(before);
  await page.getByTestId("add-smiles").fill("not-a-smiles!");
  await page.getByTestId("add-compound").click();
  await expect(page.getByText("Unsupported character in SMILES.", { exact: true })).toBeVisible();
  await page.getByTestId("add-name").fill("Limonene");
  await page.getByTestId("add-smiles").fill("CC1=CCC(CC1)C(C)=C");
  await page.getByTestId("add-compound").click();
  await expect(page.getByTestId("component-row")).toHaveCount(3);
  await expect(page.getByText("Ratio sweep")).toBeVisible();
  await expect(page.getByTestId("composition-bar")).toBeVisible();
  await page.getByRole("button", { name: "Remove Limonene" }).click();
  await page.getByRole("button", { name: "Remove Vanillin" }).click();
  await expect(page.getByRole("button", { name: "Remove Isoamyl acetate" })).toBeDisabled();
  await expect(page.getByText("Weights are model inputs")).toBeVisible();
});

test("Molecular Similarity: nearest neighbour of a reference molecule is itself; exclude-exact removes it", async ({ page }) => {
  await page.goto("/similarity");
  await expect(page.getByTestId("similarity-result")).toBeVisible();
  await expect(page.getByTestId("similarity-result").locator("ol > li").first()).toContainText("1.000");
  await page.getByLabel("Exclude exact matches").check();
  await page.getByTestId("similarity-run").click();
  await expect(page.getByTestId("similarity-result").locator("ol > li").first()).not.toContainText("1.000");
  await expect(page.getByText("does not guarantee similar odor perception")).toBeVisible();
  await page.getByTestId("similarity-input").fill("zzz");
  await page.getByTestId("similarity-run").click();
  await expect(page.getByRole("alert").first()).toBeVisible();
});

test("Odor Map: real coordinates, cluster filter with enrichment, SMILES search and hand-off to Molecule Explorer", async ({ page, request }) => {
  const api = await (await request.get("http://127.0.0.1:8000/api/v1/odor-map")).json();
  await page.goto("/odor-map");
  await expect(page.getByTestId("odor-map")).toBeVisible();
  await expect(page.getByText(/Proximity is not odor similarity/)).toBeVisible();
  await expect(page.getByText(`${api.n.toLocaleString("en-US")} molecules`).first()).toBeVisible();
  await page.getByTestId("cluster-3").click();
  await expect(page.getByText("Cluster 3 enrichment")).toBeVisible();
  await page.getByLabel("SMILES (exact or partial)").fill("COc1cc(C=O)ccc1O");
  await page.keyboard.press("Enter");
  await expect(page.getByTestId("selected-molecule")).toContainText("COc1cc(C=O)ccc1O");
  await page.getByRole("link", { name: /Open in Molecule Explorer/ }).click();
  await expect(page).toHaveURL(/\/molecules\?smiles=/);
  await expect(page.getByTestId("smiles-echo")).toHaveText("COc1cc(C=O)ccc1O");
});

test("Odor Map: hovering a plotted point shows its SMILES in a tooltip", async ({ page, request }) => {
  const api = await (await request.get("http://127.0.0.1:8000/api/v1/odor-map")).json();
  await page.goto("/odor-map");
  const canvas = page.getByTestId("odor-canvas");
  await expect(canvas).toBeVisible();
  const box = (await canvas.boundingBox())!;
  const xs: number[] = api.x, ys: number[] = api.y;
  const x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys), pad = 18;
  const i = 100;
  const px = box.x + pad + (xs[i]! - x0) * ((box.width - 2 * pad) / (x1 - x0));
  const py = box.y + box.height - pad - (ys[i]! - y0) * ((box.height - 2 * pad) / (y1 - y0));
  await page.mouse.move(px, py);
  await expect(page.getByRole("tooltip")).toBeVisible();
  await page.mouse.click(px, py);
  await expect(page.getByTestId("selected-molecule")).toBeVisible();
});

test("Electronic Nose: experiments run for every condition and the recorded stress-test tables render", async ({ page }) => {
  await page.goto("/electronic-nose");
  await expect(page.getByTestId("enose-result")).toBeVisible();
  await expect(page.getByText("Simulation").first()).toBeVisible();
  const acc = async () => (await page.getByTestId("enose-result").getByText("Forced-choice accuracy").locator("..").innerText());
  const standard = await acc();
  await page.getByTestId("cond-increased_noise").click();
  await page.getByTestId("run-enose").click();
  await expect(page.getByTestId("enose-result")).toContainText("Increased noise");
  expect(await acc()).not.toBe(standard);
  await expect(page.getByRole("table", { name: /E-nose accuracy by classifier/ }).or(page.locator("table").first())).toBeVisible();
  await expect(page.getByText("Recorded held-out stress tests")).toBeVisible();
  await expect(page.locator("table").filter({ hasText: "Increased Noise" }).first()).toBeVisible();
});

test("Research Dashboard: tabs (with keyboard), calibration numbers, per-label filter and manifest dialog", async ({ page }) => {
  await page.goto("/research");
  await expect(page.getByTestId("research")).toBeVisible();
  await expect(page.getByText("Protocols are reported separately")).toBeVisible();
  await page.getByRole("tab", { name: "Random vs scaffold" }).focus();
  await page.keyboard.press("ArrowRight");
  await expect(page.getByRole("tab", { name: "All configurations" })).toHaveAttribute("aria-selected", "true");
  await expect(page.getByText("30 configurations")).toBeVisible();
  await page.getByRole("tab", { name: "Calibration" }).click();
  await expect(page.getByText("Brier skill")).toBeVisible();
  await page.getByRole("tab", { name: "Per-label" }).click();
  await page.getByLabel("Filter rows").fill("vanilla");
  await expect(page.getByRole("table").locator("tbody tr")).toHaveCount(1);
  await page.getByRole("tab", { name: "Reproducibility" }).click();
  await page.getByRole("button", { name: "View molecular manifest" }).click();
  await expect(page.getByTestId("dialog")).toContainText("dataset");
  await page.keyboard.press("Escape");
  await expect(page.getByTestId("dialog")).not.toBeVisible();
});

test("Hardware Lab: never claims a connection, keeps real-sensor classification disabled, and runs the simulated dry run", async ({ page }) => {
  await page.goto("/hardware");
  await expect(page.getByText("no · not probed")).toBeVisible();
  await expect(page.getByText("DISABLED", { exact: true })).toBeVisible();
  await expect(page.getByTestId("blocking-reasons")).toContainText("no hardware recordings");
  await expect(page.getByText(/not 8\s+independent channels|not 8 independent channels/)).toBeVisible();
  await page.getByTestId("run-dry").click();
  await expect(page.getByText("never counts as real data").first()).toBeVisible();
  await expect(page.getByTestId("dry-result")).toContainText("synthetic placeholder values");
  await expect(page.getByTestId("dry-result").getByText("garbled lines", { exact: true }).locator("..")).toContainText(/[1-9]/);
  await page.getByRole("button", { name: "Copy" }).click();
});

test("About & Limitations: all sections and the honesty statements are present", async ({ page }) => {
  await page.goto("/about");
  for (const t of ["Project purpose", "Two independent engines", "Dataset background", "Methodology", "Scientific limitations", "Simulation limitations", "Hardware status", "Research references", "Licensing"]) await expect(page.getByRole("heading", { name: t })).toBeVisible();
  await expect(page.getByText("not the OpenPOM message-passing network")).toBeVisible();
  await expect(page.getByText(/not\s+validated on physical hardware|has not been validated on physical hardware/).first()).toBeVisible();
});

test("Home: every number is read from the API (ledger matches /overview)", async ({ page, request }) => {
  const o = await (await request.get("http://127.0.0.1:8000/api/v1/overview")).json();
  await page.goto("/");
  const ledger = page.getByTestId("ledger");
  await expect(ledger).toContainText(o.molecular_model.scaffold_test.roc_auc_macro.toFixed(3));
  await expect(ledger).toContainText(o.molecular_model.random_test.roc_auc_macro.toFixed(3));
  await expect(ledger).toContainText(`${o.dataset.molecules.toLocaleString("en-US")} molecules`);
  await expect(ledger).toContainText(o.enose.standard_accuracy.toFixed(3));
});
