import assert from "node:assert/strict";
import { test } from "node:test";
import { bytes, clamp, cn, fmt, fmtRange, pct, shortHash, titleCase } from "../../lib/formatting";
import { fitPoints, forceLayout } from "../../lib/layout";
import { NAV, titleFor } from "../../lib/nav";
import { THEME_STORAGE_KEY, themeScript } from "../../lib/theme-script";
import { validateCsvFile, validateMixture, validateSeed, validateSmiles } from "../../lib/validation";

test("formatting helpers", () => {
  assert.equal(fmt(0.81273, 3), "0.813");
  assert.equal(fmt(null), "—");
  assert.equal(fmt(Number.NaN), "—");
  assert.equal(pct(0.1234, 1), "12.3%");
  assert.equal(fmtRange([0.7959, 0.8295]), "0.796–0.830");
  assert.equal(fmtRange(undefined), "—");
  assert.equal(shortHash("0123456789abcdef", 6), "012345…");
  assert.equal(titleCase("increased_noise"), "Increased Noise");
  assert.equal(bytes(2 * 1024 * 1024), "2.0 MB");
  assert.equal(clamp(5, 0, 1), 1);
  assert.equal(cn("a", false, null, "b"), "a b");
});

test("SMILES validation accepts real SMILES and rejects obvious garbage", () => {
  for (const ok of ["CCO", "COc1cc(C=O)ccc1O", "[Na+].[Cl-]", "C[C@H](N)C(=O)O", "c1ccccc1"]) assert.equal(validateSmiles(ok), null, ok);
  assert.match(validateSmiles("") ?? "", /Enter a SMILES/);
  assert.match(validateSmiles("C C") ?? "", /spaces/);
  assert.match(validateSmiles("C".repeat(401)) ?? "", /at most 400/);
  assert.match(validateSmiles("C😀") ?? "", /Unsupported/);
});

test("mixture validation reports the offending component", () => {
  const ok = { name: "a", smiles: "CCO", weight: 1 };
  assert.equal(validateMixture([ok]), null);
  assert.match(validateMixture([]) ?? "", /at least one/i);
  assert.match(validateMixture([ok, { ...ok, smiles: "" }]) ?? "", /Component 2/);
  assert.match(validateMixture([{ ...ok, weight: 0 }]) ?? "", /positive/);
  assert.match(validateMixture([{ ...ok, weight: -1 }]) ?? "", /zero or positive/);
  assert.match(validateMixture(Array.from({ length: 13 }, () => ok)) ?? "", /At most 12/);
});

test("seed and file validation", () => {
  assert.equal(validateSeed(7), null);
  assert.match(validateSeed(-1) ?? "", /≥ 0/);
  assert.match(validateSeed(1.5) ?? "", /integer/);
  assert.equal(validateCsvFile({ name: "a.csv", size: 10 }), null);
  assert.match(validateCsvFile({ name: "a.txt", size: 10 }) ?? "", /\.csv/);
  assert.match(validateCsvFile({ name: "a.csv", size: 0 }) ?? "", /empty/);
  assert.match(validateCsvFile({ name: "a.csv", size: 11 * 1024 * 1024 }) ?? "", /10 MB/);
});

test("force layout is deterministic, finite and keeps bonded atoms closer than non-bonded ones", () => {
  const bonds: Array<[number, number, number]> = [[0, 1, 1], [1, 2, 1], [2, 3, 1], [3, 4, 1], [4, 5, 1], [5, 0, 1], [0, 6, 1]];
  const a = forceLayout(7, bonds), b = forceLayout(7, bonds);
  assert.deepEqual(a, b);
  assert.ok(a.flat().every(Number.isFinite));
  const d = (i: number, j: number) => Math.hypot((a[i]?.[0] ?? 0) - (a[j]?.[0] ?? 0), (a[i]?.[1] ?? 0) - (a[j]?.[1] ?? 0));
  assert.ok(d(0, 1) < d(0, 3), "ring neighbours closer than para atoms");
  const fit = fitPoints(a, 380, 270, 30);
  for (const [x, y] of fit) { assert.ok(x >= 29 && x <= 351 && y >= 29 && y <= 241); }
  assert.deepEqual(forceLayout(0, []), []);
});

test("navigation lists all 11 sections with unique routes", () => {
  assert.equal(NAV.length, 11);
  assert.equal(new Set(NAV.map((n) => n.href)).size, 11);
  assert.equal(titleFor("/sniff"), "Sniff Lab");
  assert.equal(titleFor("/nope"), "AI Smell Lab");
});

test("theme script defaults to light and reads the persisted preference", () => {
  const run = (stored: string | null, systemDark: boolean) => {
    const root: { dataset: Record<string, string>; style: Record<string, string> } = { dataset: {}, style: {} };
    const fn = new Function("localStorage", "window", "document", themeScript);
    fn({ getItem: (k: string) => (k === THEME_STORAGE_KEY ? stored : null) }, { matchMedia: () => ({ matches: systemDark }) }, { documentElement: root });
    return root.dataset.theme;
  };
  assert.equal(run(null, true), "light", "new users get light mode even if the OS prefers dark");
  assert.equal(run("light", true), "light");
  assert.equal(run("dark", false), "dark");
  assert.equal(run("system", true), "dark");
  assert.equal(run("system", false), "light");
  assert.equal(run("garbage", true), "light");
  const broken = new Function("localStorage", "window", "document", themeScript);
  const root = { dataset: {} as Record<string, string>, style: {} };
  broken({ getItem: () => { throw new Error("blocked"); } }, {}, { documentElement: root });
  assert.equal(root.dataset.theme, "light", "storage failures fall back to light");
});
