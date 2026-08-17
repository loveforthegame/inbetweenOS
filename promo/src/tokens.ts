// Design tokens — extracted verbatim from demo_v0.html :root. The video's
// visual language grows from the product's own; nothing off-palette.
export const T = {
  bg: '#0A0D18',
  text: '#E9ECF5',
  muted: '#98A1B6',
  faint: '#5F6880',
  glass: 'rgba(255,255,255,.045)',
  glassHi: 'rgba(255,255,255,.08)',
  edge: 'rgba(255,255,255,.07)',
  edgeSoft: 'rgba(255,255,255,.045)',
  accent: '#8B9BFF',
  accentDeep: '#5E72E4',
  good: '#4ADE9C',
  warn: '#F5C36B',
  cyan: '#67E8F9',
  r: 14,
  rSm: 10,
} as const;

export const FONT = 'Inter, system-ui, sans-serif';

// ambient glow field — same three radial washes as the product's #field
export const FIELD_BG = [
  'radial-gradient(52vw 42vh at 14% -6%, rgba(94,114,228,.16), transparent 60%)',
  'radial-gradient(46vw 40vh at 96% 12%, rgba(103,232,249,.07), transparent 60%)',
  'radial-gradient(50vw 48vh at 68% 108%, rgba(168,120,255,.10), transparent 60%)',
  T.bg,
].join(', ');

// motion voice: professional-trust preset (fintech/B2B) — ~21f entrances,
// no overshoot on fades/slides; overshoot reserved for physical landings.
export const EASE_IN = [0.2, 0.75, 0.25, 1] as const; // row/text entrances
export const EASE_STD = [0, 0, 0.2, 1] as const; // camera / neutral
export const POP = [0.2, 1.25, 0.3, 1] as const; // physical rise (bounces: y1 > 1)
export const RESEAT = [0.4, 0, 0.3, 1.05] as const; // touchdown compress

// frame plan — single source of truth (SFX pins are relative to these)
export const SHOTS = {
  s1: { from: 0, duration: 126 },
  s2: { from: 126, duration: 106 },
  s3: { from: 232, duration: 136 },
  s4: { from: 368, duration: 82 },
} as const;

export const TOTAL = 450;
