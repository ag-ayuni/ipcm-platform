# IPCM — Design system

All visual decisions live in **`frontend/src/styles/app.css`** as CSS custom properties (tokens). Components use tokens only, so a change in one place applies everywhere, in both themes.

## Typography

One typeface: **Figtree** (variable, self-hosted — no external font requests). One scale, eight steps:

| Token | Size | Used for |
|---|---|---|
| `--t-2xs` | 11 px | badges on icons, menu section headings, chart ticks on phones |
| `--t-xs` | 12 px | field labels, table headers, pills, captions, field messages |
| `--t-sm` | 13 px | table cells, secondary text, hints, chart tooltips and legends |
| `--t-base` | 14 px | body text, inputs, buttons, navigation, tabs, banners |
| `--t-md` | 15 px | card and section titles, emphasised values |
| `--t-lg` | 17 px | page headline (h2); dialog title on phones |
| `--t-xl` | 20 px | page title in the top bar (h1), dialog titles, report counters |
| `--t-2xl` | 24 px | KPI values |

Weights: 400 body · 500 navigation · 600 labels, buttons, table emphasis · 700 titles and values · 800 page titles and KPIs.
On phones inputs use 16 px so iOS does not zoom while typing.

## Hierarchy on every page

1. **Top bar** — breadcrumb (13 px) and page title `h1` (20 px).
2. **Page headline** — `.pagehead h2` (17 px), a one-sentence answer, with page actions on the right.
3. **Lead** — `.lead` (14 px, muted) when the page needs an explanation.
4. **KPI tiles** — `Stat` (24 px value, 13 px label, optional icon and meter).
5. **Cards / form sections** — `Card` and `FormSection` titles (15 px).
6. **Tables** — 12 px uppercase headers, 13 px cells, numbers centred.

## Controls

| Token | Value | |
|---|---|---|
| `--h-md` | 40 px | buttons, inputs, selects, icon buttons |
| `--h-sm` | 32 px | small buttons, pager controls, inline icon buttons |
| `--r-sm` / `--r-md` / `--r-lg` / `--r-xl` | 8 / 12 / 16 / 20 px | chips & small buttons / controls, tiles, banners / cards / dialogs |
| `--s-1` … `--s-8` | 4 · 8 · 12 · 16 · 20 · 24 · 32 px | spacing |
| `--icon-sm` … `--icon-lg` | 14 · 16 · 18 · 20 px | icons in small buttons · buttons · titles and navigation · dialog headers |

Spacing utilities (`.mt-1…4`, `.mb-2…4`, `.m-0`, `.w-auto`, `.grow`, `.ta-c`, …) replace inline styles.

## Themes

`[data-theme="horizon"]` (blue) and `[data-theme="desert"]` (teal & sand) define the same colour tokens (`--bg`, `--card`, `--ink`, `--mut`, `--brand`, `--ok`, `--warn`, `--bad`, chart colours `--c1…c4`, shadows). Sizes, spacing and typography are shared by both.

## Rules for new screens

- Use `Card`, `FormSection`, `Field`, `Stat`, `DataTable`, `Pill`, `ErrorSummary` from `components/ui.jsx` — not ad-hoc markup.
- No `font-size`, colour or radius literals in JSX; add a token or a utility class instead.
- Numbers in tables use `num: true` (centred, tabular figures).
- Respect `prefers-reduced-motion` (already global).
