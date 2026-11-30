// Lightweight source lint used when ESLint is not installed: flags JSX text that `react/no-unescaped-entities` would reject
// (raw ' " > }) and parses every file with the TypeScript compiler. With dev dependencies installed, use `npm run lint`.
import fs from "node:fs";
import path from "node:path";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const ts = createRequire(path.join(process.env.HARNESS_MODULES ?? root, "noop.js"))("typescript");
const files = [];
(function walk(d) {
  for (const e of fs.readdirSync(d, { withFileTypes: true })) {
    const p = path.join(d, e.name);
    if (e.isDirectory()) { if (!["node_modules", "dist", ".next", "harness", "tests", "scripts", "test-results"].includes(e.name)) walk(p); }
    else if (/\.tsx$/.test(e.name)) files.push(p);
  }
})(root);
let problems = 0;
for (const f of files) {
  const src = fs.readFileSync(f, "utf8");
  const sf = ts.createSourceFile(f, src, ts.ScriptTarget.ES2022, true, ts.ScriptKind.TSX);
  (function visit(n) {
    if (n.kind === ts.SyntaxKind.JsxText) {
      const m = n.getText().match(/['"}>]/);
      if (m && n.getText().trim()) { const { line } = sf.getLineAndCharacterOfPosition(n.getStart()); console.log(`${path.relative(root, f)}:${line + 1} unescaped ${m[0]} in JSX text: ${JSON.stringify(n.getText().trim().slice(0, 60))}`); problems++; }
    }
    ts.forEachChild(n, visit);
  })(sf);
}
console.log(problems ? `${problems} problem(s)` : `jsx-text lint ok (${files.length} files)`);
process.exit(problems ? 1 : 0);
