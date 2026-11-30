# Frontend design system

**Intent:** calm, precise research software — an instrument, not a landing page.

## Principles
* Open layouts: thin rules, typography and spacing organise content; panels are used only where a surface carries meaning (notices, tables, canvases). No card walls.
* Asymmetric 12-column grid (`7:5`, `5:7`, `4:8`, full-width tables). Content width up to 1480 px. Left rail (232 px) on desktop; drawer below 1024 px.
* No purple/blue gradients, glow, glassmorphism, particles or decorative illustration. Every visual encodes data (odor map, channel bars, heatmaps, composition bar, atom–bond graph).

## Tokens (`frontend/app/globals.css`)
| Token | Day | Night |
|---|---|---|
| `--bg` / `--surface` / `--surface-2` | `#f7f7f2` / `#ffffff` / `#f0f0e8` | `#151917` / `#1c231f` / `#242d27` |
| `--ink` / `--ink-2` | `#202522` / `#5a635c` | `#f0f2ec` / `#a6b0a7` |
| `--rule` | `#e5e7df` | `#2a332e` |
| `--accent` (forest → sage) | `#315b49` | `#93c4aa` |
| chart series `--c1…c6` | forest, citrus `#d5a34d`, slate, coral, sage, olive | lightened equivalents |

Secondary text is `#5a635c` rather than the suggested `#737b75` because the latter measured below 4.5 : 1 on the ivory background. Dark mode is a separately tuned palette (accent moves to a lighter sage; warnings and notices have their own surfaces), not an inversion.

## Typography
System stacks only (no external font service): sans `Segoe UI Variable / Segoe UI / Inter / system-ui`, serif `Iowan Old Style / Palatino Linotype / Georgia` for page titles and the e-nose verdict word, mono `Cascadia Mono / SF Mono / Consolas` for SMILES, sensor values and technical metadata. Tabular numerals for all numbers. Titles top out at 34 px inside tools (52 px on the Home hero only).

## Theme system
Light is the default for new visitors, including when the OS prefers dark. Preference ∈ {light, system, dark} is stored in `localStorage` (`asl-theme`). An inline script in `<head>` applies it before first paint (no flash); `ThemeProvider` never touches the DOM until it has read the stored value (a bug caught by the browser tests). Charts use CSS variables; the canvas scatter redraws on theme change.

## Motion
CSS transitions only, purposeful: channel bars grow from zero when a sniff completes; bars/charts ease on data change; toasts and results fade/rise 4 px. `prefers-reduced-motion` collapses all durations. No infinite animations apart from the busy indicator in a loading button.

## Accessibility
Skip link; landmark roles; `aria-current` on navigation; labelled form controls with `role="alert"` errors; tab lists with arrow-key navigation; native `<dialog>` for modals (focus trap, Esc); sortable tables expose `aria-sort`; charts have text alternatives, tooltips and tables (heatmaps are real `<table>`s); the odor-map canvas has a keyboard-accessible alternative (cluster buttons and SMILES search).

## Deliberate deviations from the brief
* **Recharts, Lucide, Framer Motion, Radix UI and React Hook Form are not used.** None could be installed or tested offline in the authoring sandbox, and untested library code across a dozen charts is a worse risk than small, tested in-house components. Charts are custom SVG/canvas, icons are an inline set, dialogs/tabs are hand-built to ARIA patterns, forms use controlled inputs validated with **zod**. Swapping any of them in later is a local change.
* **No `package-lock.json`** is committed: generating one needs the npm registry. `setup.*` runs `npm install` (and `npm ci` once a lockfile exists).
