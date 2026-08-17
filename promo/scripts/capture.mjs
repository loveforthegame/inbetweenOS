// capture.mjs — Job Seeker OS promo texture capture (adapted from
// video-shotcraft assets/scripts/capture-template.mjs).
// Produces: full-page 2x textures, 3x element cutouts, layout.json.
// Demo data is fictional by design (confirmed in the brief) — safe to show.
import puppeteer from 'puppeteer';
import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';

const BASE = 'http://localhost:8765/demo_v0.html';
const here = path.dirname(fileURLToPath(import.meta.url));
const outDir = path.resolve(here, '../public/textures/live');
const layoutPath = path.resolve(here, '../src/live-layout.json');
fs.mkdirSync(outDir, { recursive: true });

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const layout = { pageW: 1920 };

const browser = await puppeteer.launch();

const pageBox = (el) =>
  el.evaluate((e) => {
    const r = e.getBoundingClientRect();
    return { x: r.x + window.scrollX, y: r.y + window.scrollY, w: r.width, h: r.height };
  });

async function newPage(dsf) {
  const page = await browser.newPage();
  await page.setViewport({ width: 1920, height: 1080, deviceScaleFactor: dsf });
  await page.goto(BASE, { waitUntil: 'networkidle0' });
  await page.evaluate(() => {
    document.getElementById('demo-bar').style.display = 'none'; // not part of the product story
    // The demo's ycombinator base64 asset is corrupt (truncated PNG — renders as
    // a blank white square). Repair with a clean inline YC mark matching the
    // product's intent. Product bug reported separately.
    const YC =
      'data:image/svg+xml;utf8,' +
      encodeURIComponent(
        '<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64"><rect width="64" height="64" fill="#FB651E"/><text x="32" y="47" font-family="Arial,sans-serif" font-size="42" font-weight="700" text-anchor="middle" fill="#fff">Y</text></svg>'
      );
    LOGOS.ycombinator = YC;
    document.querySelectorAll('img[data-logo="ycombinator"]').forEach((im) => (im.src = YC));
    return document.fonts.ready;
  });
  await sleep(600);
  return page;
}

// ---------- PASS A: Today app (Returning), DSF 2 full pages ----------
{
  const page = await newPage(2);
  await page.evaluate(() => document.getElementById('d-return').click());
  await sleep(1800); // count-up + ring + chip shimmer settle
  const entry = { pageH: await page.evaluate(() => document.documentElement.scrollHeight) };
  layout.today = entry;

  // record bboxes before any mutation
  entry.heroRow = await pageBox((await page.$$('#queue .job'))[0]);
  entry.heroScore = await pageBox(await page.$('#queue .job .score'));
  entry.heroScoreNum = await pageBox(await page.$('#queue .job .score b'));
  entry.cmd = await pageBox(await page.$('#scr-today .cmd'));
  entry.chipsRow = await pageBox(await page.$('#active-chips'));

  await page.screenshot({ path: `${outDir}/today-full.png`, fullPage: true });
  console.log('today-full', entry.pageH);

  // backplate: hero row hidden (keeps layout space) for the levitation shot
  await page.evaluate(() => {
    document.querySelectorAll('#queue .job')[0].style.visibility = 'hidden';
  });
  await page.screenshot({ path: `${outDir}/today-heroless.png`, fullPage: true });
  console.log('today-heroless');
  await page.close();
}

// ---------- PASS B: Today app (Returning), DSF 3 element cutouts ----------
{
  const page = await newPage(3);
  await page.evaluate(() => document.getElementById('d-return').click());
  await sleep(1800);

  // cmd bar with the placeholder cleared (we type our own goal over it)
  await page.evaluate(() => {
    const inp = document.querySelector('#scr-today .cmd input');
    inp.placeholder = '';
    inp.value = '';
  });
  const cmd = await page.$('#scr-today .cmd');
  await cmd.screenshot({ path: `${outDir}/cmd.png` });
  layout.cmdBox = await pageBox(cmd);
  // bbox of the Compile button inside the bar (ripple anchor)
  layout.compileBtn = await pageBox(await page.$('#scr-today .cmd .btn-hero'));
  console.log('cmd + compile btn');

  // the five compiled chips (shimmer class removed → clean state)
  await page.evaluate(() => {
    document.querySelectorAll('#active-chips .chip').forEach((c) => c.classList.remove('shimmer'));
  });
  const chips = await page.$$('#active-chips .chip');
  layout.chips = [];
  for (let i = 0; i < chips.length; i++) {
    await chips[i].screenshot({ path: `${outDir}/chip${i + 1}.png` });
    layout.chips.push(await pageBox(chips[i]));
  }
  console.log('chips', chips.length);

  // hero row (Razorpay) at 3x with the score cluster hidden — the score is
  // rebuilt live in Remotion (ring + DigitRoll) at its recorded bbox
  await page.evaluate(() => {
    const row = document.querySelectorAll('#queue .job')[0];
    row.querySelector('.score').style.visibility = 'hidden';
    row.style.background = 'rgba(255,255,255,0.03)'; // read as a card when levitating
    row.style.borderRadius = '10px';
  });
  const hero = (await page.$$('#queue .job'))[0];
  await hero.screenshot({ path: `${outDir}/hero-row.png` });
  console.log('hero-row');
  await page.close();
}

// ---------- PASS C: onboarding scan step, DSF 3 ----------
{
  const page = await newPage(3);
  // deterministic step-through: wait for the next button to be enabled, then
  // DOM-click it (blind sleeps raced the onboarding timers)
  const nextStep = async () => {
    await page.waitForFunction(
      () => {
        const b = document.getElementById('ob-next');
        return b && !b.disabled;
      },
      { timeout: 15000 }
    );
    await page.evaluate(() => document.getElementById('ob-next').click());
    await sleep(300);
  };
  await nextStep(); // welcome -> profile
  await nextStep(); // profile -> KB
  await nextStep(); // KB -> goal (waits for parse rows to enable next)
  await nextStep(); // goal -> scan (waits for typing + chips to enable next)
  await page.waitForFunction(() => document.querySelectorAll('.scan-row .st.done').length === 4, {
    timeout: 15000,
  });
  await sleep(400);
  const rows = await page.$$('.scan-row');
  if (rows.length !== 4) throw new Error(`expected 4 scan rows, got ${rows.length}`);
  layout.scan = { rows: [], sts: [] };
  // status pills first (visible), then row bodies with status hidden
  for (let i = 0; i < rows.length; i++) {
    const st = await rows[i].$('.st');
    layout.scan.sts.push(await pageBox(st));
    await st.screenshot({ path: `${outDir}/scan-st${i + 1}.png` });
  }
  await page.evaluate(() => {
    document.querySelectorAll('.scan-row .st').forEach((e) => (e.style.visibility = 'hidden'));
  });
  for (let i = 0; i < rows.length; i++) {
    layout.scan.rows.push(await pageBox(rows[i]));
    await rows[i].screenshot({ path: `${outDir}/scan-row${i + 1}.png` });
  }
  console.log('scan rows', rows.length);
  await page.close();
}

fs.writeFileSync(layoutPath, JSON.stringify(layout, null, 1));
console.log('wrote', layoutPath);
await browser.close();
