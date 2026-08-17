import { AbsoluteFill, Audio, Sequence, staticFile } from 'remotion';
import { loadFont } from '@remotion/google-fonts/Inter';
import { FIELD_BG, SHOTS, TOTAL } from './tokens';
import { S1Compile } from './scenes/S1Compile';
import { S2Hunt } from './scenes/S2Hunt';
import { S3Match } from './scenes/S3Match';
import { S4End } from './scenes/S4End';

loadFont('normal', { weights: ['400', '500', '600'], subsets: ['latin'] });

// ---- SFX pin table (S2/S3/S6 discipline): relative frame expressions only,
// each entry annotated with the on-screen action it belongs to. Ending grammar:
// riser (assembly) -> impact (wordmark lands, loudest) -> sparkle (afterglow).
const S = SHOTS;
const SFX: { from: number; src: string; vol: number; dur?: number; note: string }[] = [
  { from: S.s1.from + 8, src: 'keyboard.mp3', vol: 0.22, dur: 46, note: 'goal sentence lands word by word' },
  { from: S.s1.from + 62, src: 'click-camera.mp3', vol: 0.55, note: 'Compile press + ripple (loudest UI hit)' },
  { from: S.s1.from + 70, src: 'pop.mp3', vol: 0.4, note: 'chip 1 pops' },
  { from: S.s1.from + 77, src: 'pop.mp3', vol: 0.34, note: 'chip 2' },
  { from: S.s1.from + 83, src: 'pop.mp3', vol: 0.29, note: 'chip 3' },
  { from: S.s1.from + 88, src: 'pop.mp3', vol: 0.25, note: 'chip 4' },
  { from: S.s1.from + 92, src: 'pop.mp3', vol: 0.22, note: 'chip 5 (accelerating stagger + ladder end)' },
  { from: S.s2.from + 0, src: 'transition-soft.mp3', vol: 0.35, note: 'hunt panel arrives' },
  { from: S.s2.from + 30, src: 'pop.mp3', vol: 0.3, note: 'board row 1 reports in' },
  { from: S.s2.from + 39, src: 'pop.mp3', vol: 0.24, note: 'board row 2' },
  { from: S.s2.from + 47, src: 'whoosh-fast.mp3', vol: 0.2, note: 'rows 3-4 accelerate, merged swoosh' },
  { from: S.s2.from + 72, src: 'click-camera.mp3', vol: 0.24, note: 'hunt complete pulse' },
  { from: S.s3.from + 0, src: 'whoosh-fast.mp3', vol: 0.26, note: 'handoff to the live Today page' },
  { from: S.s3.from + 36, src: 'whoosh-fast.mp3', vol: 0.35, note: 'camera pushes into the Razorpay row' },
  { from: S.s3.from + 52, src: 'whoosh-big.mp3', vol: 0.5, note: 'hero row rises off the page' },
  { from: S.s3.from + 66, src: 'sparkle.mp3', vol: 0.36, note: 'beam lap 1 scans the row' },
  { from: S.s3.from + 90, src: 'shimmer-sparkle-sweep.mp3', vol: 0.32, note: '87 lands, cyan spark burst' },
  { from: S.s3.from + 102, src: 'transition-snap.mp3', vol: 0.42, note: 'row reseats into its slot' },
  { from: S.s3.from + 124, src: 'riser-cine.mp3', vol: 0.42, note: 'riser under the fade into the end card' },
  // pinned 13f before the landing: the sample swells for ~0.43s, so its
  // acoustic peak arrives exactly at wordmark completion (+42)
  { from: S.s4.from + 29, src: 'impact-cine.mp3', vol: 0.65, note: 'wordmark lands — full-film volume peak' },
  { from: S.s4.from + 47, src: 'sparkle.mp3', vol: 0.4, note: 'afterglow' },
];

export const Main: React.FC = () => (
  <AbsoluteFill style={{ background: FIELD_BG }}>
    <Sequence from={S.s1.from} durationInFrames={S.s1.duration}>
      <S1Compile />
    </Sequence>
    <Sequence from={S.s2.from} durationInFrames={S.s2.duration}>
      <S2Hunt />
    </Sequence>
    <Sequence from={S.s3.from} durationInFrames={S.s3.duration}>
      <S3Match />
    </Sequence>
    <Sequence from={S.s4.from} durationInFrames={S.s4.duration}>
      <S4End />
    </Sequence>
    {SFX.map((s, i) => (
      <Sequence key={i} from={s.from} durationInFrames={Math.min(s.dur ?? 120, TOTAL - s.from)}>
        <Audio src={staticFile(`audio/${s.src}`)} volume={s.vol} />
      </Sequence>
    ))}
  </AbsoluteFill>
);
