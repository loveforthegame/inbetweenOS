// S2 — "every board, every morning". ai-stream-response grammar: summary
// lands first (>=12f before the first row), evidence rows converge from below
// with body-first / status-late layering (+3-4f), cadence tightens, one
// panel-level completion pulse, then >=15f true stillness. Rows and the green
// "N found" statuses are real 3x captures of the product's own first-hunt
// screen; the pending spinner matches the product's .spin token.
import { AbsoluteFill, Easing, Img, interpolate, staticFile, useCurrentFrame } from 'remotion';
import layout from '../live-layout.json';
import { Caption } from '../Caption';
import { EASE_IN, FONT, SHOTS, T } from '../tokens';

const DUR = SHOTS.s2.duration;
const easeIn = Easing.bezier(...EASE_IN);
const clamp = { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' } as const;

const SCALE = 1.65;
const ROW_CUES = [30, 39, 47, 54]; // intervals 9 -> 8 -> 7: work accelerating
const DONE_LAG = 15; // status flips done this many frames after its row cue

const PANEL = { w: 1064, h: 640 };
const PX = (1920 - PANEL.w) / 2;
const PY = 196;
const PAD = 52;

export const S2Hunt: React.FC = () => {
  const frame = useCurrentFrame();

  const panelIn = interpolate(frame, [0, 12], [0, 1], { ...clamp, easing: easeIn });
  const summary = interpolate(frame, [6, 18], [0, 1], { ...clamp, easing: easeIn });
  // the panel GROWS as work streams in — no dead space waiting for rows
  const panelH = interpolate(frame, [10, 64], [292, PANEL.h], { ...clamp, easing: Easing.bezier(0.25, 0, 0.2, 1) });
  // single panel-level completion pulse (never per-row)
  const pulse = interpolate(frame, [72, 77, 82], [0, 1, 0], clamp);
  const complete = interpolate(frame, [74, 84], [0, 1], { ...clamp, easing: easeIn });
  const out = interpolate(frame, [DUR - 6, DUR], [0, 1], clamp);

  const rowH = layout.scan.rows[0].h * SCALE;
  const rowW = layout.scan.rows[0].w * SCALE;

  return (
    <AbsoluteFill style={{ fontFamily: FONT, opacity: 1 - out }}>
      <div
        style={{
          position: 'absolute',
          left: PX,
          top: PY,
          width: PANEL.w,
          height: panelH,
          overflow: 'hidden',
          borderRadius: T.r,
          background: 'rgba(16,20,34,0.55)',
          border: `1px solid rgba(139,155,255,${0.1 + 0.45 * pulse})`,
          boxShadow: '0 24px 80px rgba(0,0,0,.45), inset 0 1px 0 rgba(255,255,255,.05)',
          opacity: panelIn,
          transform: `translateY(${14 * (1 - panelIn)}px) scale(${0.985 + 0.015 * panelIn})`,
        }}
      >
        {/* header: product .lbl voice + summary sentence (lands before any row) */}
        <div style={{ padding: `${PAD - 12}px ${PAD}px 0` }}>
          <div
            style={{
              fontSize: 15,
              fontWeight: 600,
              letterSpacing: '0.16em',
              color: T.faint,
              marginBottom: 14,
              opacity: interpolate(frame, [2, 10], [0, 1], clamp),
            }}
          >
            FIRST HUNT · 07:12
          </div>
          <div
            style={{
              fontSize: 31,
              fontWeight: 600,
              letterSpacing: '-0.01em',
              color: T.text,
              opacity: summary,
              transform: `translateY(${8 * (1 - summary)}px)`,
              clipPath: `inset(0 ${100 * (1 - summary)}% 0 0)`,
            }}
          >
            Fetch everything. Filter at the door.
          </div>
          <div
            style={{
              height: 1,
              background: T.edgeSoft,
              margin: '24px 0 26px',
              opacity: summary,
            }}
          />
        </div>

        {/* four boards report in: real captured rows, body first, status late */}
        <div style={{ position: 'relative', marginLeft: PAD, width: rowW }}>
          {layout.scan.rows.map((r, i) => {
            const cue = ROW_CUES[i];
            const body = interpolate(frame, [cue, cue + 12], [0, 1], { ...clamp, easing: easeIn });
            if (body <= 0) return null;
            const st = layout.scan.sts[i];
            const stRel = { x: (st.x - r.x) * SCALE, y: (st.y - r.y) * SCALE };
            // status lifecycle: spinner from cue+4, crossfades to the real
            // "N found" capture at cue+DONE_LAG (icons are receipts, not the actor)
            const spinnerOn = interpolate(frame, [cue + 4, cue + 8], [0, 1], clamp);
            const done = interpolate(frame, [cue + DONE_LAG, cue + DONE_LAG + 6], [0, 1], {
              ...clamp,
              easing: easeIn,
            });
            const spin = ((frame - cue) * 22) % 360;
            return (
              <div
                key={i}
                style={{
                  position: 'absolute',
                  top: i * (rowH + 10),
                  width: rowW,
                  height: rowH,
                  opacity: body,
                  transform: `translateY(${18 * (1 - body)}px)`,
                  filter: `blur(${5 * (1 - body)}px)`,
                }}
              >
                <Img
                  src={staticFile(`textures/live/scan-row${i + 1}.png`)}
                  style={{ position: 'absolute', inset: 0, width: '100%', height: '100%' }}
                />
                {/* pending spinner (product .spin: accent-top ring) */}
                {done < 1 ? (
                  <div
                    style={{
                      position: 'absolute',
                      left: stRel.x + 4,
                      top: stRel.y + 2,
                      width: 20,
                      height: 20,
                      borderRadius: '50%',
                      border: '2.5px solid rgba(255,255,255,.09)',
                      borderTopColor: T.accent,
                      transform: `rotate(${spin}deg)`,
                      opacity: spinnerOn * (1 - done),
                    }}
                  />
                ) : null}
                {/* the real green "N found" status capture */}
                <Img
                  src={staticFile(`textures/live/scan-st${i + 1}.png`)}
                  style={{
                    position: 'absolute',
                    left: stRel.x,
                    top: stRel.y,
                    width: st.w * SCALE,
                    height: st.h * SCALE,
                    opacity: done,
                    transform: `scale(${0.85 + 0.15 * done})`,
                    transformOrigin: 'left center',
                  }}
                />
              </div>
            );
          })}
        </div>

        {/* completion line — the morning-brief numbers, incl. the filter receipt */}
        <div
          style={{
            position: 'absolute',
            left: PAD,
            bottom: 42,
            display: 'flex',
            alignItems: 'center',
            gap: 14,
            opacity: complete,
            transform: `translateY(${6 * (1 - complete)}px)`,
          }}
        >
          <div
            style={{
              width: 26,
              height: 26,
              borderRadius: 99,
              background: 'rgba(74,222,156,.16)',
              display: 'grid',
              placeItems: 'center',
            }}
          >
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke={T.good} strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round">
              <path d="M20 6L9 17l-5-5" />
            </svg>
          </div>
          <span style={{ fontSize: 21, color: T.muted }}>
            <b style={{ color: T.text, fontWeight: 600 }}>14 roles</b> fetched ·{' '}
            <b style={{ color: T.text, fontWeight: 600 }}>4 worth your time</b> ·{' '}
            <b style={{ color: T.warn, fontWeight: 500 }}>5 filtered, with reasons</b>
          </span>
        </div>
      </div>

      <Caption text="every board, every morning — filtered, with reasons" duration={DUR} />
    </AbsoluteFill>
  );
};
