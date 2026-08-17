# Design System Master File

> **LOGIC:** When building a specific page, first check `design-system/pages/[page-name].md`.
> If that file exists, its rules **override** this Master file.
> If not, strictly follow the rules below.

> **OVERRIDE NOTICE:** ui-ux-pro-max's `search.py --design-system` ran and produced a generic
> teal/Amatic-SC "Exaggerated Minimalism" system (Job Board/Recruitment category default).
> That output is DISCARDED per this skill's own rule ("a real project design system OVERRIDES
> inferred palettes — inject it, don't infer"). This file is instead seeded VERBATIM from
> `C:\Users\ue\Desktop\JOB seeker OS\Design_language_v2.md`, the project's own locked design
> language ("Pesto" scrapbook system). Do not re-run search.py to regenerate this file.

---

**Project:** Job Seeker OS Scrapbook
**Source of truth:** `Design_language_v2.md` (verbatim)
**Category:** Job Board/Recruitment tool, reskinned to a scrapbook/handmade-paper visual system

---

## Global Rules

### Color Palette — six colors only, no others

| Role | Hex | CSS Variable | Use |
|------|-----|--------------|-----|
| Paper | `#f5f1e8` | `--paper` | cream page background |
| Card | `#fefcf7` | `--card` | raised card/panel surface |
| Ink | `#1a1a1a` | `--ink` | ALL text, ALL borders, ALL hard shadows |
| Pink | `#ff6b9d` | `--pink` | accent, focus ring, error, attention/pending state |
| Yellow | `#ffd93d` | `--yellow` | primary button fill, highlighter, active nav |
| Teal | `#4ecdc4` | `--teal` | success, confirmed/on state |

One accent, one job each: pink = attention/error/pending only. Yellow = primary action only. Teal = confirmed/good only. Never reused across meanings (consistency lock, per Phase 2 art direction).

Dark mode: NOT USED this round (user's explicit call — paper-light everywhere, no dashboard dark variant).

High-contrast mode (if ever needed): ink swaps to `#000`, background to `#fff`; six accents stay.

### Typography — one family everywhere, system monospace, NO webfonts

```
ui-monospace, 'Cascadia Mono', 'Segoe UI Mono', 'SFMono-Regular', 'Courier New', monospace
```

No Google Fonts CDN, no `@import`. This keeps the file fully offline (also drops the original demo's Google Fonts + Pexels network calls, an explicit success criterion). "Display" = same font, bolder + uppercase + letter-spaced, not a different face.

| Role | Size | Weight | Extra |
|---|---|---|---|
| Onboarding heading | 22px | 700 | uppercase, letter-spacing 1 |
| Section heading | 20px | 700 | uppercase, letter-spacing 0.8 |
| App title / big label | 18px | 700 | letter-spacing 1 |
| Card title | 14-16px | 700 | - |
| Lead paragraph | 13-14px | 400 | line-height 1.6 |
| Body / row text | 12-13px | 400 | line-height 1.5-1.6 |
| Button (sticker) | 12px | 700 | letter-spacing 0.3 |
| Small note / caption | 11-12px | 400 | line-height 1.35-1.7, opacity 0.74 |
| Tag / pill | 10px | 700 | uppercase, letter-spacing 1 |

Body text max-width 340-560px. Nothing above 22px. Headings lowercase in copy, rendered uppercase via CSS.

### Spacing

Loose 2px grid, small numbers: `4, 6, 7, 8, 9, 10, 12, 14, 16, 18`. Most common: 8, 10, 12, 16.
Padding: buttons `5px 12px` - tags `3px 8px` - rows/notes `10px 14px` - cards `14-16px` - page `28px`.
Min tap target: 32px icon-size controls, 44px nav rows.

### Shape, border, shadow

- Border: `2px solid var(--ink)` on basically everything. `1.5px` only for tiny insets. **Dashed 2px marks "notebook" / draft / unconfirmed things** (input underlines, pending chips, soft note boxes, ghost buttons) — this is the honesty-grammar device from Phase 2 art direction: solid border = verified fact, dashed border = draft/pending.
- Radius: `999px` (pills, buttons, progress tracks, toggles) - `12px` (cards) - `10px` (rows, notes) - `8px` (nav items) - `50%` (dots). ONE radius system, no freelance radii.
- Hard shadow (the signature), offset solid ink, NO blur, ever:
  - button rest `3px 3px 0 var(--ink)` -> hover `4px 5px 0 var(--ink)` -> active `2px 2px 0 var(--ink)`
  - card `4px 4px 0 rgba(26,26,26,.14), 8px 10px 18px rgba(26,26,26,.08)`
  - tag `2px 2px 0 var(--ink)`
- Tilt: primary buttons `rotate(-1.5deg)` permanently. Camera/photo frames `rotate(-1deg)`. Never past 2deg.

### CSS custom properties (copy-paste, verbatim from Design_language_v2.md)

```css
:root {
  --paper:  #f5f1e8;
  --card:   #fefcf7;
  --ink:    #1a1a1a;
  --pink:   #ff6b9d;
  --yellow: #ffd93d;
  --teal:   #4ecdc4;

  --font: ui-monospace, 'Cascadia Mono', 'Segoe UI Mono', 'SFMono-Regular', 'Courier New', monospace;

  --border:      2px solid var(--ink);
  --shadow-hard: 3px 3px 0 var(--ink);
  --shadow-card: 4px 4px 0 rgba(26,26,26,.14), 8px 10px 18px rgba(26,26,26,.08);

  --r-pill: 999px;
  --r-card: 12px;
  --r-row:  10px;
  --r-nav:  8px;

  --ease-spring: cubic-bezier(.34, 1.56, .64, 1);
  --dur-tap:  130ms;
  --dur-move: 200ms;

  --tilt: -1.5deg;
}
```

---

## Component Specs (verbatim from Design_language_v2.md section 5)

- **Sticker button** (primary CTA): yellow fill, 2px ink border, pill radius, 3px hard shadow, tilted -1.5deg, 12px bold mono. Variants `--pink`, `--teal`, `--ghost` (transparent fill, dashed border, no shadow until hover).
- **Card**: cream `--card` fill, 2px ink border, 12px radius, layered soft shadow (`--shadow-card`), 14-16px padding.
- **Field**: no box. Transparent background, no border except a 2px dashed ink bottom edge (writing on a ruled page). Focus turns the underline pink.
- **Tag / pill**: 10px uppercase bold on yellow (or teal for "on"/"equipped"), 5px radius, 2px hard shadow.
- **Highlighter mark**: yellow background behind inline text, 2px radius, `box-decoration-break: clone`.
- **Progress bar**: 8-10px tall, ink border, pill radius, pink fill, animates width.
- **Toggle**: 38x22 pill, 2px ink border, teal when on, transparent when off.
- **Step dots**: 7px circles, 1.5px ink border, filled pink when reached.

## Motion (verbatim, hand-made and springy, never slick)

| Thing | Value |
|---|---|
| Button hover/press | `130ms cubic-bezier(.34,1.56,.64,1)` (overshoot, "the house easing") |
| Slider/position | `160ms cubic-bezier(.34,1.56,.64,1)` |
| Progress width | `200ms ease-out` (120ms linear while calibrating) |
| Micro-nudge | `80ms ease-out` |
| Idle float (`peFloat`) | 3s ease-in-out infinite, +/-3px vertical |
| Pop-in (`pePopIn`) | opacity 0->1, scale .94->1 |

Button hover nudges `translate(-1px,-1px) scale(1.03)` + grows shadow; press pushes `translate(1px,1px)` + shrinks it (physically presses into the page).

`prefers-reduced-motion: reduce` KILLS ALL OF IT (`animation:none !important`, transitions off, button keeps tilt + rest shadow). Enforced, not optional.

---

## Style Guidelines

**Style:** Pixel-art scrapbook. Cream paper, hard black ink outlines, offset hard shadows, sticker buttons tilted slightly off-axis, all monospace. Warm and hand-made, never corporate.

**Tension source (Phase 2):** handmade warmth vs. institutional honesty. The craft aesthetic is an HONESTY DEVICE (solid ink border = verified fact, dashed border = draft/unconfirmed), not decoration, since this product handles real career/salary stakes. See `plan.md` Phase 2 section for full signature-moment-per-screen list.

**Voice and copy (verbatim from Design_language_v2.md section 7):** all lowercase in source copy (uppercase is a CSS choice). Warm, short, concrete. Curly apostrophes. Never a dead end. Privacy stated plainly, never implied. No exclamation stacking, no marketing verbs, no "seamless/powerful/revolutionary". **Zero em dashes anywhere** (project hard rule, doubly enforced). All copy passes through `Skill: ux-writing`.

---

## Anti-Patterns (Do NOT Use)

- Do NOT add a seventh color.
- Do NOT load a webfont (zero network calls, offline-first).
- Do NOT use blurred drop shadows on buttons, the shadow is solid and offset.
- Do NOT use gradients, glass, or soft neumorphic surfaces (this OVERRIDES the reference `demo_v0.html`'s entire dark-glassmorphism system, that's the whole point of this reskin).
- Do NOT use vector/flat illustration next to the avatar art (it's hand-drawn/pixel-adjacent).
- Do NOT tilt past 2deg or animate without a reduced-motion escape.
- Do NOT use em dashes anywhere in copy.
- Do NOT use Inkbleed anywhere except the two pre-approved spots (onboarding step headlines, job-kit header band) — never on the welcome/hero video or the Today job rows.

## Accessibility rules baked in

- Status never color-alone, always color + shape + text together.
- Focus ring: `2px solid var(--pink)`, `outline-offset: 2px`, on `:focus-visible` globally.
- All interactive elements get `aria-label` when text isn't self-explanatory.
- Reduced motion and high contrast both respected.

---

## Pre-Delivery Checklist

- [ ] Only the 6 approved colors used anywhere
- [ ] Zero blur, zero gradient, zero glassmorphism
- [ ] System monospace only, no webfont network call
- [ ] One radius system (999/12/10/8px), no freelance radii
- [ ] Hard offset shadows only, no blurred shadows
- [ ] Solid-vs-dashed border grammar applied correctly (verified vs draft/pending)
- [ ] Inkbleed present ONLY on onboarding headlines + job-kit header band
- [ ] Zero em dashes in any visible string (copy self-audit + ux-writing pass)
- [ ] `prefers-reduced-motion` kills all animation, buttons keep tilt + rest shadow
- [ ] Focus states visible (2px solid pink, offset 2px)
- [ ] No data field dropped vs `content-inventory.md`
