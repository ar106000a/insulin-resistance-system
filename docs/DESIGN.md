# UI design system

## Brief

- **Subject:** self-screening for insulin resistance, the silent stage before type-2 diabetes.
- **Audience:** ordinary adults, often not technical, who are worried about diabetes in the
  family; a few health administrators.
- **Primary job:** enter four numbers, understand where you stand, and know what to do next.

The most characteristic object in this world is the **lab report**: every value printed beside
its reference range (fasting glucose: normal below 100, pre-diabetes 100–125, diabetes
126+). People already know how to read it. The design borrows that vernacular instead of the
generic "health app" look.

## Tokens

The visual language is warm and editorial, in the spirit of Claude's own interface: ivory and
charcoal grounds, a terracotta accent, a serif for headings and key numbers, and a clean sans
for everything else. Every colour has a light and a dark value (`src/styles.css`); the theme
follows the device unless the user picks one with the switch in the top bar, and the choice is
saved per browser (`public/theme-init.js` applies it before first paint).

| Token | Light | Dark | Use |
|---|---|---|---|
| `--bg` | `#FAF9F5` | `#262624` | page |
| `--surface` | `#FFFFFF` | `#30302E` | cards |
| `--ink` | `#141413` | `#FAF9F5` | text |
| `--muted` | `#73726C` | `#A3A199` | secondary text |
| `--line` | `#E8E6DC` | `#3E3D3A` | borders |
| `--accent` | `#C96442` | `#D97757` | actions, focus, highlights |
| `--low` / `--medium` / `--high` | `#4F8A6B` / `#C8902E` / `#B5443B` | `#6FB08A` / `#E0AA4C` / `#E0675C` | risk bands only |

**Type:** Source Serif 4 for headings, verdicts and readings; Inter for interface text. Both are
self-hosted. **Radius:** 8px on controls, 12px on inner panels, 18px on cards; pills for tabs
and navigation. **Charts** read concrete colours from `useChartColors()` so they switch with the theme.

**Landing page** (`/` when signed out): hero with an interactive glucose range card, a three-step
how-it-works, feature cards that reuse the real components, an honest model-accuracy section fed
by `/api/model-info`, and an FAQ.

## Layout

Left-aligned, single reading column (max 72ch for prose) inside a 1120px frame.

```
IR Detect   Overview  Check my risk  Habits  History  Alerts 2         Demo Patient  Log out
──────────────────────────────────────────────────────────────────────────────────────────
Risk went from Low to Medium on 16 Oct. Book a fasting insulin or HbA1c test.     Dismiss

Medium risk                                                         43 of 100
Checked 14 Nov 2026
├──────── low ────────┼──────── medium ────────┼──────── high ────────┤
      ·   ·             ·        ▲                       ·
Up 30 points since your first check in June.

Fasting glucose   121 mg/dL   ├ normal ┼ pre-diabetes ▲ ┼ diabetes ┤
BMI                28.7       ├ healthy ┼ overweight ▲ ┼ obese ┤

What to do next                    Risk over time
1  Cut added sugar ...             [line chart]
2  ...
```

## Principles

1. **Every number sits on its reference range.** The range strip is the one bold element, and
   it appears for the verdict, glucose and BMI. Everything around it stays quiet.
2. **Plain words, named for the person.** "Check my risk", not "New Assessment". No
   requirement codes (UC-01) in the interface.
3. **Colour means risk.** Green, amber and brick appear only where they encode a risk band.
   Actions are indigo.
4. **Structure is information.** Recommendations are numbered because they are a priority
   order. Nothing else is numbered. No all-caps labels, no emoji icons, no dot-joined
   meta strings.
5. **Motion only answers actions** (expanding a history row, confirming a save), and is
   switched off under `prefers-reduced-motion`.

## Review against generic defaults

| First instinct | Why it's a default | Revised to |
|---|---|---|
| Keep teal medical palette | Every health template uses teal | Indigo ink on cool ground; colour reserved for risk |
| Stat tiles: big number, small caps label | The stock dashboard treatment | One verdict line plus the range strip |
| Everything in identical shadowed cards | The SaaS-card kit | White report surfaces divided by rules; no shadows |
| Emoji icons on headings and buttons | Templated and inconsistent across platforms | Text only |
| Inter or system UI font | The default choice for any project | Public Sans, chosen for its public-health origin |
