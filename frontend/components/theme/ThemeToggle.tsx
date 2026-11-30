"use client";
import { cn } from "@/lib/formatting";
import { useTheme, type ThemePreference } from "@/providers/ThemeProvider";
import { Icon, type IconKey } from "@/components/ui/Icon";

const OPTS: Array<{ v: ThemePreference; icon: IconKey; label: string }> = [
  { v: "light", icon: "sun", label: "Day theme" },
  { v: "system", icon: "monitor", label: "Follow system theme" },
  { v: "dark", icon: "moon", label: "Night theme" },
];

export function ThemeToggle() {
  const { preference, setPreference } = useTheme();
  return (
    <div role="group" aria-label="Colour theme" className="inline-flex overflow-hidden rounded-md border border-rule2 bg-surface" data-testid="theme-toggle">
      {OPTS.map((o, i) => (
        <button key={o.v} type="button" aria-pressed={preference === o.v} aria-label={o.label} title={o.label} data-testid={`theme-${o.v}`} onClick={() => setPreference(o.v)}
          className={cn("grid h-8 w-8 place-items-center transition-colors", i > 0 && "border-l border-rule2", preference === o.v ? "bg-accent-solid text-on-accent" : "text-ink2 hover:bg-surface2 hover:text-ink")}>
          <Icon name={o.icon} size={15} />
        </button>
      ))}
    </div>
  );
}
