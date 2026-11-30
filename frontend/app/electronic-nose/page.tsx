"use client";
import { useEffect, useState } from "react";
import { ChannelBars, HBarList } from "@/components/charts/Bars";
import { StressTable } from "@/components/shared/StressTable";
import { Button, Field, Input, Select, Slider } from "@/components/ui/controls";
import { ErrorState, SimulationNotice, SkeletonBlock } from "@/components/ui/feedback";
import { Caveat, PageHeader, Section, Stat } from "@/components/ui/structure";
import { useAsync, useRun } from "@/hooks/useAsync";
import { api } from "@/lib/api";
import { cn, fmt, pct } from "@/lib/formatting";
import { validateSeed } from "@/lib/validation";

const CONDITIONS = [["standard", "Standard"], ["increased_noise", "Increased noise"], ["humidity_shift", "Humidity shift (82–95 %RH)"], ["sensor_drift", "Sensor drift"], ["mixture_ratio_shift", "Mixture-ratio shift"]] as const;

export default function ElectronicNosePage() {
  const samples = useAsync((signal) => api.samples({ signal }), []);
  const results = useAsync((signal) => api.enoseResults({ signal }), []);
  const [sample, setSample] = useState("Coffee");
  const [cond, setCond] = useState("standard");
  const [sniffs, setSniffs] = useState(1);
  const [nObs, setNObs] = useState(100);
  const [seed, setSeed] = useState(11);
  const seedError = validateSeed(seed);
  const run = useRun((signal, b: { sample: string; condition: string; sniffs: number; n_obs: number; seed: number }) => api.enoseSimulate(b, { signal }));
  const go = () => { if (!seedError) void run.run({ sample, condition: cond, sniffs, n_obs: nObs, seed }); };
  useEffect(() => { go(); // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  const r = run.data;

  return (
    <>
      <PageHeader eyebrow="Experiment · 07" title="Electronic Nose" description="Stress the simulated sensor array: choose a recipe and a nuisance condition, run many observations, and see how often the classifier is right, abstains or is confused." />
      <div className="space-y-4 pb-8"><SimulationNotice /></div>
      <div className="grid gap-x-12 gap-y-10 lg:grid-cols-12">
        <aside className="space-y-6 lg:col-span-4">
          <Section title="Experiment">
            <div className="space-y-4">
              <Field label="Recipe" htmlFor="enose-sample"><Select id="enose-sample" value={sample} onChange={(e) => setSample(e.target.value)} data-testid="enose-sample">{(samples.data?.samples ?? [{ name: "Coffee" }]).map((s) => <option key={s.name}>{s.name}</option>)}</Select></Field>
              <fieldset><legend className="mb-1.5 text-[13px] font-medium">Condition</legend>
                <div className="divide-y divide-rule border-y border-rule" role="radiogroup" aria-label="Condition">
                  {CONDITIONS.map(([v, l]) => <button key={v} type="button" role="radio" aria-checked={cond === v} data-testid={`cond-${v}`} onClick={() => setCond(v)} className={cn("relative block w-full px-3 py-2 text-left text-[13.5px]", cond === v ? "bg-surface2 font-medium text-accent" : "text-ink2 hover:bg-surface2/60 hover:text-ink")}>{cond === v && <span aria-hidden="true" className="absolute inset-y-1.5 left-0 w-[2.5px] rounded-full bg-accent" />}{l}</button>)}
                </div></fieldset>
              <Slider label="Averaged sniffs" value={sniffs} min={1} max={10} onChange={setSniffs} />
              <Slider label="Observations" value={nObs} min={10} max={500} step={10} onChange={setNObs} />
              <Field label="Random seed" htmlFor="enose-seed" error={seedError}><Input id="enose-seed" type="number" value={seed} onChange={(e) => setSeed(Number(e.target.value))} className="max-w-[10rem]" mono /></Field>
              <Button variant="primary" icon="play" className="w-full" loading={run.loading} disabled={!!seedError} onClick={go} data-testid="run-enose">Run experiment</Button>
            </div>
          </Section>
        </aside>
        <div className="min-w-0 space-y-10 lg:col-span-8">
          {run.error && <ErrorState error={run.error} onRetry={go} />}
          {!r && !run.error && <SkeletonBlock lines={8} />}
          {r && (
            <div className={cn("space-y-10", run.loading && "opacity-60")} data-testid="enose-result">
              <Section title={`${r.sample} · ${r.condition_label}`} aside={`${r.n_obs} observations · ${r.sniffs}× averaging · seed ${r.seed}`}>
                <div className="grid grid-cols-3 gap-6">
                  <Stat label="Forced-choice accuracy" value={pct(r.forced_choice_accuracy, 1)} sub="ignoring abstention" /><Stat label="Abstention rate" value={pct(r.abstention_rate, 1)} sub="Unknown / insufficient confidence" /><Stat label="Mean humidity" value={`${fmt(r.sensor.humidity_mean, 0)}%`} sub="simulated reading" />
                </div>
              </Section>
              <div className="grid gap-x-8 gap-y-8 xl:grid-cols-2">
                <Section title="Prediction distribution"><HBarList ariaLabel="Distribution of predictions" max={r.n_obs} labelWidth="8.5rem" items={r.distribution.map((d) => ({ label: d.label, value: d.count, display: String(d.count) }))} format={(v) => String(v)} /></Section>
                <Section title="Mean sensor response" aside="± sd"><ChannelBars values={r.sensor.mean} std={r.sensor.std} roles={r.sensor.roles} animateKey={`${r.sample}${r.condition}${r.seed}${r.n_obs}`} height={170} /></Section>
              </div>
            </div>
          )}
        </div>
      </div>
      <div className="mt-14">
        <Section title="Recorded held-out stress tests" aside="from artifacts/enose · simulated">
          {results.error ? <ErrorState error={results.error} onRetry={results.reload} /> : !results.data ? <SkeletonBlock lines={8} /> : (
            <>
              <StressTable results={results.data} />
              <Caveat>Averaging {Object.keys(results.data.sniff_averaging).join(", ")} sniffs gives accuracies of {Object.values(results.data.sniff_averaging).map((v) => fmt(v.accuracy, 3)).join(", ")} for the deployed classifier under standard conditions. {results.data.selected.selection_rule}.</Caveat>
            </>
          )}
        </Section>
      </div>
    </>
  );
}
