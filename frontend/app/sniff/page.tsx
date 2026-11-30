"use client";
import { useEffect, useState } from "react";
import { ChannelBars, HBarList } from "@/components/charts/Bars";
import { DescriptorBars } from "@/components/shared/Descriptors";
import { Button, Chip, Field, Input, Segmented } from "@/components/ui/controls";
import { EmptyState, ErrorState, SimulationNotice, SkeletonBlock } from "@/components/ui/feedback";
import { Icon } from "@/components/ui/Icon";
import { Dialog } from "@/components/ui/overlay";
import { Caveat, PageHeader, Section, Stat } from "@/components/ui/structure";
import { useAsync, useRun } from "@/hooks/useAsync";
import { api } from "@/lib/api";
import { cn, fmt, pct } from "@/lib/formatting";
import { validateSeed } from "@/lib/validation";
import type { SniffResponse } from "@/lib/types";
import { useToast } from "@/providers/ToastProvider";

const SNIFF_OPTIONS = [1, 3, 5, 10].map((v) => ({ value: v, label: `${v}×` }));

export default function SniffLabPage() {
  const toast = useToast();
  const samples = useAsync((signal) => api.samples({ signal }), []);
  const [sample, setSample] = useState("Coffee");
  const [sniffs, setSniffs] = useState(5);
  const [seed, setSeed] = useState(7);
  const [advanced, setAdvanced] = useState(false);
  const [info, setInfo] = useState(false);
  const [last, setLast] = useState<SniffResponse | null>(null);
  const run = useRun((signal, b: { sample: string; sniffs: number; seed: number }) => api.sniff(b, { signal }));
  const seedError = validateSeed(seed);

  useEffect(() => { const q = new URLSearchParams(window.location.search).get("sample"); if (q) setSample(q); }, []);

  const go = async () => {
    if (seedError) return;
    const r = await run.run({ sample, sniffs, seed });
    if (r) { setLast(r); toast.push({ kind: "success", title: `Sniff complete: ${r.enose.rejected ? "abstained" : r.enose.prediction}` }); }
  };
  const chosen = samples.data?.samples.find((s) => s.name === sample);
  const v = last?.enose;

  return (
    <>
      <PageHeader eyebrow="Experiment · 01" title="Sniff Lab" description="Pick a smell, run a simulated sniff, and read the result two ways: what the electronic nose concludes from eight sensor channels, and what the molecular model says about the aroma compounds." />
      <div className="grid gap-x-12 gap-y-10 lg:grid-cols-12">
        <aside className="space-y-7 lg:col-span-4 lg:sticky lg:top-20 lg:self-start">
          <Section title="1 · Sample">
            {samples.error ? <ErrorState error={samples.error} onRetry={samples.reload} /> : !samples.data ? <SkeletonBlock lines={6} /> : (
              <div role="radiogroup" aria-label="Sample" className="divide-y divide-rule border-y border-rule">
                {samples.data.samples.map((s) => {
                  const on = s.name === sample;
                  return (
                    <button key={s.name} type="button" role="radio" aria-checked={on} data-testid={`sample-${s.name.toLowerCase().replace(/\s+/g, "-")}`} onClick={() => setSample(s.name)}
                      className={cn("relative block w-full px-3 py-2.5 text-left transition-colors", on ? "bg-surface2" : "hover:bg-surface2/60")}>
                      {on && <span aria-hidden="true" className="absolute inset-y-2 left-0 w-[2.5px] rounded-full bg-accent" />}
                      <span className="flex items-baseline justify-between"><span className={cn("font-medium", on && "text-accent")}>{s.name}</span><span className="eyebrow">{s.n_components} molecules</span></span>
                      {on && <span className="mt-1.5 block text-[12.5px] leading-relaxed text-ink2">{s.components.map((c) => `${c.name} ${pct(c.weight, 0)}`).join(" · ")}</span>}
                    </button>
                  );
                })}
              </div>
            )}
          </Section>
          <Section title="2 · Measurement">
            <Field label="Averaged sniffs" hint="Readings averaged per observation; more sniffs reduce measurement noise.">
              <Segmented label="Averaged sniffs" options={SNIFF_OPTIONS} value={sniffs} onChange={setSniffs} />
            </Field>
            <button type="button" className="mt-4 inline-flex items-center gap-1.5 text-[13px] text-ink2 hover:text-ink" aria-expanded={advanced} onClick={() => setAdvanced((a) => !a)}>
              <Icon name="chevronRight" size={13} className={cn("transition-transform", advanced && "rotate-90")} />Advanced controls
            </button>
            {advanced && (
              <div className="rise mt-3">
                <Field label="Random seed" htmlFor="seed" error={seedError} hint="Same seed + same settings reproduce the same simulated readings.">
                  <Input id="seed" type="number" min={0} max={1000000} value={seed} onChange={(e) => setSeed(Number(e.target.value))} className="max-w-[10rem]" mono />
                </Field>
              </div>
            )}
          </Section>
          <div className="space-y-3">
            <Button variant="primary" icon="play" className="w-full" loading={run.loading} disabled={!!seedError || !samples.data} onClick={go} data-testid="run-sniff">Run sniff</Button>
            <SimulationNotice />
          </div>
        </aside>

        <div className="min-w-0 space-y-10 lg:col-span-8">
          {run.error && <ErrorState error={run.error} onRetry={go} title="The sniff could not be completed" />}
          {!last && !run.loading && !run.error && (
            <>
              <Section title="Sensor response" aside="idle">
                <ChannelBars values={Array(8).fill(0) as number[]} animateKey="idle" />
              </Section>
              <EmptyState title={`Ready to sniff ${chosen?.name ?? "a sample"}`} icon="flask">
                Running the sniff simulates eight sensor channels for the selected recipe, classifies them with the electronic-nose model (or abstains), and asks the molecular model for the odor descriptors of the recipe&rsquo;s aroma compounds.
              </EmptyState>
            </>
          )}
          {run.loading && !last && <SkeletonBlock lines={8} />}
          {last && v && (
            <div className={cn("space-y-10 transition-opacity", run.loading && "opacity-60")} data-testid="sniff-result">
              <p className="text-[13px] text-ink2"><span className="font-medium text-ink">{last.sample}</span> · {last.sniffs} sniff{last.sniffs > 1 ? "s" : ""} averaged · seed {last.seed} · humidity reading {fmt(last.sensor.humidity_measured, 1)} %RH · <span className="text-citrus-ink">simulated</span></p>
              <Section title="Sensor response" aside="8 simulated channels">
                <ChannelBars values={last.sensor.channels.map((c) => c.value)} saturated={last.sensor.channels.map((c) => !!c.saturated)} roles={last.sensor.channels.map((c) => c.role)} animateKey={`${last.sample}-${last.seed}-${last.sniffs}`} />
                <details className="mt-3 text-[12.5px] text-ink2"><summary className="cursor-pointer hover:text-ink">Channel roles (assumed selectivities)</summary>
                  <ul className="mt-2 grid gap-x-8 gap-y-1 sm:grid-cols-2">{last.sensor.channels.map((c) => <li key={c.id}><span className="mono text-ink">{c.id}</span> {c.role}</li>)}</ul>
                </details>
              </Section>

              <Section title="Electronic-nose verdict" aside={<button type="button" onClick={() => setInfo(true)} className="inline-flex items-center gap-1 underline-offset-2 hover:text-ink hover:underline"><Icon name="info" size={13} />what do these scores mean?</button>}>
                <div className="grid gap-x-10 gap-y-6 sm:grid-cols-2">
                  <div>
                    <p className="eyebrow">Predicted category</p>
                    <p data-testid="enose-prediction" className={cn("display mt-1 text-[34px] font-medium leading-tight", v.rejected && "text-citrus-ink")}>{v.prediction}</p>
                    {v.rejected && <p className="mt-1 text-[13px] text-ink2">Abstained. The forced choice would have been <b>{v.forced_choice}</b>.</p>}
                    <div className="mt-5 grid grid-cols-3 gap-4">
                      <Stat label="Confidence" value={fmt(v.confidence_score, 2)} sub={`τ ≥ ${fmt(v.thresholds.tau_conf, 2)}`} />
                      <Stat label="Novelty" value={fmt(v.novelty_score, 1)} sub={`τ ≤ ${fmt(v.thresholds.tau_nov, 1)}`} />
                      <Stat label="Decision" value={<Chip tone={v.rejected ? "citrus" : "accent"}>{v.rejected ? "rejected" : "accepted"}</Chip>} />
                    </div>
                  </div>
                  <div><p className="eyebrow mb-2">Class scores</p><HBarList ariaLabel="E-nose class scores" items={v.class_scores.map((c) => ({ label: c.label, value: c.score }))} labelWidth="6.5rem" format={(x) => fmt(x, 2)} /></div>
                </div>
              </Section>

              <Section title="Molecular interpretation" aside="separate model: odor descriptors of the recipe's compounds">
                <div className="grid gap-x-10 gap-y-8 xl:grid-cols-2">
                  <div><p className="mb-2 font-medium">Weighted mixture profile</p><DescriptorBars items={last.molecular.top} kind={last.molecular.value_kind} ariaLabel="Mixture odor descriptors" limit={10} /></div>
                  <div>
                    <p className="mb-2 font-medium">Individual molecules</p>
                    <ul className="divide-y divide-rule text-[13.5px]">
                      {last.molecular.components.map((c) => (
                        <li key={c.smiles} className="py-2.5">
                          <div className="flex items-baseline justify-between gap-3"><span className="font-medium">{c.name}</span><span className="num font-mono text-[12.5px] text-ink2">{pct(c.weight, 0)}</span></div>
                          <p className="mono truncate text-[12px] text-ink3" title={c.smiles}>{c.smiles}</p>
                          <p className="mt-1 flex flex-wrap gap-1">{c.top.slice(0, 4).map((t) => <Chip key={t.label}>{t.label} {fmt(t.value, 2)}</Chip>)}</p>
                        </li>
                      ))}
                    </ul>
                  </div>
                </div>
                <div className="mt-5 space-y-1.5"><Caveat>{last.molecular.caveat}</Caveat><Caveat>{last.molecular.separation_note}</Caveat><Caveat>{last.molecular.calibration_note}</Caveat></div>
              </Section>
            </div>
          )}
        </div>
      </div>
      <Dialog open={info} onClose={() => setInfo(false)} title="Reading the e-nose scores">
        <div className="space-y-3 text-sm leading-relaxed text-ink2">
          <p><b className="text-ink">Confidence score</b> is the classifier&rsquo;s largest class probability. It is a model score, not a calibrated probability.</p>
          <p><b className="text-ink">Novelty score</b> is a Mahalanobis distance to the nearest known smell class in sensor space. Large values mean the reading looks unlike the training data.</p>
          <p><b className="text-ink">Abstention</b> happens when confidence is below τ<sub>conf</sub> or novelty is above τ<sub>nov</sub>. Both thresholds come from validation data with a {last ? pct(last.enose.thresholds.target_frr_on_validation, 0) : "5%"} false-rejection budget. In held-out simulated tests this rule catches only a minority of unknown inputs — see Research → Electronic nose.</p>
          <p>Everything on this page is simulated; none of it describes a physical sensor.</p>
        </div>
      </Dialog>
    </>
  );
}
