// Bundles tests/unit/*.test.ts with esbuild and runs them with the built-in node:test runner.
import fs from "node:fs";
import path from "node:path";
import { createRequire } from "node:module";
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const req = createRequire(path.join(process.env.HARNESS_MODULES ?? root, "noop.js"));
const esbuild = req("esbuild");
const dir = path.join(root, "tests/unit");
const out = path.join(root, "dist-tests");
fs.rmSync(out, { recursive: true, force: true });
const entries = fs.readdirSync(dir).filter((f) => f.endsWith(".test.ts")).map((f) => path.join(dir, f));
await esbuild.build({ entryPoints: entries, bundle: true, outdir: out, format: "cjs", platform: "node", target: "node20", tsconfig: path.join(root, "tsconfig.json"), logLevel: "warning",
  nodePaths: process.env.HARNESS_MODULES ? [process.env.HARNESS_MODULES] : [], jsx: "automatic" });
const files = fs.readdirSync(out).filter((f) => f.endsWith(".js")).map((f) => path.join(out, f));
const r = spawnSync(process.execPath, ["--test", ...files], { stdio: "inherit" });
fs.rmSync(out, { recursive: true, force: true });
process.exit(r.status ?? 1);
