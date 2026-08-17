# PM translations — Job Seeker OS promo video

- What this folder is: a small video factory that renders a 15-second product film from code, the same way a website renders a page.
- Remotion: the tool that turns React code into video frames — every frame is just the page drawn at a specific time, so renders are identical every run.
- capture.mjs: a robot browser that opens the live demo, screenshots the real UI pieces (chips, rows, the whole Today page), and writes down where each piece sits.
- live-layout.json: the map of those positions, so the video can put real screenshots back exactly where they belong.
- PageCam: a virtual camera that flies over the page screenshot in 3D (zoom, tilt) without blurring the text.
- DigitRoll: the odometer that rolls the score up to 87.
- The audio folder: licensed sound effects copied from the video-shotcraft kit; each is pinned to an exact frame in Main.tsx.
- Output: out/jobseeker-os-promo.mp4 — 1920x1080, 15 seconds, ~1.8MB, plays anywhere (standard H.264).
- To re-render after a change: `npx remotion render src/index.ts Promo out/jobseeker-os-promo.mp4 --crf 23 --color-space=bt709`.
