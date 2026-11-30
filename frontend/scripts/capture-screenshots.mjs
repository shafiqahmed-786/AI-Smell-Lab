// Captures real screenshots of the RUNNING app (needs the API on :8000 and the UI on :3000).
// Usage: node scripts/capture-screenshots.mjs [outDir]   (set HARNESS_MODULES if playwright-core is not installed locally)
import fs from "node:fs";
import path from "node:path";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const req = createRequire(path.join(process.env.HARNESS_MODULES ?? root, "noop.js"));
const { chromium } = req("playwright-core");
const out = path.resolve(process.argv[2] ?? path.join(root, "../docs/screenshots"));
const base = process.env.E2E_BASE_URL ?? "http://127.0.0.1:3000";
fs.mkdirSync(out, { recursive: true });

const CSV = "name,smiles\nvanillin,COc1cc(C=O)ccc1O\nlimonene,CC1=CCC(CC1)C(C)=C\nisoamyl acetate,CC(C)CCOC(C)=O\nmenthol,CC(C)C1CCC(C)CC1O\nnot a molecule,this-is-not-smiles\nethanol,CCO\nfurfuryl mercaptan,SCc1ccco1\n";
const shots = [
  ["01-home-day", "/", "light", [1440, 1250], async () => {}],
  ["02-home-night", "/", "dark", [1440, 1250], async () => {}],
  ["03-sniff-lab-initial", "/sniff", "light", [1440, 900], async () => {}],
  ["04-sniff-lab-coffee", "/sniff", "light", [1440, 1500], async (p) => { await p.getByTestId("sample-coffee").click(); await p.getByTestId("run-sniff").click(); await p.getByTestId("sniff-result").waitFor(); await p.waitForTimeout(1400); }],
  ["05-sniff-lab-coffee-night", "/sniff", "dark", [1440, 1500], async (p) => { await p.getByTestId("run-sniff").click(); await p.getByTestId("sniff-result").waitFor(); await p.waitForTimeout(1400); }],
  ["06-molecule-explorer", "/molecules", "light", [1440, 1500], async (p) => { await p.getByTestId("molecule-result").waitFor(); await p.waitForTimeout(800); }],
  ["07-batch-analyzer", "/batch", "light", [1440, 1300], async (p) => { await p.getByTestId("csv-input").setInputFiles({ name: "molecules.csv", mimeType: "text/csv", buffer: Buffer.from(CSV) }); await p.getByTestId("run-batch").click(); await p.getByTestId("batch-result").waitFor(); await p.waitForTimeout(900); }],
  ["08-mixture-lab", "/mixtures", "light", [1440, 1600], async (p) => { await p.getByTestId("mixture-result").waitFor(); await p.waitForTimeout(900); }],
  ["09-molecular-similarity", "/similarity", "light", [1440, 1000], async (p) => { await p.getByTestId("similarity-result").waitFor(); }],
  ["10-odor-map", "/odor-map", "light", [1440, 1000], async (p) => { await p.getByTestId("cluster-3").click(); await p.getByLabel("SMILES (exact or partial)").fill("COc1cc(C=O)ccc1O"); await p.keyboard.press("Enter"); await p.waitForTimeout(500); }],
  ["11-electronic-nose", "/electronic-nose", "light", [1440, 1500], async (p) => { await p.getByTestId("enose-result").waitFor(); await p.waitForTimeout(900); }],
  ["12-research-dashboard", "/research", "light", [1440, 1050], async () => {}],
  ["13-research-calibration", "/research", "light", [1440, 900], async (p) => { await p.getByRole("tab", { name: "Calibration" }).click(); await p.waitForTimeout(400); }],
  ["14-hardware-lab", "/hardware", "light", [1440, 1500], async (p) => { await p.getByTestId("run-dry").click(); await p.getByTestId("dry-result").waitFor(); await p.waitForTimeout(500); }],
  ["15-about", "/about", "light", [1440, 1000], async () => {}],
  ["16-mobile-home", "/", "light", [390, 844], async () => {}],
  ["17-mobile-sniff-night", "/sniff", "dark", [390, 1500], async (p) => { await p.getByTestId("run-sniff").click(); await p.getByTestId("sniff-result").waitFor(); await p.waitForTimeout(1200); }],
  ["18-tablet-research", "/research", "light", [820, 1000], async () => {}],
];
const b = await chromium.launch();
for (const [name, route, theme, [w, h], act] of shots) {
  const ctx = await b.newContext({ viewport: { width: w, height: h }, deviceScaleFactor: 1 });
  await ctx.addInitScript((t) => { try { localStorage.setItem("asl-theme", t); } catch { /* ignore */ } }, theme);
  const pg = await ctx.newPage();
  const errs = [];
  pg.on("pageerror", (e) => errs.push(e.message));
  pg.on("console", (m) => { if (m.type() === "error") errs.push(m.text()); });
  await pg.goto(base + route, { waitUntil: "networkidle" });
  await pg.waitForTimeout(1100);
  await act(pg);
  await pg.screenshot({ path: path.join(out, `${name}.png`) });
  console.log(name, errs.length ? `ERRORS: ${errs.join(" | ")}` : "ok");
  await ctx.close();
}
await b.close();
