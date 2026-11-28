# UI/UX Design System

Authoritative tokens: [tokens.json](file:///d:/NailScan-AI/packages/design-tokens/tokens.json) and [globals.css](file:///d:/NailScan-AI/apps/web/src/styles/globals.css).

## Color Palette
| Token | Light Theme | Dark Theme | Usage |
|---|---|---|---|
| `--bg-primary` | `#F7F9FC` | `#0B1110` | Application canvas |
| `--surface` | `#FFFFFF` | `#111B19` | Primary cards, navbar, footer |
| `--surface-elevated` | `#FFFFFF` | `#172320` | Modals, elevated controls |
| `--text-primary` | `#14211F` | `#F1F5F4` | Headings, primary copy |
| `--text-secondary` | `#64748B` | `#A0B3AE` | Supporting text, captions |
| `--accent` | `#0F766E` | `#5EEAD4` | Primary CTAs, active tabs, confidence bars |
| `--accent-soft` | `#E6F5F2` | `#132E2A` | Icon containers, subtle active backgrounds |
| `--border` | `#E2E8F0` | `#283934` | Hairline borders, table dividers |
| `--success` | `#15803D` | `#22C55E` | Technical quality pass / system ready (never "confirmed diagnosis") |
| `--warning` | `#B45309` | `#F59E0B` | Research disclosures, uncertain predictions |
| `--error` | `#B91C1C` | `#EF4444` | Validation failures, destructive actions |

## Typography & Accessibility
- **Font:** Inter (`next/font/google`) with `tabular-nums` for all probabilities, latencies, and research metrics.
- **Spacing:** 8-point grid (`p-4`, `p-6`, `gap-4`, `gap-6`, `py-16`).
- **Accessibility:** Skip-to-content link, `2px` accent `:focus-visible` outlines, semantic landmarks (`header`, `nav`, `main`, `footer`), `role="alert"` / `role="note"` announcements, and `prefers-reduced-motion` media query.
