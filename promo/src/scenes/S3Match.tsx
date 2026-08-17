// S3 — the match. spotlight-hero-card grammar on the REAL Today page:
// roving spotlight locks the Razorpay row, oblique push-in (rotY-dominant,
// side view for text legibility), the row rises with overshoot, hovers with a
// sin bob while the score ring + DigitRoll count to 87 in glowing cyan (the
// product's own .score.hot behavior), the beam runs two laps (fast/bright then
// slow/weak), spark burst on landing, then the row reseats flush and the
// camera is dead-locked. Backplate = today-heroless.png (hero hidden at
// capture), so the vacated slot is the true page — no patch needed.
import { AbsoluteFill, Easing, Img, interpolate, staticFile, useCurrentFrame } from 'remotion';
import layout from '../live-layout.json';
import { CamKey, PageCam } from '../lib/PageCam';
import { DigitRoll } from '../lib/DigitRoll';
import { Caption } from '../Caption';
import { EASE_IN, FONT, POP, RESEAT, SHOTS, T } from '../tokens';

const DUR = SHOTS.s3.duration;
const clamp = { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' } as const;
const easeIn = Easing.bezier(...EASE_IN);
const POP_EASE = Easing.bezier(...POP);
const RESEAT_EASE = Easing.bezier(...RESEAT);

const ROW = layout.today.heroRow; // x248 y207.8 w1290 h84.4
const PAGE_H = layout.today.pageH;
const RCX = ROW.x + ROW.w / 2; // ~893
const RCY = ROW.y + ROW.h / 2; // ~250
const RADIUS = 10;

// straight-on establishing, then a 16f push to a LEFT-side oblique close-up
// (rotY dominant, mild rotX — side view keeps the row text readable, Q6)
const CAM: CamKey[] = [
  { frame: 0, cx: 960, cy: 500, zoom: 0.88, rotX: 0, rotY: 0, rotZ: 0, persp: 1200 },
  { frame: 36, cx: 960, cy: 500, zoom: 0.88, rotX: 0, rotY: 0, rotZ: 0, persp: 1200 },
  { frame: 52, cx: RCX - 13, cy: RCY + 12, zoom: 1.42, rotX: 6, rotY: 16, rotZ: 1, persp: 1200 },
  { frame: DUR, cx: RCX - 13, cy: RCY + 12, zoom: 1.42, rotX: 6, rotY: 16, rotZ: 1, persp: 1200 },
];

// deterministic spark fan (seeded by index — no Math.random)
const SPARKS = Array.from({ length: 9 }, (_, i) => ({
  a: (i / 9) * Math.PI * 2 + ((i * 7) % 5) * 0.09,
  d: 22 + ((i * 5) % 4) * 6,
}));

export const S3Match: React.FC = () => {
  const frame = useCurrentFrame();

  const macroIn = interpolate(frame, [0, 8], [0, 1], { ...clamp, easing: easeIn });
  const out = interpolate(frame, [DUR - 6, DUR], [0, 1], clamp);

  // ---- roving spotlight: two waystations, then lock on the hero row ----
  const spotEase = Easing.bezier(0.4, 0, 0.3, 1);
  const spotX = interpolate(frame, [6, 12, 20, 26, 30, 52], [78, 78, 34, 47, 46.9, 51], { ...clamp, easing: spotEase });
  const spotY = interpolate(frame, [6, 12, 20, 26, 30, 52], [55, 55, 46, 38, 29.6, 47], { ...clamp, easing: spotEase });
  const spotOn = interpolate(frame, [4, 12], [0, 1], clamp);
  const poolBase = interpolate(frame, [26, 36, 52], [620, 460, 780], { ...clamp, easing: spotEase });
  const poolPulse = interpolate(frame, [30, 34, 39], [0, 0.06, 0], clamp);
  const poolRx = poolBase * (1 + poolPulse);
  const poolRy = poolBase * (frame < 40 ? 0.72 : interpolate(frame, [40, 52], [0.72, 0.42], clamp)) * (1 + poolPulse);
  // deep dim through the hover so the hero + annotation own the frame, then a
  // gentle release after touchdown — the page takes the row back
  const vignette = interpolate(frame, [26, 36, 52, 112, 124], [0.18, 0.34, 0.6, 0.6, 0.4], clamp);

  // ---- DOF through the push, relaxing during the hover ----
  const dof = interpolate(frame, [36, 52, 66], [0, 7, 0], clamp);

  // ---- hero arc: rise 52-62, hover to 102, reseat 102-120, still >=16f ----
  const rise = interpolate(frame, [52, 62], [0, 1], { ...clamp, easing: POP_EASE });
  const reseat = interpolate(frame, [102, 120], [0, 1], { ...clamp, easing: RESEAT_EASE });
  const lift = rise * (1 - reseat);
  const bob = Math.sin(((frame - 62) / 40) * Math.PI * 2) * 4 * lift;
  const z = 90 * lift + bob;
  const landed = frame >= 120;
  const press = interpolate(frame, [116, 119, 120], [1, 0.997, 1], clamp);
  const shadow = `0 ${8 * lift}px ${10 + 14 * lift}px rgba(0,0,0,${0.4 * lift}), 0 ${40 * lift}px ${80 * lift}px rgba(0,0,0,${0.5 * lift})`;

  // vacated-slot breathing accent outline while airborne, flare on touchdown
  const slotVis = Math.min(1, rise * 2) * (1 - reseat);
  const landPulse = interpolate(frame, [116, 120, 126], [0, 1, 0], clamp);
  const slotBreath = 0.35 + 0.2 * Math.sin(((frame - 52) / 30) * Math.PI * 2);

  // ---- perimeter beam: lap1 fast+bright, lap2 slow+weak ----
  const beam1 = interpolate(frame, [66, 80], [0, 1], { ...clamp, easing: Easing.linear });
  const beam1On = frame >= 65 && frame <= 81;
  const beam2 = interpolate(frame, [84, 100], [0, 1], { ...clamp, easing: Easing.bezier(0.4, 0, 0.4, 1) });
  const beam2On = frame >= 83 && frame <= 101;
  const beamTrail = interpolate(frame, [100, 110], [0.3, 0], clamp);
  const bw = ROW.w + 6;
  const bh = ROW.h + 6;

  // ---- score: ring sweep + DigitRoll to 87 (64 -> ~90), then burst ----
  const countT = interpolate(frame, [64, 88], [0, 1], { ...clamp, easing: Easing.bezier(0.25, 0.8, 0.25, 1) });
  const ringR = 11;
  const ringC = 2 * Math.PI * ringR;
  const ringPulse = interpolate(frame, [90, 95, 104], [0, 1, 0], clamp);
  const burstT = interpolate(frame, [90, 104], [0, 1], { ...clamp, easing: Easing.out(Easing.cubic) });

  // ---- 3D annotation, same camera space (C3): in before reseat, out by it ----
  const noteIn = interpolate(frame, [68, 78], [0, 1], { ...clamp, easing: easeIn });
  const noteOut = interpolate(frame, [92, 100], [1, 0], clamp);
  const noteVis = noteIn * noteOut;
  const noteZ = 80 + Math.sin(((frame - 68) / 44) * Math.PI * 2) * 3;
  const hl = interpolate(frame, [80, 90], [0, 1], { ...clamp, easing: Easing.bezier(0.3, 0, 0.2, 1) });

  return (
    <AbsoluteFill style={{ opacity: macroIn * (1 - out), fontFamily: FONT }}>
      <PageCam
        src="textures/live/today-heroless.png"
        pageH={PAGE_H}
        keys={CAM}
        ease={Easing.bezier(0.35, 0, 0.2, 1)}
        dof={dof > 0.1 ? { focusY: 230, strength: dof } : undefined}
      >
        <div style={{ transformStyle: 'preserve-3d' }}>
          {/* vacated-slot accent outline (alive only while the row is up) */}
          {slotVis > 0.02 ? (
            <div
              style={{
                position: 'absolute',
                left: ROW.x - 2,
                top: ROW.y - 2,
                width: ROW.w + 4,
                height: ROW.h + 4,
                borderRadius: RADIUS,
                border: `1.5px solid ${T.accent}`,
                opacity: slotVis * (slotBreath + landPulse * 0.6),
                boxShadow: `inset 0 0 26px rgba(139,155,255,${0.12 * (slotBreath + landPulse)})`,
              }}
            />
          ) : null}

          {/* the levitating Razorpay row (real 3x capture) */}
          <div
            style={{
              position: 'absolute',
              left: ROW.x,
              top: ROW.y,
              width: ROW.w,
              height: ROW.h,
              transform: `translateZ(${z}px) scale(${press})`,
              transformOrigin: 'center center',
              transformStyle: 'preserve-3d',
            }}
          >
            <div style={{ position: 'absolute', inset: 0, borderRadius: RADIUS, overflow: 'hidden', boxShadow: landed ? 'none' : shadow }}>
              <Img
                src={staticFile('textures/live/hero-row.png')}
                style={{ position: 'absolute', inset: 0, width: '100%', height: '100%' }}
              />
              {/* top-light sheen while airborne, clipped to the radius (Q4) */}
              <div
                style={{
                  position: 'absolute',
                  inset: 0,
                  background: 'linear-gradient(160deg, rgba(255,255,255,0.09), transparent 40%)',
                  opacity: lift,
                }}
              />
            </div>
            {/* lit edge while airborne */}
            <div
              style={{
                position: 'absolute',
                inset: 0,
                borderRadius: RADIUS,
                boxShadow: `inset 0 0 0 1px rgba(255,255,255,${0.22 * lift})`,
              }}
            />

            {/* score cluster rebuilt live at its captured bbox: ring + odometer.
                Hidden until the hover so the establishing view never shows "00". */}
            <div
              style={{
                position: 'absolute',
                left: 1156,
                top: 22,
                width: 122,
                height: 40,
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'flex-end',
                gap: 9,
                opacity: interpolate(frame, [56, 62], [0, 1], clamp),
              }}
            >
              <svg
                width={28}
                height={28}
                viewBox="0 0 28 28"
                style={{
                  transform: 'rotate(-90deg)',
                  filter: ringPulse > 0.01 ? `drop-shadow(0 0 ${7 * ringPulse}px rgba(103,232,249,${0.75 * ringPulse}))` : undefined,
                }}
              >
                <circle cx={14} cy={14} r={ringR} fill="none" stroke="rgba(255,255,255,.09)" strokeWidth={2.6} />
                <circle
                  cx={14}
                  cy={14}
                  r={ringR}
                  fill="none"
                  stroke={T.cyan}
                  strokeWidth={2.6}
                  strokeLinecap="round"
                  strokeDasharray={ringC}
                  strokeDashoffset={ringC * (1 - 0.87 * countT)}
                />
              </svg>
              <div style={{ filter: 'drop-shadow(0 0 9px rgba(103,232,249,.5))', fontWeight: 600, fontFamily: FONT }}>
                <DigitRoll value="87" delay={64} fontSize={17} color={T.cyan} />
              </div>
            </div>

            {/* cyan spark burst when 87 lands (deterministic fan) */}
            {burstT > 0 && burstT < 1
              ? SPARKS.map((s, i) => (
                  <div
                    key={i}
                    style={{
                      position: 'absolute',
                      left: 1233 + Math.cos(s.a) * s.d * burstT,
                      top: 42 + Math.sin(s.a) * s.d * burstT,
                      width: 3.5,
                      height: 3.5,
                      borderRadius: '50%',
                      background: T.cyan,
                      opacity: 1 - burstT,
                      transform: `scale(${1 - 0.7 * burstT})`,
                      boxShadow: '0 0 6px rgba(103,232,249,.8)',
                    }}
                  />
                ))
              : null}

            {/* perimeter beam: accent edge + pale core, two laps */}
            {(beam1On || beam2On) && lift > 0.4 ? (
              <svg
                width={bw}
                height={bh}
                viewBox={`0 0 ${bw} ${bh}`}
                style={{
                  position: 'absolute',
                  left: -3,
                  top: -3,
                  overflow: 'visible',
                  opacity: beam1On ? 1 : 0.6,
                  filter: `drop-shadow(0 0 6px ${T.accent}) drop-shadow(0 0 16px rgba(139,155,255,0.45))`,
                }}
              >
                <rect
                  x={2} y={2} width={bw - 4} height={bh - 4} rx={RADIUS} fill="none"
                  stroke={T.accent} strokeWidth={beam1On ? 4.5 : 3} strokeLinecap="round"
                  pathLength={1} strokeDasharray="0.14 1" strokeDashoffset={-(beam1On ? beam1 : beam2)}
                />
                <rect
                  x={2} y={2} width={bw - 4} height={bh - 4} rx={RADIUS} fill="none"
                  stroke="rgba(233,236,245,0.95)" strokeWidth={beam1On ? 2.2 : 1.5} strokeLinecap="round"
                  pathLength={1} strokeDasharray="0.14 1" strokeDashoffset={-(beam1On ? beam1 : beam2)}
                />
              </svg>
            ) : null}
            {beamTrail > 0.01 ? (
              <div
                style={{
                  position: 'absolute',
                  inset: -3,
                  borderRadius: RADIUS + 3,
                  border: `1.5px solid ${T.accent}`,
                  opacity: beamTrail,
                }}
              />
            ) : null}
          </div>

          {/* 3D annotation living in the same camera space (C3) */}
          {noteVis > 0.01 ? (
            <div style={{ transformStyle: 'preserve-3d', pointerEvents: 'none' }}>
              <div
                style={{
                  position: 'absolute',
                  left: 420,
                  top: 360,
                  width: 620,
                  height: 80,
                  transform: 'translateZ(2px)',
                  background: 'radial-gradient(ellipse at 50% 50%, rgba(0,0,0,0.6), transparent 70%)',
                  filter: 'blur(14px)',
                  opacity: 0.6 * noteVis,
                }}
              />
              <div
                style={{
                  position: 'absolute',
                  left: 410,
                  top: 326,
                  width: 760,
                  transform: `translateZ(${noteZ}px) translateY(${(1 - noteIn) * 22}px)`,
                  opacity: noteVis,
                  filter: `blur(${(1 - noteIn) * 4}px)`,
                  textShadow: '0 2px 26px rgba(3,5,11,0.95), 0 0 8px rgba(3,5,11,0.8)',
                }}
              >
                <div style={{ fontSize: 33, fontWeight: 600, color: T.text, letterSpacing: '-0.015em', lineHeight: 1.3 }}>
                  resume + referral paths + coaching,
                </div>
                <div style={{ position: 'relative', display: 'inline-block', marginTop: 4 }}>
                  <div
                    style={{
                      position: 'absolute',
                      left: -6,
                      top: '10%',
                      bottom: '2%',
                      width: `calc(${hl} * (100% + 12px))`,
                      background: 'rgba(139,155,255,0.28)',
                      borderRadius: 5,
                    }}
                  />
                  <div style={{ position: 'relative', fontSize: 33, fontWeight: 600, color: T.accent, letterSpacing: '-0.015em' }}>
                    ready.
                  </div>
                </div>
              </div>
            </div>
          ) : null}
        </div>
      </PageCam>

      {/* roving / locking spotlight + outside dim (screen space) */}
      <AbsoluteFill
        style={{
          background: `radial-gradient(${poolRx}px ${poolRy}px at ${spotX}% ${spotY}%, rgba(190,205,255,0.16), rgba(190,205,255,0.05) 45%, rgba(3,5,11,${vignette * spotOn}) 100%)`,
          opacity: spotOn,
          pointerEvents: 'none',
        }}
      />

      <Caption text="ranked by fit — every score explains itself" duration={DUR} />
    </AbsoluteFill>
  );
};
