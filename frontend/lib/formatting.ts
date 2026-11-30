export const cn = (...parts: Array<string | false | null | undefined>): string => parts.filter(Boolean).join(" ");

export const fmt = (v: number | null | undefined, digits = 3): string =>
  v === null || v === undefined || Number.isNaN(v) ? "—" : v.toFixed(digits);

export const fmtInt = (v: number | null | undefined): string =>
  v === null || v === undefined ? "—" : Math.round(v).toLocaleString("en-US");

export const pct = (v: number | null | undefined, digits = 1): string =>
  v === null || v === undefined || Number.isNaN(v) ? "—" : `${(v * 100).toFixed(digits)}%`;

export const fmtRange = (r: ArrayLike<number> | undefined | null, digits = 3): string =>
  r && r.length === 2 ? `${fmt(r[0], digits)}–${fmt(r[1], digits)}` : "—";

export const shortHash = (h: string | null | undefined, n = 10): string => (h ? `${h.slice(0, n)}…` : "—");

export const titleCase = (s: string): string => s.replace(/[_-]+/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());

export const bytes = (n: number): string => (n < 1024 * 1024 ? `${(n / 1024).toFixed(1)} KB` : `${(n / 1024 / 1024).toFixed(1)} MB`);

export const clamp = (v: number, lo: number, hi: number): number => Math.min(hi, Math.max(lo, v));
