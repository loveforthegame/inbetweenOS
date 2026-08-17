// Screen-space narration caption, reskinned to Job Seeker OS tokens
// (origin: video-shotcraft assets/lib/Caption.tsx — template used mono+amber;
// here: the product's own .lbl voice — Inter 600, uppercase, letterspaced).
import { interpolate, useCurrentFrame } from 'remotion';
import { FONT, T } from './tokens';

export const Caption: React.FC<{ text: string; duration: number; bottom?: number }> = ({
  text,
  duration,
  bottom = 74,
}) => {
  const frame = useCurrentFrame();
  const inT = interpolate(frame, [0, 8], [0, 1], { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' });
  const outT = interpolate(frame, [duration - 8, duration], [1, 0], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });
  return (
    <div
      style={{
        position: 'absolute',
        left: 0,
        right: 0,
        bottom,
        display: 'flex',
        justifyContent: 'center',
        alignItems: 'center',
        gap: 14,
        fontFamily: FONT,
        fontSize: 21,
        fontWeight: 600,
        letterSpacing: '0.16em',
        textTransform: 'uppercase',
        color: T.faint,
        opacity: inT * outT,
        transform: `translateY(${(1 - inT) * 8}px)`,
        pointerEvents: 'none',
      }}
    >
      <span style={{ width: 6, height: 6, background: T.accent, display: 'inline-block', borderRadius: 1 }} />
      <span>{text}</span>
    </div>
  );
};
