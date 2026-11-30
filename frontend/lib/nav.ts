export interface NavItem { href: string; label: string; short: string; icon: IconName; group: "Overview" | "Experiments" | "Research" }
export type IconName = "home" | "flask" | "molecule" | "table" | "sliders" | "search" | "scatter" | "wave" | "bars" | "chip" | "info";

export const NAV: NavItem[] = [
  { href: "/", label: "Home", short: "Overview", icon: "home", group: "Overview" },
  { href: "/sniff", label: "Sniff Lab", short: "Sniff Lab", icon: "flask", group: "Experiments" },
  { href: "/molecules", label: "Molecule Explorer", short: "Molecules", icon: "molecule", group: "Experiments" },
  { href: "/batch", label: "Batch Analyzer", short: "Batch", icon: "table", group: "Experiments" },
  { href: "/mixtures", label: "Mixture Lab", short: "Mixtures", icon: "sliders", group: "Experiments" },
  { href: "/similarity", label: "Molecular Similarity", short: "Similarity", icon: "search", group: "Experiments" },
  { href: "/odor-map", label: "Odor Map", short: "Odor Map", icon: "scatter", group: "Experiments" },
  { href: "/electronic-nose", label: "Electronic Nose", short: "E-nose", icon: "wave", group: "Experiments" },
  { href: "/research", label: "Research Dashboard", short: "Research", icon: "bars", group: "Research" },
  { href: "/hardware", label: "Hardware Lab", short: "Hardware", icon: "chip", group: "Research" },
  { href: "/about", label: "About & Limitations", short: "About", icon: "info", group: "Research" },
];

export const GROUPS: NavItem["group"][] = ["Overview", "Experiments", "Research"];
export const titleFor = (path: string): string => NAV.find((n) => n.href === path)?.label ?? "AI Smell Lab";
