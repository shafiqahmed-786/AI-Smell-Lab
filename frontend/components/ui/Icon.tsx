import type { ReactNode } from "react";

export type IconKey =
  | "home" | "flask" | "molecule" | "table" | "sliders" | "search" | "scatter" | "wave" | "bars" | "chip" | "info"
  | "sun" | "moon" | "monitor" | "menu" | "x" | "chevronRight" | "chevronDown" | "download" | "upload" | "play" | "check"
  | "alert" | "copy" | "plus" | "trash" | "refresh" | "file";

const P: Record<IconKey, ReactNode> = {
  home: <path d="M3 11.5 12 4l9 7.5V20a1 1 0 0 1-1 1h-5v-6H9v6H4a1 1 0 0 1-1-1z" />,
  flask: <><path d="M9.5 3h5M10.5 3v6L4.8 18.6A1.6 1.6 0 0 0 6.2 21h11.6a1.6 1.6 0 0 0 1.4-2.4L13.5 9V3" /><path d="M7.6 15h8.8" /></>,
  molecule: <><polygon points="12,3 19.5,7.5 19.5,16.5 12,21 4.5,16.5 4.5,7.5" /><circle cx="12" cy="12" r="2.2" /></>,
  table: <><rect x="3.5" y="4.5" width="17" height="15" rx="1.5" /><path d="M3.5 9.5h17M9 9.5v10" /></>,
  sliders: <><path d="M4 7h9M17 7h3M4 17h3M11 17h9" /><circle cx="15" cy="7" r="2" /><circle cx="9" cy="17" r="2" /></>,
  search: <><circle cx="10.5" cy="10.5" r="6.5" /><path d="m15.5 15.5 5 5" /></>,
  scatter: <><circle cx="7" cy="16" r="1.6" /><circle cx="11" cy="9" r="1.6" /><circle cx="16.5" cy="14" r="1.6" /><circle cx="18" cy="6.5" r="1.6" /><path d="M3.5 3.5v17h17" /></>,
  wave: <path d="M2.5 12h3.5l2-6 3.5 12 3-9 2 3h5" />,
  bars: <><path d="M5 20V11M12 20V5M19 20v-6" /><path d="M3 20.5h18" /></>,
  chip: <><rect x="6.5" y="6.5" width="11" height="11" rx="1.5" /><path d="M9.5 3v3.5M14.5 3v3.5M9.5 17.5V21M14.5 17.5V21M3 9.5h3.5M3 14.5h3.5M17.5 9.5H21M17.5 14.5H21" /></>,
  info: <><circle cx="12" cy="12" r="9" /><path d="M12 11v5.5M12 7.8v.1" /></>,
  sun: <><circle cx="12" cy="12" r="4" /><path d="M12 2.5v2.2M12 19.3v2.2M2.5 12h2.2M19.3 12h2.2M5.3 5.3l1.6 1.6M17.1 17.1l1.6 1.6M5.3 18.7l1.6-1.6M17.1 6.9l1.6-1.6" /></>,
  moon: <path d="M20.5 13.2A8.5 8.5 0 1 1 10.8 3.5a6.8 6.8 0 0 0 9.7 9.7z" />,
  monitor: <><rect x="3" y="4.5" width="18" height="12" rx="1.8" /><path d="M8.5 20.5h7M12 16.5v4" /></>,
  menu: <path d="M4 7h16M4 12h16M4 17h16" />,
  x: <path d="m6 6 12 12M18 6 6 18" />,
  chevronRight: <path d="m9 5 7 7-7 7" />,
  chevronDown: <path d="m5 9 7 7 7-7" />,
  download: <path d="M12 4v11M7 11l5 5 5-5M5 20h14" />,
  upload: <path d="M12 16V5M7 9l5-5 5 5M5 20h14" />,
  play: <path d="M7 4.5v15l12-7.5z" />,
  check: <path d="m5 12.5 4.5 4.5L19 7.5" />,
  alert: <><path d="M12 3.5 2.8 19.5h18.4z" /><path d="M12 10v4.5M12 17.2v.1" /></>,
  copy: <><rect x="8.5" y="8.5" width="12" height="12" rx="1.8" /><path d="M15.5 8.5v-3a1.5 1.5 0 0 0-1.5-1.5H5.5A1.5 1.5 0 0 0 4 5.5V14a1.5 1.5 0 0 0 1.5 1.5h3" /></>,
  plus: <path d="M12 5v14M5 12h14" />,
  trash: <path d="M4.5 7h15M9.5 7V4.5h5V7M6.5 7l.8 12.5h9.4L17.5 7M10 11v5M14 11v5" />,
  refresh: <path d="M20 11A8 8 0 0 0 5.6 6.6M4 4v4.5h4.5M4 13a8 8 0 0 0 14.4 4.4M20 20v-4.5h-4.5" />,
  file: <><path d="M6 3.5h8l4.5 4.5v12.5H6z" /><path d="M14 3.5V8h4.5" /></>,
};

export function Icon({ name, size = 18, className }: { name: IconKey; size?: number; className?: string }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.6} strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" className={className}>
      {P[name]}
    </svg>
  );
}

export function LogoMark({ size = 26 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 32 32" fill="none" aria-hidden="true">
      <polygon points="16,3 27.3,9.5 27.3,22.5 16,29 4.7,22.5 4.7,9.5" stroke="var(--accent)" strokeWidth="1.8" />
      <circle cx="16" cy="16" r="3.2" fill="var(--accent)" />
      <circle cx="16" cy="3.5" r="1.7" fill="var(--citrus)" />
      <circle cx="26.8" cy="22.2" r="1.7" fill="var(--sage)" />
      <path d="M16 12.8V5M18.7 17.6l6.6 3.8" stroke="var(--accent)" strokeWidth="1.4" />
    </svg>
  );
}
