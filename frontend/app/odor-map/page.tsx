"use client";
import { useMemo, useState } from "react";
import { ScatterCanvas, clusterColor } from "@/components/charts/Scatter";
import { Chip, Field, Input } from "@/components/ui/controls";
import { ErrorState, Notice, Skeleton } from "@/components/ui/feedback";
import { Caveat, DL, PageHeader, Section } from "@/components/ui/structure";
import { useAsync } from "@/hooks/useAsync";
import { api } from "@/lib/api";
import { cn, fmt, fmtInt, pct } from "@/lib/formatting";
import { useTheme } from "@/providers/ThemeProvider";
import Link from "next/link";

export default function OdorMapPage() {
  const { resolved } = useTheme();
  const map = useAsync((signal) => api.odorMap({ signal }), []);
  const [cluster, setCluster] = useState<number | null>(null);
  const [sel, setSel] = useState<number | null>(null);
  const [q, setQ] = useState("");
  const [qMsg, setQMsg] = useState<string | null>(null);
  const d = map.data;
  const sizes = useMemo(() => (d ? d.summary.clusters.map((c) => c.size) : []), [d]);

  const find = () => {
    if (!d || !q.trim()) return;
    const i = d.smiles.findIndex((s) => s === q.trim()) >= 0 ? d.smiles.findIndex((s) => s === q.trim()) : d.smiles.findIndex((s) => s.includes(q.trim()));
    if (i < 0) { setQMsg("Not in the reference set."); return; }
    setQMsg(null); setSel(i); setCluster(null);
  };
  const info = d && sel !== null ? { smiles: d.smiles[sel] ?? "", labels: d.top_labels[sel] ?? "", n: d.n_labels[sel] ?? 0, cl: d.cluster[sel] ?? 0 } : null;
  const clusterInfo = d && (cluster ?? info?.cl) !== undefined && (cluster ?? info?.cl) !== null ? d.summary.clusters.find((c) => c.cluster === (cluster ?? info?.cl)) : undefined;

  return (
    <>
      <PageHeader eyebrow="Experiment · 06" title="Odor Map" description="Every reference molecule projected into two dimensions by PCA of its circular fingerprint, coloured by k-means cluster. Hover to inspect, click to select." />
      {map.error ? <ErrorState error={map.error} onRetry={map.reload} /> : !d ? <Skeleton className="h-[560px] w-full" /> : (
        <div className="grid gap-x-10 gap-y-8 lg:grid-cols-12" data-testid="odor-map">
          <div className="lg:col-span-8">
            <ScatterCanvas x={d.x} y={d.y} cluster={d.cluster} activeCluster={cluster} selected={sel} onSelect={(i) => { setSel(i); }} height={580}
              tooltip={(i) => <span><span className="mono block break-all">{d.smiles[i]}</span><span className="text-ink2">{d.top_labels[i] || "no labels"} · cluster {d.cluster[i]}</span></span>} />
            <div className="mt-3 flex flex-wrap gap-1.5" role="group" aria-label="Filter by cluster">
              <button type="button" onClick={() => setCluster(null)} aria-pressed={cluster === null} className={cn("rounded-sm border px-2 py-1 text-[12.5px]", cluster === null ? "border-accent bg-accent-soft text-accent" : "border-rule2 text-ink2 hover:bg-surface2")}>All clusters</button>
              {d.summary.clusters.map((c) => (
                <button type="button" key={c.cluster} data-testid={`cluster-${c.cluster}`} aria-pressed={cluster === c.cluster} onClick={() => setCluster(cluster === c.cluster ? null : c.cluster)}
                  className={cn("inline-flex items-center gap-1.5 rounded-sm border px-2 py-1 text-[12.5px]", cluster === c.cluster ? "border-accent bg-accent-soft text-ink" : "border-rule2 text-ink2 hover:bg-surface2")}>
                  <span className="inline-block h-2.5 w-2.5 rounded-full" style={{ background: clusterColor(c.cluster, resolved === "dark") }} />{c.cluster}<span className="num text-ink3">{fmtInt(sizes[c.cluster])}</span>
                </button>
              ))}
            </div>
            <Caveat>Colours are k-means clusters on 20 PCA components, not odor classes. {d.n.toLocaleString("en-US")} molecules are drawn from {d.summary.method}.</Caveat>
          </div>

          <div className="space-y-8 lg:col-span-4">
            <Notice kind="warn" title="Proximity is not odor similarity">Spearman correlation between map distance and shared-odor overlap is only {fmt(d.summary.spearman_2d_distance_vs_label_jaccard, 3)} in 2-D ({fmt(d.summary.spearman_20d_distance_vs_label_jaccard, 3)} in 20-D). The two PCA axes carry {pct(d.summary.explained_variance_ratio_pc1_pc2[0] + d.summary.explained_variance_ratio_pc1_pc2[1], 1)} of the variance.</Notice>
            <Section title="Find a molecule">
              <form onSubmit={(e) => { e.preventDefault(); find(); }}>
                <Field label="SMILES (exact or partial)" htmlFor="omq" error={qMsg}><Input id="omq" mono value={q} onChange={(e) => setQ(e.target.value)} placeholder="COc1cc(C=O)ccc1O" /></Field>
              </form>
            </Section>
            <Section title="Selected molecule">
              {info ? (
                <div className="space-y-3" data-testid="selected-molecule">
                  <p className="mono break-all text-[13px]">{info.smiles}</p>
                  <DL items={[["Cluster", info.cl], ["Odor labels", info.n]]} />
                  <p className="flex flex-wrap gap-1">{info.labels ? info.labels.split(", ").map((l) => <Chip key={l}>{l}</Chip>) : <span className="text-[13px] text-ink2">No annotated labels.</span>}</p>
                  <Link href={`/molecules?smiles=${encodeURIComponent(info.smiles)}`} className="inline-block text-[13.5px] text-accent underline-offset-2 hover:underline">Open in Molecule Explorer →</Link>
                </div>
              ) : <p className="text-[13.5px] text-ink2">Click a point, or search by SMILES.</p>}
            </Section>
            {clusterInfo && (
              <Section title={`Cluster ${clusterInfo.cluster} enrichment`} aside={`${fmtInt(clusterInfo.size)} molecules`}>
                <ul className="divide-y divide-rule text-[13.5px]">
                  {clusterInfo["enriched_descriptors_(label,lift,count)"].map(([l, lift, n]) => <li key={l} className="flex justify-between py-1.5"><span>{l}</span><span className="num font-mono text-[12.5px] text-ink2">{lift}× · n={n}</span></li>)}
                </ul>
                <Caveat>Lift = how much more common the descriptor is in this cluster than in the whole set.</Caveat>
              </Section>
            )}
          </div>
        </div>
      )}
    </>
  );
}
