"use client";
import { forwardRef, useId, type ButtonHTMLAttributes, type InputHTMLAttributes, type ReactNode, type SelectHTMLAttributes, type TextareaHTMLAttributes } from "react";
import { cn } from "@/lib/formatting";
import { Icon, type IconKey } from "./Icon";

const fieldBase = "w-full rounded-md border border-rule2 bg-surface px-3 text-ink placeholder:text-ink3 transition-colors focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/25 disabled:opacity-50";

export interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: "primary" | "secondary" | "ghost"; size?: "sm" | "md"; loading?: boolean; icon?: IconKey;
}
export const Button = forwardRef<HTMLButtonElement, ButtonProps>(function Button(
  { variant = "secondary", size = "md", loading, icon, className, children, disabled, type = "button", ...rest }, ref) {
  const v = {
    primary: "bg-accent-solid text-on-accent hover:brightness-110 border border-transparent",
    secondary: "border border-rule2 bg-surface text-ink hover:bg-surface2",
    ghost: "border border-transparent text-ink2 hover:bg-surface2 hover:text-ink",
  }[variant];
  return (
    <button ref={ref} type={type} disabled={disabled || loading} aria-busy={loading || undefined}
      className={cn("inline-flex items-center justify-center gap-2 rounded-md font-medium transition active:translate-y-px disabled:cursor-not-allowed disabled:opacity-50",
        size === "sm" ? "h-8 px-3 text-[13px]" : "h-10 px-4 text-sm", v, className)} {...rest}>
      {loading ? <span className="h-3.5 w-3.5 animate-spin rounded-full border-2 border-current border-r-transparent" aria-hidden="true" /> : icon ? <Icon name={icon} size={size === "sm" ? 14 : 16} /> : null}
      {children}
    </button>
  );
});

export function Field({ label, hint, error, htmlFor, children, className }: { label: ReactNode; hint?: ReactNode; error?: string | null; htmlFor?: string; children: ReactNode; className?: string }) {
  return (
    <div className={cn("space-y-1.5", className)}>
      <label htmlFor={htmlFor} className="block text-[13px] font-medium text-ink">{label}</label>
      {children}
      {error ? <p role="alert" className="text-[13px] text-err-ink">{error}</p> : hint ? <p className="text-[13px] text-ink2">{hint}</p> : null}
    </div>
  );
}

export const Input = forwardRef<HTMLInputElement, InputHTMLAttributes<HTMLInputElement> & { mono?: boolean }>(function Input({ className, mono, ...p }, ref) {
  return <input ref={ref} className={cn(fieldBase, "h-10", mono && "font-mono text-[13.5px]", className)} {...p} />;
});

export const Textarea = forwardRef<HTMLTextAreaElement, TextareaHTMLAttributes<HTMLTextAreaElement> & { mono?: boolean }>(function Textarea({ className, mono, ...p }, ref) {
  return <textarea ref={ref} className={cn(fieldBase, "py-2.5", mono && "font-mono text-[13.5px]", className)} {...p} />;
});

export function Select({ className, children, ...p }: SelectHTMLAttributes<HTMLSelectElement>) {
  return <select className={cn(fieldBase, "h-10 pr-8", className)} {...p}>{children}</select>;
}

export function Slider({ label, value, min, max, step = 1, onChange, format, id }: { label: string; value: number; min: number; max: number; step?: number; onChange: (v: number) => void; format?: (v: number) => string; id?: string }) {
  const auto = useId();
  const sid = id ?? auto;
  return (
    <div className="space-y-1">
      <div className="flex items-baseline justify-between"><label htmlFor={sid} className="text-[13px] font-medium">{label}</label><output htmlFor={sid} className="num font-mono text-[13px] text-ink2">{format ? format(value) : value}</output></div>
      <input id={sid} type="range" className="w-full" min={min} max={max} step={step} value={value} onChange={(e) => onChange(Number(e.target.value))} />
    </div>
  );
}

export function Segmented<T extends string | number>({ label, options, value, onChange, className }: { label: string; options: Array<{ value: T; label: string }>; value: T; onChange: (v: T) => void; className?: string }) {
  return (
    <div role="radiogroup" aria-label={label} className={cn("inline-flex overflow-hidden rounded-md border border-rule2 bg-surface", className)}>
      {options.map((o, i) => {
        const on = o.value === value;
        return (
          <button key={String(o.value)} type="button" role="radio" aria-checked={on} onClick={() => onChange(o.value)}
            className={cn("h-9 px-3.5 text-[13px] font-medium transition-colors", i > 0 && "border-l border-rule2", on ? "bg-accent-solid text-on-accent" : "text-ink2 hover:bg-surface2 hover:text-ink")}>
            {o.label}
          </button>
        );
      })}
    </div>
  );
}

export function Checkbox({ checked, onChange, children, id }: { checked: boolean; onChange: (v: boolean) => void; children: ReactNode; id?: string }) {
  const auto = useId();
  return (
    <label htmlFor={id ?? auto} className="inline-flex cursor-pointer items-center gap-2 text-sm">
      <input id={id ?? auto} type="checkbox" className="h-4 w-4" checked={checked} onChange={(e) => onChange(e.target.checked)} />
      <span>{children}</span>
    </label>
  );
}

export function Chip({ children, tone = "plain", className }: { children: ReactNode; tone?: "plain" | "accent" | "citrus"; className?: string }) {
  return (
    <span className={cn("inline-flex items-center rounded-sm border px-1.5 py-0.5 text-[12px] leading-4",
      tone === "accent" ? "border-accent/40 bg-accent-soft text-accent" : tone === "citrus" ? "border-citrus/50 bg-warn-bg text-citrus-ink" : "border-rule2 text-ink2", className)}>
      {children}
    </span>
  );
}

import Link from "next/link";
export function LinkButton({ href, children, variant = "secondary", className, icon }: { href: string; children: ReactNode; variant?: "primary" | "secondary" | "ghost"; className?: string; icon?: IconKey }) {
  const v = {
    primary: "bg-accent-solid text-on-accent hover:brightness-110 border border-transparent",
    secondary: "border border-rule2 bg-surface text-ink hover:bg-surface2",
    ghost: "border border-transparent text-ink2 hover:bg-surface2 hover:text-ink",
  }[variant];
  return <Link href={href} className={cn("inline-flex h-10 items-center justify-center gap-2 rounded-md px-4 text-sm font-medium transition", v, className)}>{icon && <Icon name={icon} size={16} />}{children}</Link>;
}
