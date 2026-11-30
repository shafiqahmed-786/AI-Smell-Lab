"use client";
import { useMemo, useState } from "react";
import { GroupedBars, ReliabilityPlot } from "@/components/charts/Plots";
import { StressTable } from "@/components/shared/StressTable";
import { Button, Segmented } from "@/components/ui/controls";
import { ErrorState, Notice, SkeletonBlock } from "@/components/ui/feedback";
import { Dialog, TabPanel, Tabs } from "@/components/ui/overlay";
import { Caveat, DL, PageHeader, Section, Stat } from "@/components/ui/structure";
import { DataTable, type Column } from "@/components/ui/table";
import { useAsync } from "@/hooks/useAsync";
import { api } from "@/lib/api";
import { fmt, fmtRange, pct, shortHash } from "@/lib/formatting";
import type { Research, ResearchConfig } from "@/lib/types";

type Tab = "split" | "models" | "calibration" | "labels" | "enose" | "repro";
const TABS: Array<{ id: Tab; label: string }> = [
  { id: "split", label: "Random vs scaffold" }, { id: "models", label: "All configurations" }, { id: "calibration", label: "Calibration" },
  { id: "labels", label: "Per-label" }, { id: "enose", label: "Electronic nose" }, { id: "repro", label: "Reproducibility" },
];
const METRICS = [["roc_auc_macro", "Macro ROC-AUC"], ["roc_auc_micro", "Micro ROC-AUC"], ["ap_macro", "Macro avg. precision"], ["ap_micro", "Micro avg. precision"]] as const;
type MetricKey = (typeof METRICS)[number][0];
const MODELS = ["lr_balanced", "lr_unweighted", "extra_trees", "random_forest", "tanimoto_knn"];

function SplitTab({ r }: { r: Research }) {
  const [metric, setMetric] = useState<MetricKey>("roc_auc_macro");
  const [fs, setFs] = useState("fp+ext");
  const get = (split: string, model: string): ResearchConfig | undefined => r.configs.find((c) => c.split === split && c.model === model && c.feature_set === fs);
  const series = (split: string, color: string) => ({ name: `${split} split`, color, values: MODELS.map((m) => get(split, m)?.[metric] ?? null), ci: MODELS.map((m) => { const c = get(split, m)?.ci95[metric]; return c ? ([c[0], c[1]] as [number, number]) : null; }) });
  const base = (split: string) => r.configs.find((c) => c.split === split && c.model === "lr_balanced" && c.feature_set === "fp+core");
  const protocols = [
    ["A · v1 as published", "RDKit Morgan + 8 descriptors", `random 85/15 (n=${r.v1_published.n_test ?? "?"})`, fmt(r.v1_published.roc_auc_macro, 4), fmt(r.v1_published.roc_auc_micro, 4), `${fmt(r.v1_published.ap_macro_subsampled, 4)} (every 2nd label only)`],
    ["B · v1 protocol re-run", "built-in features, same rows", "random 85/15", fmt(r.v1_protocol_reference.roc_auc_macro, 4), fmt(r.v1_protocol_reference.roc_auc_micro, 4), `${fmt(r.v1_protocol_reference.ap_macro, 4)} (all eligible labels)`],
    ["C · baseline family", "built-in fp+core, LR balanced", "random 70/15/15", fmt(base("random")?.roc_auc_macro, 4), fmt(base("random")?.roc_auc_micro, 4), fmt(base("random")?.ap_macro, 4)],
    ["D · baseline family", "built-in fp+core, LR balanced", "scaffold 70/15/15", fmt(base("scaffold")?.roc_auc_macro, 4), fmt(base("scaffold")?.roc_auc_micro, 4), fmt(base("scaffold")?.ap_macro, 4)],
  ];
  const sp = r.splits;
  return (
    <div className="grid gap-x-12 gap-y-10 lg:grid-cols-12">
      <div className="lg:col-span-8">
        <div className="mb-4 flex flex-wrap items-center gap-3">
          <Segmented label="Metric" options={METRICS.map(([v, l]) => ({ value: v, label: l }))} value={metric} onChange={setMetric} />
          <Segmented label="Feature set" options={["fp", "fp+core", "fp+ext"].map((v) => ({ value: v, label: v }))} value={fs} onChange={setFs} />
        </div>
        <GroupedBars ariaLabel="Random versus scaffold split performance by model" categories={MODELS.map((m) => m.replace("_", " "))} height={300} series={[series("random", "var(--c5)"), series("scaffold", "var(--c1)")]} />
        <Caveat>Held-out test sets. Whiskers are 95% half-sample intervals (they ignore scaffold clustering and are somewhat optimistic). Deployed model: {r.selected.model} on {r.selected.feature_set}, chosen by validation macro average precision.</Caveat>
      </div>
      <div className="space-y-6 lg:col-span-4">
        <Section title="Why two splits?">
          <div className="grid grid-cols-2 gap-5">
            <Stat label="Random" value={pct(sp.random?.test_molecules_whose_group_is_in_train_fraction, 0)} sub="of test molecules share a scaffold group with training" />
            <Stat label="Scaffold" value={pct(sp.scaffold?.test_molecules_whose_group_is_in_train_fraction, 0)} sub="by construction" />
          </div>
          <Caveat>{sp.scaffold ? `Scaffold split: ${sp.scaffold.n_train} / ${sp.scaffold.n_val} / ${sp.scaffold.n_test} molecules (train / val / test).` : ""} Labels without positives in a split are reported undefined, never dropped silently.</Caveat>
        </Section>
      </div>
      <Section title="Protocols are reported separately" className="lg:col-span-12" aside="never mixed">
        <div className="scroll-x rounded-md border border-rule"><table className="w-full min-w-max text-[13px]">
          <thead><tr className="border-b border-rule2 bg-surface2/60 text-left text-[12px] text-ink2">{["Protocol", "Features / model", "Split", "Macro ROC-AUC", "Micro ROC-AUC", "Macro AP"].map((h) => <th key={h} className="px-3 py-2 font-medium">{h}</th>)}</tr></thead>
          <tbody>{protocols.map((row) => <tr key={row[0]} className="border-b border-rule last:border-0">{row.map((c, i) => <td key={i} className={i > 2 ? "num px-3 py-2 font-mono text-[12.5px]" : "px-3 py-2"}>{c}</td>)}</tr>)}</tbody>
        </table></div>
        <Caveat>{r.v1_protocol_reference.note}</Caveat>
      </Section>
    </div>
  );
}

function ModelsTab({ r }: { r: Research }) {
  const cols: Column<ResearchConfig>[] = [
    { key: "split", header: "Split", sort: (c) => c.split }, { key: "feature_set", header: "Features", sort: (c) => c.feature_set, mono: true }, { key: "model", header: "Model", sort: (c) => c.model, mono: true },
    { key: "val", header: "Val AP", align: "right", mono: true, sort: (c) => c.val_ap_macro, cell: (c) => fmt(c.val_ap_macro, 4) },
    { key: "auc", header: "Macro ROC-AUC", align: "right", mono: true, sort: (c) => c.roc_auc_macro, cell: (c) => fmt(c.roc_auc_macro, 4) },
    { key: "aucci", header: "95% interval", align: "right", mono: true, cell: (c) => fmtRange(c.ci95.roc_auc_macro) },
    { key: "mic", header: "Micro ROC-AUC", align: "right", mono: true, sort: (c) => c.roc_auc_micro, cell: (c) => fmt(c.roc_auc_micro, 4) },
    { key: "ap", header: "Macro AP", align: "right", mono: true, sort: (c) => c.ap_macro, cell: (c) => fmt(c.ap_macro, 4) },
    { key: "apci", header: "95% interval", align: "right", mono: true, cell: (c) => fmtRange(c.ci95.ap_macro) },
    { key: "f1", header: "Micro-F1", align: "right", mono: true, sort: (c) => c.f1_micro, cell: (c) => fmt(c.f1_micro, 3) },
    { key: "h5", header: "Hit@5", align: "right", mono: true, sort: (c) => c.hit_at_5, cell: (c) => fmt(c.hit_at_5, 3) },
  ];
  const stab = useMemo(() => {
    const g = new Map<string, number[]>();
    for (const s of r.stability) { const k = `${s.split} · ${s.model} · ${s.feature_set}`; g.set(k, [...(g.get(k) ?? []), s.roc_auc_macro]); }
    return [...g.entries()].map(([k, v]) => { const m = v.reduce((a, b) => a + b, 0) / v.length; const sd = Math.sqrt(v.reduce((a, b) => a + (b - m) ** 2, 0) / Math.max(1, v.length - 1)); return { k, m, sd, n: v.length }; });
  }, [r.stability]);
  return (
    <div className="space-y-10">
      <Section title={`${r.configs.length} configurations`} aside="test metrics; selection used validation AP only">
        <DataTable columns={cols} rows={r.configs} getKey={(c) => `${c.split}${c.feature_set}${c.model}`} pageSize={10} searchText={(c) => `${c.split} ${c.feature_set} ${c.model}`} initialSort={{ key: "auc", dir: "desc" }} caption="All evaluated configurations" />
      </Section>
      <Section title="Seed stability" aside="macro ROC-AUC across seeds; split re-drawn per seed">
        <ul className="divide-y divide-rule text-[13.5px]">{stab.map((s) => <li key={s.k} className="flex justify-between gap-4 py-1.5"><span className="mono">{s.k}</span><span className="num font-mono text-ink2">{s.m.toFixed(4)} ± {s.sd.toFixed(4)} (n={s.n})</span></li>)}</ul>
      </Section>
    </div>
  );
}

export default function ResearchPage() {
  const { data: r, error, reload } = useAsync((signal) => api.research({ signal }), []);
  const [tab, setTab] = useState<Tab>("split");
  const [dlg, setDlg] = useState<"molecular" | "enose" | null>(null);
  const cal = r?.calibration;
  const labelCols: Column<Research["per_label"][number]>[] = [
    { key: "label", header: "Descriptor", sort: (x) => x.label }, { key: "pos", header: "Test positives", align: "right", mono: true, sort: (x) => x.support_pos, cell: (x) => x.support_pos },
    { key: "auc", header: "ROC-AUC", align: "right", mono: true, sort: (x) => x.roc_auc, cell: (x) => (x.roc_auc === null ? "undefined" : x.roc_auc.toFixed(3)) },
    { key: "ap", header: "Avg. precision", align: "right", mono: true, sort: (x) => x.average_precision, cell: (x) => (x.average_precision === null ? "undefined" : x.average_precision.toFixed(3)) },
    { key: "cal", header: "Calibration", cell: (x) => x.calibration_mode ?? "—" }, { key: "status", header: "Status", className: "text-ink2", cell: (x) => x.status },
  ];
  const mm = r?.manifests.molecular as Record<string, any> | null | undefined; // eslint-disable-line @typescript-eslint/no-explicit-any

  return (
    <>
      <PageHeader eyebrow="Research" title="Research Dashboard" description="Benchmarks, calibration and experiment records, read directly from the artifacts the models were trained and evaluated with. Nothing on this page is typed in by hand." />
      {error ? <ErrorState error={error} onRetry={reload} /> : !r ? <SkeletonBlock lines={10} /> : (
        <div data-testid="research">
          <Tabs label="Research sections" tabs={TABS} value={tab} onChange={setTab} />
          <TabPanel id="split" value={tab}><SplitTab r={r} /></TabPanel>
          <TabPanel id="models" value={tab}><ModelsTab r={r} /></TabPanel>
          <TabPanel id="calibration" value={tab}>
            <div className="grid gap-x-12 gap-y-8 lg:grid-cols-12">
              <div className="lg:col-span-6">
                {cal?.reliability && <ReliabilityPlot series={[{ name: "after Platt scaling", color: "var(--c1)", bins: cal.reliability.platt }, { name: `raw output (${(cal.raw_output_kind ?? "").replace(/_/g, " ")})`, color: "var(--c2)", bins: cal.reliability.raw_output }]} />}
              </div>
              <div className="space-y-6 lg:col-span-6">
                <div className="grid grid-cols-3 gap-5">
                  <Stat label="Brier" value={fmt(cal?.report?.brier_micro, 4)} sub={`raw ${fmt(cal?.raw_report?.brier_micro, 4)}`} />
                  <Stat label="ECE" value={fmt(cal?.report?.ece_uniform_10bins, 4)} sub={`raw ${fmt(cal?.raw_report?.ece_uniform_10bins, 4)}`} />
                  <Stat label="Brier skill" value={fmt(cal?.report?.brier_skill_vs_prevalence, 3)} sub="vs prevalence baseline" />
                </div>
                <Notice title={cal?.aggregate_pass ? "Aggregate calibration passed a pre-set rule" : "Outputs are model scores"}>{cal?.caveat} {cal?.n_pooled} rare descriptors share a pooled calibrator and are marked † in the app.</Notice>
                <Caveat>Platt scaling is fitted on validation data and evaluated on the scaffold test set. For this random-forest model the raw vote shares were already close to calibrated in aggregate, so the curves nearly coincide.</Caveat>
              </div>
            </div>
          </TabPanel>
          <TabPanel id="labels" value={tab}>
            <DataTable columns={labelCols} rows={r.per_label} getKey={(x) => x.label} pageSize={15} searchText={(x) => x.label} initialSort={{ key: "pos", dir: "desc" }} caption="Per-label metrics on the scaffold test set" />
            <Caveat>Labels with no positives (or no negatives) in the test split are listed as undefined rather than dropped.</Caveat>
          </TabPanel>
          <TabPanel id="enose" value={tab}>
            <Notice kind="sim" title="Simulation">Held-out simulated scenarios; not measured sensor data.</Notice>
            <div className="mt-6"><StressTable results={r.enose} /></div>
          </TabPanel>
          <TabPanel id="repro" value={tab}>
            <div className="grid gap-x-12 gap-y-8 lg:grid-cols-12">
              <Section title="Provenance" className="lg:col-span-7">
                <DL items={[["Dataset SHA-256", <span key="d" className="mono" title={String((r.dataset_audit as Record<string, unknown>).dataset_sha256)}>{shortHash(String((r.dataset_audit as Record<string, unknown>).dataset_sha256), 16)}</span>],
                  ["Molecular bundle", <span key="b" className="mono" title={r.bundle.sha256}>{shortHash(r.bundle.sha256, 16)} · {(r.bundle.bytes / 1e6).toFixed(1)} MB</span>],
                  ["Featurizer", String(mm?.featurizer ?? "—")], ["Python", String(mm?.python ?? "—")], ["scikit-learn", String(mm?.libraries?.["scikit-learn"] ?? "—")],
                  ["Seeds", JSON.stringify(mm?.seeds ?? {})], ["Created", String(mm?.created_utc ?? "—")]]} />
                <div className="mt-4 flex flex-wrap gap-2"><Button size="sm" onClick={() => setDlg("molecular")}>View molecular manifest</Button><Button size="sm" onClick={() => setDlg("enose")}>View e-nose manifest</Button></div>
              </Section>
              <Section title="Selection rule" className="lg:col-span-5"><p className="text-[13.5px] text-ink2">{r.selection_rule}. The test split was touched once per configuration; thresholds and calibrators were fitted on validation data only.</p></Section>
            </div>
            <Dialog open={dlg !== null} onClose={() => setDlg(null)} title={dlg === "enose" ? "E-nose manifest" : "Molecular manifest"} wide>
              <pre className="mono max-h-[60vh] overflow-auto whitespace-pre-wrap break-words text-[12px]">{JSON.stringify(dlg === "enose" ? r.manifests.enose : r.manifests.molecular, null, 2)}</pre>
            </Dialog>
          </TabPanel>
        </div>
      )}
    </>
  );
}
