// S1 — "you speak, it compiles". Adapted from the type-and-filter card:
// solid-then-blinking caret, a breath between input and response, dual-ring
// accent ripple on the confirm press. Deviation (recorded): the 59-char goal
// lands word-by-word instead of 3f/char typing — per-char at human speed takes
// 5.7s and cannot fit the beat; ai-stream-response sanctions semantic-block
// reveals at promo timescales. Chips are real 3x captures of the product.
import { AbsoluteFill, Easing, Img, interpolate, staticFile, useCurrentFrame } from 'remotion';
import layout from '../live-layout.json';
import { Caption } from '../Caption';
import { EASE_IN, FONT, SHOTS, T } from '../tokens';

const WORDS = 'find product roles in Bangalore, 25L+, no service companies'.split(' ');
const WORD_CUE = (i: number) => 8 + i * 4; // last word lands ~52
const RIPPLE_AT = 62; // Compile press, after an 8-frame breath
// accelerating stagger (7/6/5/4) — batch entrances speed up (R2); last chip
// settles at 101, leaving a >=0.5s true rest before the scene exits at 118
const CHIP_STAGGER = [0, 7, 13, 18, 22];
const CHIP_CUE = (i: number) => 70 + CHIP_STAGGER[i];
const DUR = SHOTS.s1.duration;

const easeIn = Easing.bezier(...EASE_IN);
const clamp = { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' } as const;

const LINE = { x: 320, y: 400, w: 1280, h: 64 }; // the goal input line
const CHIP_SCALE = 1.8;

export const S1Compile: React.FC = () => {
  const frame = useCurrentFrame();

  const typingDone = WORD_CUE(WORDS.length - 1) + 8;
  // caret: solid while words land, blinks (8f cycle) after, gone at the press
  const caretOn =
    frame >= 4 &&
    frame <= RIPPLE_AT + 4 &&
    (frame <= typingDone || Math.floor((frame - typingDone) / 8) % 2 === 0);

  // whole scene exits with a small lift
  const out = interpolate(frame, [DUR - 8, DUR], [0, 1], { ...clamp, easing: Easing.bezier(0.4, 0, 0.6, 1) });

  // group intro
  const gIn = interpolate(frame, [0, 10], [0, 1], { ...clamp, easing: easeIn });

  // Compile pill press (scale dip at the ripple moment)
  const press = interpolate(frame, [RIPPLE_AT - 2, RIPPLE_AT, RIPPLE_AT + 4], [1, 0.94, 1], clamp);
  const pillLit = interpolate(frame, [RIPPLE_AT, RIPPLE_AT + 3], [0, 1], clamp);

  // chips row geometry: real captures, laid out with the product's own 6px gap
  const chipGap = 6 * CHIP_SCALE;
  const chipsW =
    layout.chips.reduce((a, c) => a + c.w * CHIP_SCALE, 0) + chipGap * (layout.chips.length - 1);
  let cx = (1920 - chipsW) / 2;
  const chipXs = layout.chips.map((c) => {
    const x = cx;
    cx += c.w * CHIP_SCALE + chipGap;
    return x;
  });

  return (
    <AbsoluteFill style={{ opacity: 1 - out, transform: `translateY(${-20 * out}px)`, fontFamily: FONT }}>
      {/* kicker — the product's own prompt, in its .lbl voice */}
      <div
        style={{
          position: 'absolute',
          left: 0,
          right: 0,
          top: 336,
          textAlign: 'center',
          fontSize: 17,
          fontWeight: 600,
          letterSpacing: '0.18em',
          color: T.faint,
          opacity: gIn,
        }}
      >
        TELL IT WHAT TO HUNT
      </div>

      {/* goal line: words land one by one over a hairline input rule */}
      <div
        style={{
          position: 'absolute',
          left: LINE.x,
          top: LINE.y,
          width: LINE.w,
          height: LINE.h,
          borderBottom: `1px solid ${T.edge}`,
          display: 'flex',
          alignItems: 'center',
          opacity: gIn,
        }}
      >
        <span style={{ fontSize: 34, fontWeight: 400, color: T.faint, marginRight: 10 }}>&ldquo;</span>
        <div style={{ display: 'flex', flexWrap: 'nowrap', alignItems: 'baseline', whiteSpace: 'pre' }}>
          {WORDS.map((w, i) => {
            const t = interpolate(frame, [WORD_CUE(i), WORD_CUE(i) + 8], [0, 1], { ...clamp, easing: easeIn });
            if (t <= 0) return null;
            return (
              <span
                key={i}
                style={{
                  fontSize: 34,
                  fontWeight: 400,
                  color: T.text,
                  letterSpacing: '-0.01em',
                  opacity: t,
                  transform: `translateY(${6 * (1 - t)}px)`,
                  filter: `blur(${3 * (1 - t)}px)`,
                  display: 'inline-block',
                }}
              >
                {w + (i < WORDS.length - 1 ? ' ' : '')}
              </span>
            );
          })}
        </div>
        {frame > typingDone ? (
          <span style={{ fontSize: 34, fontWeight: 400, color: T.faint, marginLeft: 2 }}>&rdquo;</span>
        ) : null}
        {caretOn ? (
          <span style={{ display: 'inline-block', width: 2.5, height: 34, marginLeft: 5, background: T.accent }} />
        ) : null}

        {/* Compile pill (product .btn-hero, rebuilt to token spec) at the line's right end */}
        <div
          style={{
            position: 'absolute',
            right: 0,
            top: 6,
            padding: '11px 24px',
            borderRadius: 99,
            background: 'linear-gradient(135deg,#6D80F5,#8B9BFF)',
            color: T.bg,
            fontSize: 21,
            fontWeight: 600,
            boxShadow: `0 4px 24px rgba(109,128,245,${0.35 + 0.3 * pillLit})`,
            transform: `scale(${press})`,
            filter: `brightness(${1 + 0.08 * pillLit})`,
            opacity: interpolate(frame, [4, 12], [0, 1], { ...clamp, easing: easeIn }),
          }}
        >
          Compile
        </div>

        {/* dual-ring accent ripple on the press (type-and-filter: 2 rings, 3f apart, 10f each) */}
        {[0, 1].map((r) => {
          const start = RIPPLE_AT + r * 3;
          if (frame < start || frame > start + 10) return null;
          const t = interpolate(frame, [start, start + 10], [0, 1], { ...clamp, easing: Easing.out(Easing.cubic) });
          const rad = interpolate(t, [0, 1], [20, r === 0 ? 76 : 110]);
          return (
            <div
              key={r}
              style={{
                position: 'absolute',
                right: 62 - rad,
                top: 33 - rad,
                width: rad * 2,
                height: rad * 2,
                borderRadius: '50%',
                border: `2.5px solid ${T.accent}`,
                opacity: 1 - t,
              }}
            />
          );
        })}
      </div>

      {/* compiled chips: real captures pop in, staggered, then rest */}
      {layout.chips.map((c, i) => {
        const t = interpolate(frame, [CHIP_CUE(i), CHIP_CUE(i) + 9], [0, 1], { ...clamp, easing: easeIn });
        if (t <= 0) return null;
        return (
          <Img
            key={i}
            src={staticFile(`textures/live/chip${i + 1}.png`)}
            style={{
              position: 'absolute',
              left: chipXs[i],
              top: 528,
              width: c.w * CHIP_SCALE,
              height: c.h * CHIP_SCALE,
              opacity: t,
              transform: `translateY(${10 * (1 - t)}px) scale(${0.92 + 0.08 * t})`,
              filter: `blur(${2 * (1 - t)}px)`,
            }}
          />
        );
      })}

      <Caption text="you speak — it compiles — nothing runs unseen" duration={DUR} />
    </AbsoluteFill>
  );
};
