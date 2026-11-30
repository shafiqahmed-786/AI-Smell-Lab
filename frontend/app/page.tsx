"use client";
import { useMemo } from "react";
import { GroupedBars } from "@/components/charts/Plots";
import { ScatterCanvas } from "@/components/charts/Scatter";
import { LinkButton } from "@/components/ui/controls";
import { EmptyState, ErrorState, Skeleton, SkeletonBlock } from "@/components/ui/feedback";
import { Section } from "@/components/ui/structure";
import { useAsync } from "@/hooks/useAsync";
import { api } from "@/lib/api";
import { fmt, fmtInt, fmtRange, titleCase } from "@/lib/formatting";
import type { HistoryEntry } from "@/lib/types";
import Link from "next/link";

function describe(e: HistoryEntry): string {
  const c = e.config, s = e.summary;
  switch (e.kind) {
    case "sniff": return `${String(c.sample)} · ${String(c.sniffs)} sniffs → ${String(s.prediction)}`;
    case "enose": return `${String(c.sample)} · ${String(c.condition)} → ${fmt(Number(s.forced_choice_accuracy), 2)} accuracy`;
    case "batch": return `${String(s.n_rows)} rows · ${String(s.n_valid)} valid`;
    case "mixture": return `${String(c.n_components)} components → ${String(s.top1)}`;
    case "hardware_dry_run": return "simulated-device dry run";
    default: return titleCase(e.kind);
  }
}

export default function HomePage() {
  const ov = useAsync((signal) => api.overview({ signal }), []);
  const map = useAsync((signal) => api.odorMap({ signal }), []);
  const samples = useAsync((signal) => api.samples({ signal }), []);
  const hist = useAsync((signal) => api.history(6, { signal }), []);
  const o = ov.data;
  const m = o?.molecular_model;
  const mapTop = useMemo(() => map.data?.top_labels ?? [], [map.data]);

  return (
    <div className="space-y-16">
      <div className="grid gap-x-14 gap-y-10 lg:grid-cols-12">
        <div className="lg:col-span-7">
          <p className="eyebrow mb-4">Research workspace · v2.1</p>
          <h1 className="display text-[40px] font-medium leading-[1.05] sm:text-[52px]">AI Smell Lab</h1>
          <p className="measure mt-4 text-[17px] leading-relaxed text-ink2">Exploring the relationship between molecular structure, odor perception and electronic sensing.</p>
          <div className="mt-7 flex flex-wrap gap-2.5">
            <LinkButton href="/sniff" variant="primary" icon="flask">Run a sniff</LinkButton>
            <LinkButton href="/molecules" icon="molecule">Explore a molecule</LinkButton>
            <LinkButton href="/research" variant="ghost" icon="bars">Read the evaluation</LinkButton>
          </div>

          <div className="mt-12" data-testid="ledger">
            {ov.error ? <ErrorState error={ov.error} onRetry={ov.reload} /> : !m || !o ? <SkeletonBlock lines={6} /> : (
              <dl className="divide-y divide-rule border-y border-rule">
                {[
                  ["Dataset", `${fmtInt(o.dataset.molecules)} molecules · ${o.dataset.descriptors} odor descriptors`, "OpenPOM curated set (GoodScents + Leffingwell annotations)"],
                  ["Molecular benchmark", <span key="a">macro ROC-AUC <b className="num font-medium">{fmt(m.scaffold_test.roc_auc_macro)}</b></span>, `scaffold-held-out test · 95% interval ${fmtRange(m.scaffold_test.ci95.roc_auc_macro)}`],
                  ["Same model, random split", <span key="b">macro ROC-AUC <b className="num font-medium">{fmt(m.random_test?.roc_auc_macro)}</b></span>, "overstates generalisation to new scaffolds"],
                  ["Electronic nose", <span key="c">accuracy <b className="num font-medium">{fmt(o.enose.standard_accuracy, 3)}</b> standard · <b className="num font-medium">{fmt(o.enose.worst_accuracy, 3)}</b> hardest</span>, `simulated data only · hardest: ${titleCase(o.enose.worst_scenario ?? "—")}`],
                  ["Model", `${m.name} v${m.version}`, `${m.featurizer} · outputs: ${m.value_kind === "calibrated_probability" ? "calibrated probabilities" : "model scores"}`],
                ].map(([k, v, n], i) => (
                  <div key={i} className="grid gap-x-6 gap-y-1 py-3.5 sm:grid-cols-[11rem_minmax(0,1fr)_minmax(0,1.1fr)] sm:items-baseline">
                    <dt className="eyebrow">{k}</dt><dd className="text-[16px]">{v}</dd><dd className="text-[13px] text-ink2">{n}</dd>
                  </div>
                ))}
              </dl>
            )}
          </div>
        </div>

        <div className="lg:col-span-5">
          <p className="eyebrow mb-2">Reference space</p>
          {map.error ? <ErrorState error={map.error} onRetry={map.reload} title="Odor map unavailable" /> : !map.data ? <Skeleton className="h-[400px] w-full" /> : (
            <ScatterCanvas x={map.data.x} y={map.data.y} cluster={map.data.cluster} activeCluster={null} selected={null} onSelect={() => undefined} height={400}
              tooltip={(i) => <span><span className="mono">{map.data?.smiles[i]}</span><br /><span className="text-ink2">{mapTop[i] || "no labels"}</span></span>} />
          )}
          <p className="mt-2 text-[12.5px] text-ink2">{map.data ? `${fmtInt(map.data.n)} reference molecules, PCA of circular fingerprints (${fmt(map.data.summary.explained_variance_ratio_pc1_pc2[0] + map.data.summary.explained_variance_ratio_pc1_pc2[1], 3)} of variance in 2-D). Proximity is not odor similarity.` : "Loading reference space…"}</p>
        </div>
      </div>

      <div className="grid gap-x-14 gap-y-12 lg:grid-cols-12">
        <Section title="Preset samples" aside={<Link href="/sniff" className="underline-offset-2 hover:underline">open Sniff Lab →</Link>} className="lg:col-span-7">
          {samples.error ? <ErrorState error={samples.error} onRetry={samples.reload} /> : !samples.data ? <SkeletonBlock lines={6} /> : (
            <ul className="divide-y divide-rule">
              {samples.data.samples.map((s) => (
                <li key={s.name}>
                  <Link href={`/sniff?sample=${encodeURIComponent(s.name)}`} className="group grid gap-x-6 gap-y-1 py-3 sm:grid-cols-[8rem_minmax(0,1fr)_auto] sm:items-baseline">
                    <span className="font-medium group-hover:text-accent">{s.name}</span>
                    <span className="truncate text-[13.5px] text-ink2">{s.components.map((c) => c.name).join(" · ")}</span>
                    <span className="eyebrow">{s.n_components} molecules</span>
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </Section>
        <Section title="Random vs scaffold evaluation" className="lg:col-span-5">
          {!m ? <SkeletonBlock lines={6} /> : (
            <>
              <GroupedBars ariaLabel="Random-split versus scaffold-split performance of the deployed model" categories={["Macro ROC-AUC", "Macro avg. precision"]} height={230}
                series={[{ name: "random split", color: "var(--c5)", values: [m.random_test?.roc_auc_macro ?? null, m.random_test?.ap_macro ?? null] },
                         { name: "scaffold split", color: "var(--c1)", values: [m.scaffold_test.roc_auc_macro, m.scaffold_test.ap_macro], ci: [m.scaffold_test.ci95.roc_auc_macro ?? null, m.scaffold_test.ci95.ap_macro ?? null] }]} />
              <p className="mt-2 text-[13px] text-ink2">The scaffold split keeps whole structural families out of training, so it is the more honest estimate for new chemistry.</p>
            </>
          )}
        </Section>
      </div>

      <div className="grid gap-x-14 gap-y-12 lg:grid-cols-12">
        <Section title="Two independent engines" className="lg:col-span-7">
          <div className="grid gap-8 sm:grid-cols-2">
            <div>
              <h3 className="font-medium">Molecular engine</h3>
              <p className="mt-1.5 text-[13.5px] leading-relaxed text-ink2">{o?.engines.molecular ?? "…"} A lightweight fingerprint model — not the original OpenPOM message-passing network.</p>
              <Link href="/molecules" className="mt-2 inline-block text-[13.5px] text-accent underline-offset-2 hover:underline">Molecule Explorer →</Link>
            </div>
            <div>
              <h3 className="font-medium">Electronic-nose engine</h3>
              <p className="mt-1.5 text-[13.5px] leading-relaxed text-ink2">{o?.engines.enose ?? "…"} Simulated data; the BME688/ESP32 path has not been validated on hardware.</p>
              <Link href="/electronic-nose" className="mt-2 inline-block text-[13.5px] text-accent underline-offset-2 hover:underline">Electronic Nose →</Link>
            </div>
          </div>
        </Section>
        <Section title="Latest experiments" className="lg:col-span-5">
          {hist.error ? <ErrorState error={hist.error} onRetry={hist.reload} /> : !hist.data ? <SkeletonBlock lines={4} /> : hist.data.entries.length === 0 ? (
            <EmptyState title="No experiments yet">Run a sniff or a mixture and it will be listed here. History is stored locally; no raw inputs are kept.</EmptyState>
          ) : (
            <ul className="divide-y divide-rule text-[13.5px]" data-testid="history-list">
              {hist.data.entries.map((e, i) => (
                <li key={i} className="flex items-baseline justify-between gap-4 py-2"><span className="min-w-0 truncate">{describe(e)}</span><span className="eyebrow shrink-0">{e.utc.slice(5, 16).replace("T", " ")}</span></li>
              ))}
            </ul>
          )}
        </Section>
      </div>
    </div>
  );
}
