# Pesto — Design Language Reference

Portable style reference for the Pesto desktop-pet app. Everything here is extracted from the shipping code (`src/lib/theme.ts` is the source of truth for color + type; the four UI surfaces use it). Hand this file to any other tool to match the look.

**The feel in one line:** a pixel-art scrapbook — cream paper, hard black ink outlines, offset hard shadows, sticker buttons tilted slightly off-axis, all in monospace. Warm and hand-made, never corporate.

---

## 1. Color

Six colors. These are the only approved values.

| Token | Hex | Use |
|---|---|---|
| `paper` | `#f5f1e8` | cream page background |
| `card` | `#fefcf7` | raised card / panel surface |
| `ink` | `#1a1a1a` | all text, all borders, all hard shadows |
| `pink` | `#ff6b9d` | accent, focus ring, error, "slouch" state |
| `yellow` | `#ffd93d` | primary button fill, highlighter, active nav |
| `teal` | `#4ecdc4` | success, "good posture", confirmed / on |

Dark mode (dashboard only, opt-in):

| Role | Hex |
|---|---|
| ink (text) | `#ece8de` |
| page bg | `#1b1b20` |
| card bg | `#26262d` |
| inset well bg | `#15151a` |
| muted border | `#5b5b66` |
| placeholder text | `#8a8a94` |
| card shadow | `rgba(0,0,0,0.45)` |

The six accent colors do **not** change in dark mode. Text sitting on yellow/teal/pink is always `#1a1a1a`.

High-contrast mode swaps ink to `#000` and background to `#fff`; accents stay.

---

## 2. Typography

**One family everywhere — system monospace. No webfonts, no CDN.**

```
ui-monospace, 'Cascadia Mono', 'Segoe UI Mono', 'SFMono-Regular', 'Courier New', monospace
```

Body, mono, and display all use this same stack. "Display" isn't a different face — it's the same font, just **bolder + uppercase + letter-spaced**.

Scale actually in use:

| Role | Size | Weight | Extra |
|---|---|---|---|
| Onboarding heading | 22px | 700 | uppercase, letter-spacing 1 |
| Section heading | 20px | 700 | uppercase, letter-spacing 0.8 |
| App title / big label | 18px | 700 | letter-spacing 1 |
| Card title | 14–16px | 700 | — |
| Lead paragraph | 13–14px | 400 | line-height 1.6 |
| Body / row text | 12–13px | 400 | line-height 1.5–1.6 |
| Button (sticker) | 12px | 700 | letter-spacing 0.3 |
| Small note / caption | 11–12px | 400 | line-height 1.35–1.7, opacity 0.74 |
| Tag / pill | 10px | 700 | uppercase, letter-spacing 1 |
| Watermark | 10.5px | 500 | opacity 0.5 |

Rules: headings are lowercase in copy but rendered uppercase via CSS. Body text max-width 340–560px. Nothing above 22px.

---

## 3. Shape, border, shadow

- **Border:** `2px solid ink` on basically everything. `1.5px` only for tiny insets (sprite stage, progress dots). Dashed `2px` borders mark "notebook" things — input underlines, soft note boxes, ghost buttons.
- **Radius:** `999px` (pills, buttons, progress tracks, toggles) · `12px` (cards) · `10px` (rows, notes) · `8px` (nav items) · `50%` (dots).
- **Hard shadow (the signature):** offset solid ink, no blur.
  - button rest `3px 3px 0 ink` → hover `4px 5px 0 ink` → active `2px 2px 0 ink`
  - card `4px 4px 0 rgba(26,26,26,0.14), 8px 10px 18px rgba(26,26,26,0.08)`
  - tag `2px 2px 0 ink`
- **Tilt:** primary buttons sit at `rotate(-1.5deg)` permanently. Camera/photo frames at `rotate(-1deg)`. Never more than 2°.

---

## 4. Spacing

Loose 2px grid, small numbers. Gaps in use: `4, 6, 7, 8, 9, 10, 12, 14, 16, 18`. Most common: **8, 10, 12, 16**.

Padding: buttons `5px 12px` · tags `3px 8px` · rows/notes `10px 14px` · cards `14–16px` · page `28px`.

Min tap target 32px for icon-size controls, 44px for nav rows.

---

## 5. Components

**Sticker button** (primary CTA) — yellow fill, 2px ink border, pill radius, 3px hard shadow, tilted -1.5°, 12px bold mono. Variants: `--pink`, `--teal`, and `--ghost` (transparent fill, dashed border, no shadow until hover).

**Card** — cream `card` fill, 2px ink border, 12px radius, layered soft shadow, 14–16px padding.

**Field** — no box. Transparent background, no border except a `2px dashed ink` bottom edge, like writing on a ruled page. On focus the underline turns pink.

**Tag / pill** — 10px uppercase bold on yellow (or teal for "on"/"equipped"), 5px radius, 2px hard shadow.

**Highlighter mark** — yellow background behind inline text, 2px radius, `box-decoration-break: clone` so it wraps like a real marker stroke.

**Progress bar** — 8–10px tall, ink border, pill radius, pink fill, animates width.

**Toggle** — 38×22 pill, 2px ink border, teal when on, transparent when off.

**Step dots** — 7px circles, 1.5px ink border, filled pink when reached.

**Sprite** — always `image-rendering: pixelated`. Sizes: 48 (reward icon), 64 (inline), 84–96 (hero). Never scaled to a non-integer feel.

---

## 6. Motion

Hand-made and springy, never slick.

| Thing | Value |
|---|---|
| Button hover/press | `130ms cubic-bezier(.34, 1.56, .64, 1)` (overshoot) — the house easing |
| Slider / position | `160ms cubic-bezier(.34, 1.56, .64, 1)` |
| Progress width | `200ms ease-out` (120ms linear while calibrating) |
| Micro-nudge | `80ms ease-out` |
| Sprite cross-fade | `150ms` |
| Idle float (`peFloat`) | 3s ease-in-out infinite, ±3px vertical |
| Pop-in (`pePopIn`) | opacity 0→1, scale .94→1 |

Button hover also nudges `translate(-1px,-1px) scale(1.03)` and grows the shadow; press pushes `translate(1px,1px)` and shrinks it — so the button physically presses into the page.

Character motion runs on a damped spring (`accel = stiffness*(target−value) − damping*velocity`), not CSS curves. Drag swing: stiffness 200, damping 12 → 2–3 diminishing wiggles on release.

**`prefers-reduced-motion: reduce` kills all of it** — `animation: none !important`, transitions off, the button keeps its tilt and rest shadow. This is enforced, not optional.

---

## 7. Voice and copy

- All lowercase, including headings (uppercase is a CSS choice, not a writing one).
- The cat speaks in first person: "hi, i'm your new desk buddy", "want me to watch your back?", "two little switches".
- Warm, short, concrete. Curly apostrophes (`i'm`, `you're`).
- Never a dead end — every skip has a friendly out: "skip for now — the dashboard has these later".
- Privacy is stated plainly in the copy, never implied: "on your device only, never recorded or sent".
- No exclamation stacking, no marketing verbs, no "seamless / powerful / revolutionary".

---

## 8. Accessibility rules baked in

- Status is never color-alone — always color **+ shape + text** (dot, label, checkmark together).
- Focus ring: `2px solid pink`, `outline-offset: 2px`, on `:focus-visible` globally.
- All interactive elements have `aria-label` when their text isn't self-explanatory.
- Reduced motion and high contrast both respected.

---

## 9. Copy-paste tokens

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

## 10. Do not

- Don't add a seventh color.
- Don't load a webfont (the app makes zero network calls).
- Don't use blurred drop shadows on buttons — the shadow is solid and offset.
- Don't use gradients, glass, or soft neumorphic surfaces.
- Don't use vector/flat illustration next to the cat — the art is pixel art.
- Don't tilt past 2° or animate without a reduced-motion escape.
