// Shared UI primitives ported from the demo: the score ring, the count-up, the spark
// burst at 85+, the proposing nudge, the switch, and the states every screen needs.
import { rm } from './motion.js';

export function esc(s) {
  return String(s == null ? '' : s).replace(/[&<>"']/g, (c) =>
    ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
}

export function ringSVG(score) {
  const r = 9.5, c = 2 * Math.PI * r;
  const hot = score >= 85;
  return `<span class="ring"><svg width="24" height="24" viewBox="0 0 24 24" style="transform:rotate(-90deg)">
    <circle cx="12" cy="12" r="${r}" fill="none" stroke="rgba(26,26,26,.14)" stroke-width="2.4"/>
    <circle class="arc" cx="12" cy="12" r="${r}" fill="none" stroke="${hot ? 'var(--teal)' : 'var(--ink)'}" stroke-width="2.4"
      stroke-linecap="round" stroke-dasharray="${c}" stroke-dashoffset="${c}" data-off="${c * (1 - score / 100)}"/>
  </svg></span>`;
}

export function burst(el) {
  if (rm) return;
  for (let i = 0; i < 9; i++) {
    const s = document.createElement('i');
    s.className = 'spark';
    const a = (i / 9) * Math.PI * 2, d = 16 + Math.random() * 10;
    s.style.setProperty('--dx', Math.cos(a) * d + 'px');
    s.style.setProperty('--dy', Math.sin(a) * d + 'px');
    el.appendChild(s);
    setTimeout(() => s.remove(), 750);
  }
  const ring = el.querySelector('.ring');
  if (ring) { ring.classList.add('pulse'); setTimeout(() => ring.classList.remove('pulse'), 1100); }
}

export function animateCounts(scope) {
  const root = scope || document;
  root.querySelectorAll('.cnt').forEach((el) => {
    const n = +el.dataset.n;
    if (rm) {
      el.textContent = n;
      const sc0 = el.closest('.score');
      if (sc0 && +sc0.dataset.score >= 85) burst(sc0);
      return;
    }
    let t0 = null;
    function step(ts) {
      if (!t0) t0 = ts;
      const p = Math.min((ts - t0) / 700, 1);
      el.textContent = Math.round(n * (1 - Math.pow(1 - p, 3)));
      if (p < 1) requestAnimationFrame(step);
      else {
        const sc = el.closest('.score');
        if (sc && (+sc.dataset.score >= 85 || sc.classList.contains('hot'))) burst(sc);
      }
    }
    requestAnimationFrame(step);
  });
  root.querySelectorAll('.arc').forEach((a) => {
    a.style.transition = rm ? 'none' : 'stroke-dashoffset .8s cubic-bezier(.22,.9,.35,1)';
    requestAnimationFrame(() => (a.style.strokeDashoffset = a.dataset.off));
  });
}

// Every nudge PROPOSES. None execute (hard rule 1). Decline is the same size and
// weight as accept, no urgency colour, no guilt copy.
export function nudge(slot, text, acceptLabel, onAccept) {
  const host = typeof slot === 'string' ? document.getElementById(slot) : slot;
  if (!host || host.dataset.dismissed === '1') return;
  host.innerHTML = `<div class="nudge" role="status">
    <p>${text}</p>
    <span class="acts"><button data-act="yes">${esc(acceptLabel)}</button><button data-act="no">Not now</button></span>
  </div>`;
  host.querySelector('[data-act="yes"]').onclick = () => { host.innerHTML = ''; if (onAccept) onAccept(); };
  host.querySelector('[data-act="no"]').onclick = () => { host.innerHTML = ''; host.dataset.dismissed = '1'; };
}

export function switchHTML(on, label, id) {
  return `<button class="switch${on ? ' on' : ''}" role="switch" aria-checked="${on}" aria-label="${esc(label)}"${id ? ` id="${id}"` : ''}></button>`;
}

export function wireSwitches(scope, onToggle) {
  (scope || document).querySelectorAll('.switch').forEach((s) => {
    if (s.dataset.wired === '1') return;
    s.dataset.wired = '1';
    s.addEventListener('click', function () {
      this.classList.toggle('on');
      const on = this.classList.contains('on');
      this.setAttribute('aria-checked', String(on));
      if (onToggle) onToggle(this, on);
    });
  });
}

// B9: real loading, empty and error states on every screen. A spinner that never
// resolves is the thing this product is not allowed to do.
//
// It is also the thing you have to be able to SEE. This used to be one line of small
// grey text with a 10px dot, so a CV that takes twenty seconds to write looked like a
// button that had done nothing at all. Now: the work named in the present tense, a
// moving bar, and a second line saying what is happening while you wait.
export function loadingHTML(what, sub) {
  return `<div class="state-box busy" role="status" aria-live="polite">
    <div class="head"><span class="spin"></span> ${esc(what)}</div>
    ${sub ? `<p>${esc(sub)}</p>` : ''}
    <div class="bar"><i></i></div>
  </div>`;
}

export function emptyHTML(title, body, actionLabel, actionId) {
  return `<div class="state-box empty">
    <b>${esc(title)}</b>
    <p>${esc(body)}</p>
    ${actionLabel ? `<button class="btn btn-hero" id="${actionId}">${esc(actionLabel)}</button>` : ''}
  </div>`;
}

export function errorHTML(message, retryId) {
  return `<div class="state-box err" role="alert">
    <b>That did not work.</b>
    <p>${esc(message)}</p>
    ${retryId ? `<button class="btn" id="${retryId}">Try again</button>` : ''}
  </div>`;
}

export async function render(host, load, draw) {
  const el = typeof host === 'string' ? document.getElementById(host) : host;
  if (!el) return;
  el.innerHTML = loadingHTML('Reading your own data');
  try {
    const data = await load();
    el.innerHTML = '';
    await draw(el, data);
  } catch (err) {
    el.innerHTML = errorHTML(err.message || String(err), 'retry-' + el.id);
    const btn = el.querySelector('#retry-' + el.id);
    if (btn) btn.onclick = () => render(el, load, draw);
  }
}

export function toast(text) {
  let host = document.getElementById('toast-host');
  if (!host) {
    host = document.createElement('div');
    host.id = 'toast-host';
    document.body.appendChild(host);
  }
  const t = document.createElement('div');
  t.className = 'toast';
  t.setAttribute('role', 'status');
  t.textContent = text;
  host.appendChild(t);
  setTimeout(() => t.remove(), 3200);
}

export async function copyText(text) {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch {
    const ta = document.createElement('textarea');
    ta.value = text;
    ta.style.position = 'fixed';
    ta.style.opacity = '0';
    document.body.appendChild(ta);
    ta.select();
    const ok = document.execCommand('copy');
    ta.remove();
    return ok;
  }
}
