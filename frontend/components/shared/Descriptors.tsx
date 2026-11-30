"use client";
import { HBarList } from "@/components/charts/Bars";
import type { RankedLabel, ValueKind } from "@/lib/types";

export const valueKindLabel = (k: ValueKind): string => (k === "calibrated_probability" ? "calibrated probability" : "model score (not a validated probability)");

export function DescriptorBars({ items, kind, limit = 10, ariaLabel, max }: { items: RankedLabel[]; kind: ValueKind; limit?: number; ariaLabel: string; max?: number }) {
  const rows = items.slice(0, limit);
  const top = max ?? Math.max(0.05, ...rows.map((r) => r.value));
  return (
    <div>
      <p className="mb-2 flex justify-between text-[12px] text-ink2"><span>Descriptor</span><span>{valueKindLabel(kind)}</span></p>
      <HBarList ariaLabel={ariaLabel} max={Math.min(1, Math.ceil(top * 10) / 10)} labelWidth="8.5rem"
        items={rows.map((r) => ({ label: r.label, value: r.value, flag: r.pooled_calibration ? "†" : undefined }))} format={(v) => v.toFixed(3)} />
      {rows.some((r) => r.pooled_calibration) && <p className="mt-2 text-[12px] text-ink2"><span className="text-citrus-ink">†</span> rare descriptor: pooled calibration, individually unverified.</p>}
    </div>
  );
}
