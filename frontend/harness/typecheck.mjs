// Strict type-check of the project against minimal React/Next typings (used when @types/react is unavailable).
// With the real dev dependencies installed, simply run `npm run typecheck`.
import fs from "node:fs";
import path from "node:path";
import { createRequire } from "node:module";
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const req = createRequire(path.join(process.env.HARNESS_MODULES ?? root, "noop.js"));
const tsc = path.join(path.dirname(req.resolve("typescript/package.json")), "bin/tsc");
const zodDir = path.dirname(req.resolve("zod/package.json"));
const cfg = {
  compilerOptions: {
    target: "ES2022", lib: ["dom", "dom.iterable", "esnext"], strict: true, noUncheckedIndexedAccess: true, noUnusedLocals: !!process.env.STRICT_UNUSED, noUnusedParameters: !!process.env.STRICT_UNUSED, noEmit: true, skipLibCheck: true,
    module: "esnext", moduleResolution: "bundler", jsx: "preserve", isolatedModules: true, types: [],
    paths: { "@/*": ["./*"], zod: [zodDir] },
  },
  include: ["app/**/*.ts", "app/**/*.tsx", "components/**/*.tsx", "hooks/**/*.ts", "lib/**/*.ts", "providers/**/*.tsx", "harness/shims/*.ts*", "harness/main.tsx", "harness/routes.generated.ts", "harness/types-shim/shim.d.ts"].map((p) => path.join(root, p)),
};
const tmp = path.join(root, "tsconfig.harness.tmp.json");
fs.writeFileSync(tmp, JSON.stringify(cfg, null, 2));
const r = spawnSync(process.execPath, [tsc, "-p", tmp], { stdio: "inherit" });
fs.rmSync(tmp, { force: true });
process.exit(r.status ?? 1);
