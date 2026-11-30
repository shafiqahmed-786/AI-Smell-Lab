"use client";
import { useRef, useState, type DragEvent } from "react";
import { HBarList } from "@/components/charts/Bars";
import { Button, Checkbox, Chip, Field, Input, Segmented } from "@/components/ui/controls";
import { EmptyState, ErrorState, SkeletonBlock } from "@/components/ui/feedback";
import { Icon } from "@/components/ui/Icon";
import { PageHeader, Section, Stat } from "@/components/ui/structure";
import { DataTable, type Column } from "@/components/ui/table";
import { useRun } from "@/hooks/useAsync";
import { api } from "@/lib/api";
import { downloadText } from "@/lib/download";
import { bytes, cn, fmt, fmtInt } from "@/lib/formatting";
import { MAX_BATCH_ROWS, MAX_UPLOAD_BYTES, validateCsvFile } from "@/lib/validation";
import type { BatchResponse, BatchRow } from "@/lib/types";
import { useToast } from "@/providers/ToastProvider";

const EXAMPLE = "name,smiles\nvanillin,COc1cc(C=O)ccc1O\nlimonene,CC1=CCC(CC1)C(C)=C\nisoamyl acetate,CC(C)CCOC(C)=O\nmenthol,CC(C)C1CCC(C)CC1O\nnot a molecule,this-is-not-smiles\nethanol,CCO\n";

export default function BatchPage() {
  const toast = useToast();
  const input = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState<File | null>(null);
  const [fileError, setFileError] = useState<string | null>(null);
  const [drag, setDrag] = useState(false);
  const [topK, setTopK] = useState(5);
  const [all, setAll] = useState(false);
  const [column, setColumn] = useState("");
  const run = useRun((signal, f: File) => api.batch(f, { top_k: topK, include_all: all, column: column.trim() || undefined }, { signal }));
  const [res, setRes] = useState<BatchResponse | null>(null);

  const take = (f: File | undefined) => {
    if (!f) return;
    const err = validateCsvFile(f);
    setFileError(err);
    setFile(err ? null : f);
  };
  const onDrop = (e: DragEvent) => { e.preventDefault(); setDrag(false); take(e.dataTransfer.files[0]); };
  const analyse = async () => { if (!file) return; const r = await run.run(file); if (r) { setRes(r); toast.push({ kind: "success", title: `Analysed ${fmtInt(r.summary.n_rows)} rows`, detail: `${r.summary.n_invalid} invalid` }); } };

  const kind = res?.summary.value_kind ?? "model_score";
  const columns: Column<BatchRow>[] = res ? [
    { key: "row", header: "#", mono: true, sort: (r) => r.row, cell: (r) => r.row + 1 },
    { key: "smiles", header: "SMILES", mono: true, className: "max-w-[16rem] truncate", cell: (r) => <span title={r.smiles}>{r.smiles}</span> },
    { key: "valid", header: "Status", cell: (r) => r.valid ? <Chip tone="accent">valid</Chip> : <span title={String(r.error)}><Chip tone="citrus">invalid</Chip></span> },
    { key: "formula", header: "Formula", mono: true, sort: (r) => String(r.formula ?? ""), cell: (r) => r.formula ?? "—" },
    { key: "mol_weight", header: "MW", align: "right", mono: true, sort: (r) => (typeof r.mol_weight === "number" ? r.mol_weight : null), cell: (r) => (typeof r.mol_weight === "number" ? r.mol_weight.toFixed(2) : "—") },
    ...Array.from({ length: topK }, (_, n): Column<BatchRow> => ({ key: `top${n + 1}`, header: `Top ${n + 1}`, cell: (r) => {
      const l = r[`top${n + 1}_descriptor`], v = r[`top${n + 1}_${kind}`];
      return l ? <span>{String(l)} <span className="num font-mono text-[12px] text-ink2">{typeof v === "number" ? v.toFixed(2) : ""}</span></span> : "—";
    } })),
  ] : [];
  const maxCount = Math.max(1, ...(res?.top1_distribution.map((d) => d.count) ?? [1]));

  return (
    <>
      <PageHeader eyebrow="Experiment · 03" title="Batch Analyzer" description="Upload a CSV of SMILES, validate every structure and rank the leading odor descriptors for each molecule. Files are processed in memory and never stored." />
      <div className="grid gap-x-12 gap-y-10 lg:grid-cols-12">
        <aside className="space-y-7 lg:col-span-5">
          <Section title="1 · File">
            <label onDragOver={(e) => { e.preventDefault(); setDrag(true); }} onDragLeave={() => setDrag(false)} onDrop={onDrop} htmlFor="csv-file" data-testid="dropzone"
              className={cn("flex cursor-pointer flex-col items-center justify-center gap-2 rounded-md border border-dashed px-4 py-9 text-center transition-colors", drag ? "border-accent bg-accent-soft" : "border-rule2 hover:bg-surface2/60")}>
              <Icon name="upload" size={20} className="text-ink2" />
              <span className="text-sm font-medium">{file ? file.name : "Drop a .csv here or choose a file"}</span>
              <span className="text-[12.5px] text-ink2">{file ? bytes(file.size) : `Up to ${bytes(MAX_UPLOAD_BYTES)} and ${fmtInt(MAX_BATCH_ROWS)} rows · a column named “smiles”`}</span>
              <input ref={input} id="csv-file" data-testid="csv-input" type="file" accept=".csv,text/csv" className="sr-only" onChange={(e) => take((e.target as HTMLInputElement).files?.[0])} />
            </label>
            {fileError && <p role="alert" className="mt-2 text-[13px] text-err-ink">{fileError}</p>}
            <Button variant="ghost" size="sm" icon="download" className="mt-2" onClick={() => downloadText("smell-lab-example.csv", EXAMPLE, "text/csv")}>Download an example CSV</Button>
          </Section>
          <Section title="2 · Options">
            <div className="space-y-4">
              <Field label="Descriptors per molecule"><Segmented label="Top-k" options={[3, 5, 10].map((v) => ({ value: v, label: `Top ${v}` }))} value={topK} onChange={setTopK} /></Field>
              <Checkbox checked={all} onChange={setAll}>Include all 138 descriptor columns in the CSV export</Checkbox>
              <Field label="SMILES column (optional)" htmlFor="col" hint="Leave empty to auto-detect “smiles”, “canonical_smiles” or “nonStereoSMILES”."><Input id="col" value={column} onChange={(e) => setColumn(e.target.value)} className="max-w-[14rem]" /></Field>
            </div>
          </Section>
          <Button variant="primary" icon="play" className="w-full" disabled={!file} loading={run.loading} onClick={analyse} data-testid="run-batch">Analyse molecules</Button>
        </aside>

        <div className="min-w-0 space-y-10 lg:col-span-7">
          {run.error && <ErrorState error={run.error} onRetry={analyse} title="The file could not be analysed" />}
          {run.loading && !res && <SkeletonBlock lines={9} />}
          {!res && !run.loading && !run.error && <EmptyState title="No results yet" icon="table">Choose a CSV and press Analyse. You will get validity counts, a ranking of leading descriptors per molecule and a downloadable CSV.</EmptyState>}
          {res && (
            <div className={cn("space-y-10", run.loading && "opacity-60")} data-testid="batch-result">
              <Section title="Summary" aside={`${res.summary.featurizer} · model v${res.summary.model_version}`}>
                <div className="grid grid-cols-3 gap-6">
                  <Stat label="Rows processed" value={fmtInt(res.summary.n_rows)} /><Stat label="Valid" value={fmtInt(res.summary.n_valid)} /><Stat label="Invalid" value={fmtInt(res.summary.n_invalid)} />
                </div>
                <div className="mt-5 flex flex-wrap gap-2">
                  <Button size="sm" icon="download" onClick={() => { downloadText("smell-predictions.csv", res.csv, "text/csv"); toast.push({ title: "Downloaded smell-predictions.csv" }); }} data-testid="download-csv">Download CSV</Button>
                  <Button size="sm" icon="download" onClick={() => { downloadText("smell-summary.json", JSON.stringify({ summary: res.summary, top1_distribution: res.top1_distribution }, null, 2), "application/json"); toast.push({ title: "Downloaded smell-summary.json" }); }}>Download JSON summary</Button>
                </div>
              </Section>
              {res.top1_distribution.length > 0 && (
                <Section title="Prediction distribution" aside="most common top-ranked descriptor">
                  <HBarList ariaLabel="Distribution of top-ranked descriptors" max={maxCount} labelWidth="8rem" items={res.top1_distribution.map((d) => ({ label: d.label, value: d.count, display: String(d.count) }))} format={(v) => String(v)} />
                </Section>
              )}
              {res.summary.n_invalid > 0 && (
                <Section title="Invalid rows" aside={`${res.summary.n_invalid} total`}>
                  <ul className="divide-y divide-rule text-[13px]" data-testid="invalid-rows">
                    {res.summary.invalid_rows.slice(0, 8).map((r) => <li key={r.row} className="grid gap-x-4 py-1.5 sm:grid-cols-[3rem_minmax(0,1fr)_minmax(0,1.4fr)]"><span className="num font-mono text-ink2">#{r.row + 1}</span><span className="mono truncate" title={r.smiles}>{r.smiles || "(empty)"}</span><span className="text-err-ink">{r.error}</span></li>)}
                  </ul>
                </Section>
              )}
              <Section title="Results" aside={res.rows_total > res.preview_limit ? `preview of the first ${res.preview_limit} of ${fmtInt(res.rows_total)} rows · the CSV has all rows` : `${fmtInt(res.rows_total)} rows`}>
                <DataTable columns={columns} rows={res.rows} getKey={(r) => String(r.row)} pageSize={12} searchText={(r) => `${r.smiles} ${r.formula ?? ""} ${String(r.top1_descriptor ?? "")}`} caption="Batch predictions" />
                <p className="mt-2 text-[12.5px] text-ink2">{fmt(res.rows.length, 0)} rows shown · values are {kind === "calibrated_probability" ? "calibrated probabilities" : "model scores"}. {res.summary.note}</p>
              </Section>
            </div>
          )}
        </div>
      </div>
    </>
  );
}
