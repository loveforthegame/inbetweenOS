// The hunt while it is running: the coffee clip, a real clock, per board progress,
// and a way to stop it. Used by the first hunt in setup and by Hunt now on Today, so
// the two screens can never drift into telling different stories about the same run.
//
// Every line on screen comes from /api/hunt/progress, which the hunt itself writes as
// each piece of work finishes. Nothing here is a timer pretending to be progress.
import { api } from '../api.js';
import { rm } from './motion.js';
import { esc } from './ui.js';

const CHK = '<svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3.4" stroke-linecap="round" stroke-linejoin="round"><path d="M4 12.5 9.5 18 20 6.5"/></svg>';

export function clock(seconds) {
  const s = Math.max(0, Math.round(seconds || 0));
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;
}

/** The taped frame, the clock, and the stop button. `logos` is the source rows' HTML. */
export function stageHTML() {
  return `<div class="coffee" id="coffee">
    <span class="tape tl"></span><span class="tape tr"></span>
    <div class="stage">
      <video id="coffee-vid" muted loop playsinline preload="auto" src="/static/promo/coffee.mp4"></video>
      <div class="over">
        <b>Go and make a coffee.</b>
        <small id="hunt-doing">It is reading real job boards right now, from your machine.</small>
      </div>
    </div>
    <div class="clockbar">
      <span class="clock" id="hunt-clock">0:00</span>
      <span class="phase" id="hunt-phase">It stops itself at four minutes.</span>
      <button class="btn btn-ghost" id="hunt-stop">Stop the hunt</button>
    </div>
  </div>`;
}

// What each phase is doing, in the order the hunt does it.
const PHASES = {
  starting: 'Getting your boards ready.',
  fetching: 'Reading the boards you switched on.',
  reading: 'Opening the ads that arrived without one.',
  filtering: 'Checking every job against your chips.',
  scoring: 'Scoring what got through.',
  done: 'Done.',
};

function rowState(row) {
  if (!row) return 'queued';
  if (row.state === 'scanning') {
    if (row.searches) return `reading, search ${row.searches_done || 0} of ${row.searches}`;
    return 'reading now';
  }
  if (row.state === 'stopped') return 'not started';
  if (row.state === 'done') {
    if (row.status === 'failed') return 'unavailable';
    if (!row.fetched) return 'nothing found';
    if (row.status === 'partial') return `${row.fetched} found, some boards did not answer`;
    return `${CHK} ${row.fetched} found`;
  }
  return 'queued';
}

function paintRow(el, row) {
  if (!el) return;
  const st = el.querySelector('.st');
  if (!st) return;
  const state = row && row.state;
  el.classList.toggle('at-work', state === 'scanning');
  st.classList.toggle('done', state === 'done' && row.status === 'ok' && !!row.fetched);
  st.style.color = state === 'done' && (row.status === 'failed' || row.status === 'partial')
    ? 'var(--pink)' : '';
  st.style.opacity = state === 'done' && !row.fetched ? '.6' : '';
  st.innerHTML = state === 'scanning'
    ? `<span class="spin"></span> ${esc(rowState(row))}`
    : rowState(row);
  if (row && row.note) st.title = row.note;
}

/**
 * Start the live view. Returns a function that stops the polling.
 * `onStopped` is called once the user's stop request has been accepted.
 */
export function startHuntLive({ onStopped } = {}) {
  const box = document.getElementById('coffee');
  const video = document.getElementById('coffee-vid');
  // Same honesty as the welcome reel: the clip only takes over once the file can
  // really play, and a missing or unplayable file leaves the words behind, not a hole.
  if (video) {
    if (rm) {
      video.remove();
    } else {
      video.addEventListener('canplaythrough', () => {
        if (box) box.classList.add('live');
        video.play().catch(() => {});
      }, { once: true });
      video.addEventListener('error', () => video.remove(), { once: true });
    }
  }

  const stopBtn = document.getElementById('hunt-stop');
  if (stopBtn) {
    stopBtn.onclick = async () => {
      stopBtn.disabled = true;
      stopBtn.textContent = 'Stopping';
      try {
        await api.post('/api/hunt/cancel');
      } catch {
        // The hunt may have finished between the click and the request. Nothing to say.
      }
      const phase = document.getElementById('hunt-phase');
      if (phase) phase.textContent = 'Stopping. It keeps every job it has already found.';
      if (onStopped) onStopped();
    };
  }

  let alive = true;
  const started = Date.now();
  const tick = setInterval(() => {
    const el = document.getElementById('hunt-clock');
    if (el) el.textContent = clock((Date.now() - started) / 1000);
  }, 250);

  const poll = async () => {
    while (alive) {
      try {
        const p = await api.get('/api/hunt/progress');
        if (!alive) return;
        const el = document.getElementById('hunt-clock');
        if (el && p.elapsed) el.textContent = clock(p.elapsed);
        const doing = document.getElementById('hunt-doing');
        if (doing && PHASES[p.phase]) doing.textContent = PHASES[p.phase];
        (p.sources || []).forEach((row) => {
          paintRow(document.querySelector(`[data-source="${row.key}"]`), row);
        });
      } catch {
        // A poll that fails changes nothing on screen. The hunt itself is the one
        // request whose failure the user hears about.
      }
      await new Promise((r) => setTimeout(r, 1000));
    }
  };
  poll();

  return () => {
    alive = false;
    clearInterval(tick);
  };
}
