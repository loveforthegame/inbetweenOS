// S4 — end card. Tagline kicker, then the wordmark letterpresses in glyph by
// glyph (SceneOpen brand-open grammar reskinned to product tokens: gradient
// logo-mark + Inter 600) and HOLDS >=1.3s (R1). Impact pinned to the land.
import { AbsoluteFill, Easing, interpolate, useCurrentFrame } from 'remotion';
import { FONT, SHOTS, T } from '../tokens';

const DUR = SHOTS.s4.duration;
const clamp = { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' } as const;
const WORDMARK = 'Job Seeker OS';
const GLYPH_CUE = (i: number) => 12 + i * 1.5; // last glyph lands ~42 (impact pin)

export const S4End: React.FC = () => {
  const frame = useCurrentFrame();

  const tagIn = interpolate(frame, [0, 10], [0, 1], { ...clamp, easing: Easing.bezier(0.2, 0.75, 0.25, 1) });
  const markIn = interpolate(frame, [10, 24], [0, 1], { ...clamp, easing: Easing.bezier(0.2, 0.75, 0.25, 1) });
  const subIn = interpolate(frame, [44, 54], [0, 1], { ...clamp, easing: Easing.bezier(0.2, 0.75, 0.25, 1) });
  // one soft glow bloom behind the lockup at the impact frame
  const bloom = interpolate(frame, [42, 48, 70], [0, 1, 0.55], clamp);

  return (
    <AbsoluteFill style={{ fontFamily: FONT, justifyContent: 'center', alignItems: 'center' }}>
      {/* impact bloom, product accent — single, behind the lockup */}
      <div
        style={{
          position: 'absolute',
          left: 960 - 560,
          top: 540 - 300,
          width: 1120,
          height: 600,
          background: 'radial-gradient(ellipse at 50% 55%, rgba(109,128,245,0.16), transparent 65%)',
          filter: 'blur(10px)',
          opacity: bloom,
        }}
      />

      <div style={{ textAlign: 'center' }}>
        {/* tagline — the promise, above the brand */}
        <div
          style={{
            fontSize: 32,
            fontWeight: 500,
            color: T.muted,
            letterSpacing: '-0.01em',
            opacity: tagIn,
            transform: `translateY(${10 * (1 - tagIn)}px)`,
            marginBottom: 64,
          }}
        >
          It prepares <span style={{ color: T.text, fontWeight: 600 }}>everything</span>. You press{' '}
          <span style={{ color: T.text, fontWeight: 600 }}>every send</span>.
        </div>

        {/* lockup: gradient logo-mark (product .logo-mark, briefcase glyph) + wordmark */}
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 30 }}>
          <div
            style={{
              width: 84,
              height: 84,
              borderRadius: 24,
              background: 'linear-gradient(135deg,#6D80F5,#67E8F9)',
              display: 'grid',
              placeItems: 'center',
              boxShadow: `0 8px 40px rgba(109,128,245,${0.35 * markIn})`,
              opacity: markIn,
              transform: `scale(${0.86 + 0.14 * markIn})`,
            }}
          >
            <svg width="44" height="44" viewBox="0 0 24 24" fill="none" stroke={T.bg} strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round">
              <rect x="2.5" y="7" width="19" height="13.5" rx="2.5" />
              <path d="M15.5 7V5.5a2 2 0 0 0-2-2h-3a2 2 0 0 0-2 2V7" />
            </svg>
          </div>
          <div
            style={{
              fontSize: 96,
              fontWeight: 600,
              color: T.text,
              letterSpacing: '-0.02em',
              lineHeight: 1,
              whiteSpace: 'pre',
              display: 'inline-flex',
              alignItems: 'flex-end',
            }}
          >
            {WORDMARK.split('').map((ch, i) => {
              const t = interpolate(frame, [GLYPH_CUE(i), GLYPH_CUE(i) + 12], [0, 1], {
                ...clamp,
                easing: Easing.bezier(0.2, 0.7, 0.25, 1),
              });
              return (
                <span
                  key={i}
                  style={{
                    display: 'inline-block',
                    opacity: t,
                    transform: `scale(${1.5 - 0.5 * t})`,
                    transformOrigin: 'center bottom',
                    filter: `blur(${(1 - t) * 6}px)`,
                  }}
                >
                  {ch}
                </span>
              );
            })}
          </div>
        </div>

        {/* the product's own subline */}
        <div
          style={{
            marginTop: 34,
            fontSize: 21,
            fontWeight: 500,
            letterSpacing: '0.14em',
            textTransform: 'uppercase',
            color: T.faint,
            opacity: subIn,
            transform: `translateY(${6 * (1 - subIn)}px)`,
          }}
        >
          runs on your laptop — nothing leaves it
        </div>
      </div>
    </AbsoluteFill>
  );
};
