import assert from "node:assert/strict";
import { afterEach, test } from "node:test";
import { api, ApiRequestError, errorMessage } from "../../lib/api";

const realFetch = globalThis.fetch;
afterEach(() => { globalThis.fetch = realFetch; });
const respond = (status: number, body: unknown, headers: Record<string, string> = {}) =>
  (async () => new Response(typeof body === "string" ? body : JSON.stringify(body), { status, headers })) as typeof fetch;

test("structured API errors become ApiRequestError with code, message and request id", async () => {
  globalThis.fetch = respond(422, { error: { code: "invalid_smiles", message: "Invalid SMILES: unclosed ring", details: { field: "smiles" }, request_id: "abc123" } });
  await assert.rejects(api.predictMolecule({ smiles: "C1CC" }), (e: unknown) => {
    assert.ok(e instanceof ApiRequestError);
    assert.equal(e.status, 422); assert.equal(e.code, "invalid_smiles"); assert.equal(e.requestId, "abc123"); assert.deepEqual(e.details, { field: "smiles" });
    assert.equal(e.isNetwork, false);
    return true;
  });
});

test("a refused connection is reported as a friendly network error naming the API address", async () => {
  globalThis.fetch = (async () => { throw new TypeError("fetch failed"); }) as typeof fetch;
  await assert.rejects(api.overview(), (e: unknown) => {
    assert.ok(e instanceof ApiRequestError && e.isNetwork && e.code === "network");
    assert.match(e.message, /Cannot reach the AI Smell Lab API at http/);
    return true;
  });
});

test("non-JSON error pages still produce a typed error", async () => {
  globalThis.fetch = respond(502, "<html>bad gateway</html>");
  await assert.rejects(api.research(), (e: unknown) => e instanceof ApiRequestError && e.status === 502 && e.code === "http_error");
});

test("caller cancellation is not converted into a network error", async () => {
  globalThis.fetch = ((_: unknown, init?: RequestInit) => new Promise((_res, rej) => { init?.signal?.addEventListener("abort", () => rej(new DOMException("aborted", "AbortError"))); })) as typeof fetch;
  const ctrl = new AbortController();
  const p = api.samples({ signal: ctrl.signal });
  ctrl.abort();
  await assert.rejects(p, (e: unknown) => !(e instanceof ApiRequestError));
});

test("successful requests send JSON bodies and multipart uploads to /api/v1", async () => {
  const seen: Array<{ url: string; init?: RequestInit }> = [];
  globalThis.fetch = (async (url: unknown, init?: RequestInit) => { seen.push({ url: String(url), init }); return new Response(JSON.stringify({ ok: true }), { status: 200 }); }) as typeof fetch;
  await api.sniff({ sample: "Coffee", sniffs: 5, seed: 7 });
  const first = seen[0]!;
  assert.match(first.url, /\/api\/v1\/sniff$/);
  assert.equal(first.init?.method, "POST");
  assert.deepEqual(JSON.parse(String(first.init?.body)), { sample: "Coffee", sniffs: 5, seed: 7 });
  await api.batch(new File(["smiles\nCCO\n"], "m.csv", { type: "text/csv" }), { top_k: 3, include_all: true });
  const second = seen[1]!;
  assert.match(second.url, /\/molecules\/batch$/);
  const fd = second.init?.body as FormData;
  assert.equal(fd.get("top_k"), "3"); assert.equal(fd.get("include_all"), "true"); assert.ok(fd.get("file") instanceof File);
  assert.equal((second.init?.headers as Record<string, string> | undefined)?.["Content-Type"], undefined, "browser must set the multipart boundary itself");
});

test("errorMessage extracts text from any thrown value", () => {
  assert.equal(errorMessage(new ApiRequestError(500, "x", "boom")), "boom");
  assert.equal(errorMessage(new Error("plain")), "plain");
  assert.equal(errorMessage("str"), "str");
});
