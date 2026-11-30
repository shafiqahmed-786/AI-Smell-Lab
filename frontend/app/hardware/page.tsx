"use client";
import { useState } from "react";
import { LineSeries } from "@/components/charts/Plots";
import { Button, Chip, Field, Input } from "@/components/ui/controls";
import { ErrorState, Notice, SkeletonBlock } from "@/components/ui/feedback";
import { Icon } from "@/components/ui/Icon";
import { Caveat, DL, PageHeader, Section, Stat } from "@/components/ui/structure";
import { useAsync, useRun } from "@/hooks/useAsync";
import { api } from "@/lib/api";
import { cn } from "@/lib/formatting";
import { useToast } from "@/providers/ToastProvider";

function HeaterDiagram({ temps }: { temps: number[] }) {
  const W = 360, H = 150, x0 = 38, x1 = W - 10, yb = H - 26, yt = 14, lo = 150, hi = 400;
  const y = (t: number) => yb - ((t - lo) / (hi - lo)) * (yb - yt);
  const w = (x1 - x0) / temps.length;
  const d = temps.map((t, i) => `${i === 0 ? "M" : "L"}${x0 + i * w},${y(t)} L${x0 + (i + 1) * w},${y(t)}`).join(" ");
  return (
    <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label="BME688 heater profile: four sequential temperature steps" className="w-full max-w-[420px]" style={{ fontFamily: "var(--font-sans)" }}>
      {[200, 300, 400].map((t) => <g key={t}><line x1={x0} x2={x1} y1={y(t)} y2={y(t)} stroke="var(--rule)" strokeDasharray="3 3" /><text x={x0 - 5} y={y(t) + 3.5} textAnchor="end" fontSize="10" fill="var(--ink-3)" fontFamily="var(--font-mono)">{t}</text></g>)}
      <path d={d} fill="none" stroke="var(--c4)" strokeWidth="2" />
      {temps.map((t, i) => <text key={t} x={x0 + i * w + w / 2} y={yb + 14} textAnchor="middle" fontSize="10.5" fill="var(--ink)">step {i + 1}</text>)}
      <text x={12} y={(yt + yb) / 2} fontSize="10" textAnchor="middle" fill="var(--ink-2)" transform={`rotate(-90 12 ${(yt + yb) / 2})`}>heater °C</text>
    </svg>
  );
}

export default function HardwarePage() {
  const toast = useToast();
  const st = useAsync((signal) => api.hardwareStatus({ signal }), []);
  const [cycles, setCycles] = useState(20);
  const [corrupt, setCorrupt] = useState(9);
  const [fail, setFail] = useState(13);
  const [seed, setSeed] = useState(1);
  const dry = useRun((signal, b: { cycles: number; corrupt_every: number; fail_gas_every: number; seed: number }) => api.dryRun(b, { signal }));
  const h = st.data;
  const cmd = "python -m smell_lab.cli record --port COM5 --sample-id coffee_a01 --label Coffee --cycles 120";
  const copy = async () => { try { await navigator.clipboard.writeText(cmd); toast.push({ title: "Command copied" }); } catch { toast.push({ kind: "error", title: "Could not copy", detail: "Select the command and copy it manually." }); } };
  const rows = dry.data?.rows ?? [];
  const gasSeries = (k: "gas_200c_ohm" | "gas_250c_ohm" | "gas_300c_ohm" | "gas_350c_ohm", color: string, name: string) => ({ name, color, values: rows.map((r) => (r.valid === "1" ? Number(r[k]) / 1000 : null)) });

  return (
    <>
      <PageHeader eyebrow="Research" title="Hardware Lab" description="Acquisition tooling for a BME688 on an ESP32. The tooling is tested against a simulated device only: it has not been validated on physical hardware." />
      <Notice kind="warn" title="No hardware claims">This page never reports a device as connected: it lists serial ports but does not open or probe them. Real-sensor classification stays disabled until the readiness checks below pass.</Notice>
      {st.error ? <div className="mt-8"><ErrorState error={st.error} onRetry={st.reload} /></div> : !h ? <div className="mt-8"><SkeletonBlock lines={8} /></div> : (
        <div className="mt-10 grid gap-x-12 gap-y-12 lg:grid-cols-12">
          <div className="space-y-10 lg:col-span-5">
            <Section title="Connection status">
              <DL items={[["pyserial", h.pyserial.installed ? "installed" : "not installed"], ["Serial ports", h.ports.length ? h.ports.map((p) => p.device).join(", ") : "none detected"],
                ["Device connected", <Chip key="c" tone="citrus">no · not probed</Chip>], ["Hardware validated", <Chip key="v" tone="citrus">no</Chip>], ["Firmware", "v2 — not compiled or run on hardware"]]} />
              <Caveat>{h.connection_note}</Caveat>
            </Section>
            <Section title="Heater profile vs. simulator" aside="two different representations">
              <div className="grid gap-5 sm:grid-cols-[minmax(0,1.3fr)_minmax(0,1fr)]">
                <div><HeaterDiagram temps={h.heater_profile_c} /><p className="mt-1 text-[12.5px] text-ink2"><b className="text-ink">BME688:</b> one sensing element, {h.heater_profile_c.length} heater steps ({h.heater_profile_c.join(" / ")} °C) read one after another.</p></div>
                <div><div className="grid grid-cols-4 gap-1.5" aria-hidden="true">{Array.from({ length: 8 }, (_, i) => <div key={i} className="grid h-9 place-items-center rounded-[3px] border border-rule2 bg-surface2 font-mono text-[11px] text-ink2">ch{i + 1}</div>)}</div>
                  <p className="mt-2 text-[12.5px] text-ink2"><b className="text-ink">Simulator:</b> eight virtual channels. {h.representation_note}</p></div>
              </div>
            </Section>
            <Section title="Acquisition settings">
              <DL items={[["Baud rate", h.acquisition.baud], ["Heater time (firmware default)", `${h.acquisition.heater_ms_firmware_default} ms`], ["Gas plausibility range", `${h.gas_range_ohm[0]?.toLocaleString("en-US")} – ${h.gas_range_ohm[1]?.toLocaleString("en-US")} Ω`], ["Protocol", <span key="p" className="mono text-[11.5px]">{h.acquisition.protocol}</span>]]} />
            </Section>
          </div>

          <div className="space-y-10 lg:col-span-7">
            <Section title="Real-sensor classification" aside={<Chip tone={h.readiness.real_classification_enabled ? "accent" : "citrus"}>{h.readiness.real_classification_enabled ? "enabled" : "DISABLED"}</Chip>}>
              <ul className="space-y-1.5 text-[13.5px]" data-testid="blocking-reasons">{h.readiness.blocking_reasons.map((r) => <li key={r} className="flex gap-2"><Icon name="alert" size={15} className="mt-0.5 shrink-0 text-citrus-ink" />{r}</li>)}</ul>
              <p className="eyebrow mb-1 mt-5">Requirements (all must hold, plus a session-held-out evaluation)</p>
              <DL items={[["Classes with enough data", `≥ ${h.readiness.thresholds.min_classes}, each ≥ ${h.readiness.thresholds.min_valid_cycles_per_class} valid cycles in ≥ ${h.readiness.thresholds.min_sessions_per_class} sessions`], ["Distinct recording days", `≥ ${h.readiness.thresholds.min_distinct_days}`], ["Valid rows", `≥ ${(h.readiness.thresholds.min_valid_fraction * 100).toFixed(0)}%`],
                ["Hardware rows recorded", h.readiness.dataset.hardware_rows], ["Simulated sessions ignored", h.readiness.dataset.simulated_device_sessions_ignored]]} />
            </Section>

            <Section title="Recording">
              <p className="mb-2 text-[13.5px] text-ink2">Recording from a real device runs from the command line, where the serial port is opened deliberately:</p>
              <div className="flex items-stretch gap-2"><code className="mono scroll-x flex-1 whitespace-nowrap rounded-md border border-rule2 bg-surface2 px-3 py-2 text-[12.5px]" data-testid="record-command">{cmd}</code><Button size="sm" icon="copy" onClick={copy}>Copy</Button></div>
              <Caveat>Each session writes a labelled CSV plus a JSON sidecar with firmware, heater profile and fault counters (garbled lines, timeouts, disconnects, sequence gaps).</Caveat>
            </Section>

            <Section title="Dry run with the simulated device" aside="synthetic values · never counts as real data">
              <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
                <Field label="Cycles" htmlFor="dr-c"><Input id="dr-c" type="number" min={5} max={200} value={cycles} onChange={(e) => setCycles(Number(e.target.value))} mono /></Field>
                <Field label="Corrupt every" htmlFor="dr-k" hint="0 = never"><Input id="dr-k" type="number" min={0} max={100} value={corrupt} onChange={(e) => setCorrupt(Number(e.target.value))} mono /></Field>
                <Field label="Gas fail every" htmlFor="dr-f" hint="0 = never"><Input id="dr-f" type="number" min={0} max={100} value={fail} onChange={(e) => setFail(Number(e.target.value))} mono /></Field>
                <Field label="Seed" htmlFor="dr-s"><Input id="dr-s" type="number" min={0} value={seed} onChange={(e) => setSeed(Number(e.target.value))} mono /></Field>
              </div>
              <Button className="mt-4" variant="primary" icon="play" loading={dry.loading} onClick={() => dry.run({ cycles, corrupt_every: corrupt, fail_gas_every: fail, seed })} data-testid="run-dry">Run dry run</Button>
              {dry.error && <div className="mt-4"><ErrorState error={dry.error} /></div>}
              {dry.data && (
                <div className={cn("mt-6 space-y-6", dry.loading && "opacity-60")} data-testid="dry-result">
                  <div className="grid grid-cols-2 gap-5 sm:grid-cols-4 lg:grid-cols-6">
                    {["rows", "valid_rows", "invalid_rows", "garbled_lines", "timeouts", "seq_gaps"].map((k) => <Stat key={k} label={k.replace(/_/g, " ")} value={dry.data?.counters[k] ?? 0} />)}
                  </div>
                  <LineSeries ariaLabel="Simulated gas resistance per heater step" yLabel="gas resistance (kΩ)" series={[gasSeries("gas_200c_ohm", "var(--c1)", "200 °C"), gasSeries("gas_250c_ohm", "var(--c2)", "250 °C"), gasSeries("gas_300c_ohm", "var(--c3)", "300 °C"), gasSeries("gas_350c_ohm", "var(--c4)", "350 °C")]} />
                  <p className="text-[12.5px] text-ink2">Gaps in the lines are invalid readings (failed heater step or out-of-range value); garbled lines failed the CRC and were dropped and counted. {dry.data.note}</p>
                </div>
              )}
            </Section>
          </div>
        </div>
      )}
    </>
  );
}
