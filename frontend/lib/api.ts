import type {
  BatchResponse, DryRun, EnoseResults, EnoseSimulation, Health, HardwareStatus, HistoryResponse, MixtureComponentIn,
  MixtureResponse, MoleculePrediction, OdorMap, Overview, Research, SamplesResponse, SimilarityResponse, SniffResponse,
} from "./types";

export const API_BASE = (process.env.NEXT_PUBLIC_API_URL?.trim() || "http://127.0.0.1:8000").replace(/\/+$/, "");
const V1 = `${API_BASE}/api/v1`;

export class ApiRequestError extends Error {
  constructor(public readonly status: number, public readonly code: string, message: string,
              public readonly details: Record<string, unknown> = {}, public readonly requestId: string | null = null) {
    super(message);
    this.name = "ApiRequestError";
  }
  get isNetwork(): boolean { return this.status === 0; }
}

interface ErrorBody { error?: { code?: string; message?: string; details?: Record<string, unknown>; request_id?: string | null } }

type ReqInit = Omit<RequestInit, "signal"> & { signal?: AbortSignal; timeoutMs?: number };

async function request<T>(path: string, init: ReqInit = {}): Promise<T> {
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(new DOMException("timeout", "TimeoutError")), init.timeoutMs ?? 90_000);
  const outer = init.signal;
  const onAbort = () => ctrl.abort(outer?.reason);
  if (outer) {
    if (outer.aborted) {
      ctrl.abort(outer.reason);
    } else {
      outer.addEventListener("abort", onAbort, { once: true });
    }
  }
  try {
    const res = await fetch(`${V1}${path}`, { ...init, signal: ctrl.signal });
    const text = await res.text();
    let body: unknown = null;
    try { body = text ? JSON.parse(text) : null; } catch { /* non-JSON error page */ }
    if (!res.ok) {
      const e = (body as ErrorBody | null)?.error;
      throw new ApiRequestError(res.status, e?.code ?? "http_error", e?.message ?? `Request failed (${res.status})`, e?.details ?? {}, e?.request_id ?? res.headers.get("X-Request-ID"));
    }
    return body as T;
  } catch (err) {
    if (err instanceof ApiRequestError) throw err;
    if (outer?.aborted) throw err;                                      // caller cancelled: let it propagate untouched
    if (err instanceof DOMException && (err.name === "TimeoutError" || ctrl.signal.aborted))
      throw new ApiRequestError(0, "timeout", "The request took too long. The backend may still be loading models; try again.");
    throw new ApiRequestError(0, "network", `Cannot reach the AI Smell Lab API at ${API_BASE}. Start it with run.bat (Windows) or ./run.sh.`);
  } finally {
    clearTimeout(timer);
    outer?.removeEventListener("abort", onAbort);
  }
}

const json = (body: unknown): Omit<RequestInit, "signal"> => ({ method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
type S = { signal?: AbortSignal };

export const api = {
  health: (o: S = {}) => request<Health>("/health", { ...o, timeoutMs: 8000 }),
  overview: (o: S = {}) => request<Overview>("/overview", o),
  samples: (o: S = {}) => request<SamplesResponse>("/samples", o),
  sniff: (b: { sample: string; sniffs: number; seed: number }, o: S = {}) => request<SniffResponse>("/sniff", { ...json(b), ...o }),
  predictMolecule: (b: { smiles: string; top_k?: number; similar_k?: number; explain_label?: string }, o: S = {}) =>
    request<MoleculePrediction>("/molecules/predict", { ...json(b), ...o }),
  similarity: (b: { smiles: string; k: number; exclude_exact: boolean }, o: S = {}) => request<SimilarityResponse>("/molecules/similarity", { ...json(b), ...o }),
  batch: (file: File, opts: { top_k: number; include_all: boolean; column?: string }, o: S = {}) => {
    const fd = new FormData();
    fd.append("file", file);
    fd.append("top_k", String(opts.top_k));
    fd.append("include_all", String(opts.include_all));
    if (opts.column) fd.append("column", opts.column);
    return request<BatchResponse>("/molecules/batch", { method: "POST", body: fd, ...o, timeoutMs: 180_000 });
  },
  mixture: (b: { components: MixtureComponentIn[]; sniffs?: number; seed?: number; n_readings?: number; sweep?: boolean }, o: S = {}) =>
    request<MixtureResponse>("/mixtures/predict", { ...json(b), ...o }),
  odorMap: (o: S = {}) => request<OdorMap>("/odor-map", o),
  enoseSimulate: (b: { sample: string; condition: string; sniffs: number; n_obs: number; seed: number }, o: S = {}) => request<EnoseSimulation>("/enose/simulate", { ...json(b), ...o }),
  enoseResults: (o: S = {}) => request<EnoseResults>("/enose/results", o),
  research: (o: S = {}) => request<Research>("/research", o),
  hardwareStatus: (o: S = {}) => request<HardwareStatus>("/hardware/status", o),
  dryRun: (b: { cycles: number; corrupt_every: number; fail_gas_every: number; seed: number }, o: S = {}) => request<DryRun>("/hardware/dry-run", { ...json(b), ...o }),
  history: (limit = 8, o: S = {}) => request<HistoryResponse>(`/history?limit=${limit}`, o),
};

export const errorMessage = (e: unknown): string => (e instanceof ApiRequestError ? e.message : e instanceof Error ? e.message : String(e));
