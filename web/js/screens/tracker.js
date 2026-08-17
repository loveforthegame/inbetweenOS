// The tracker. Four columns, drag to move, one bump ever, reply rates from your own
// timestamps, and a paste box that classifies without moving anything.
import { api } from '../api.js';
import { LOGOS } from '../assets/logos.js';
import { copyText, emptyHTML, errorHTML, esc, loadingHTML, toast } from '../components/ui.js';
import { go } from '../router.js';

let board = null;
let dragged = null;
const COLUMN_KEYS = ['applied', 'talks', 'interview', 'offer'];

function rateHTML(r) {
  if (r.rate === null) {
    return `<div class="rate"><div class="num" style="opacity:.35">-</div><div>${esc(r.label)}</div>
      <small>${esc(r.note)}</small></div>`;
  }
  const tone = r.rate >= 35 ? ' good' : r.rate < 15 ? ' bad' : '';
  return `<div class="rate"><div class="num${tone}">${r.rate}%</div><div>${esc(r.label)}</div>
    <small>${esc(r.note)}${r.median_days !== null ? ` · median ${r.median_days} days` : ''}</small></div>`;
}

function cardHTML(c) {
  const logo = c.logo && LOGOS[c.logo] ? `<img src="${LOGOS[c.logo]}" alt="">` : '';
  const cls = c.bump.due ? ' bump' : c.status === 'offer' ? ' won' : '';
  const badge = c.bump.due
    ? `<span class="tag warn">${esc(c.bump.note)}</span><button data-bump="${c.id}" style="text-decoration:underline;text-decoration-style:dashed;font-size:10px">Review bump</button>`
    : `<span>${esc(c.bump.note)}</span>`;
  // Drag is a mouse gesture. The board is also the only way to change a status, so it
  // carries a keyboard path: focus a card, left and right arrows move it. Same PATCH.
  const idx = COLUMN_KEYS.indexOf(c.status);
  return `<div class="kcard${cls}" draggable="true" data-card="${c.id}" data-version="${c.version}"
      tabindex="0" role="listitem"
      aria-label="${esc(c.title)} at ${esc(c.company)}, in ${esc(c.status)}. Use the left and right arrow keys to move it."
      data-col-index="${idx}">
    <header>${logo}<b>${esc(c.title)}</b></header>
    <div class="co-line">${esc(c.company)} · ${esc(c.channel_note)}</div>
    <footer>${badge}
      ${c.job_id ? `<button data-open-job="${c.job_id}" style="text-decoration:underline;text-decoration-style:dashed;font-size:10px">Open kit</button>` : ''}
      <button data-remove="${c.id}" style="text-decoration:underline;text-decoration-style:dashed;font-size:10px;opacity:.6">Remove</button>
    </footer>
  </div>`;
}

function screen(b) {
  const empty = b.total === 0;
  return `<h2 class="page-h">Tracker</h2>
    <p class="page-sub">Drag cards as things move. One bump ever, at most 200 characters, after 4 to 5 quiet days. Reply rates come from your own timestamps.</p>
    <div class="rates">${b.rates.map(rateHTML).join('')}</div>
    ${empty ? emptyHTML(
      'Nothing logged yet.',
      'Open a role from Today, apply on the real form, then log it here. The reply clock starts when you do.',
      'Back to Today', 'to-today') : ''}
    <div class="board" id="board">
      ${b.columns.map((col) => `<div class="col" data-col="${col.key}" role="list" aria-label="${esc(col.label)}">
        <div class="col-h"><span class="lbl">${esc(col.label)}</span><span class="n">${col.count}</span></div>
        ${col.cards.map(cardHTML).join('')}
      </div>`).join('')}
    </div>
    <details class="drawer" id="paste-drawer">
      <summary><span class="caretmark">›</span> Paste a reply to classify it</summary>
      <div class="drawer-body paste">
        <textarea id="reply-text" aria-label="Paste a reply"
          placeholder="Paste any employer email. It gets classified: interview invite, rejection, or a more-info ask, and a card move is suggested. Nothing moves without your click."></textarea>
        <footer><small>classification is a suggestion: you confirm every move</small>
          <button class="btn" id="classify">Classify</button></footer>
        <div id="reply-result"></div>
      </div>
    </details>
    <div id="bump-box"></div>`;
}

function refreshCounts() {
  document.querySelectorAll('.col').forEach((col) => {
    col.querySelector('.n').textContent = col.querySelectorAll('.kcard').length;
  });
}

async function moveCard(card, toKey) {
  const from = card.parentElement;
  const col = document.querySelector(`.col[data-col="${toKey}"]`);
  if (!col || col === from) return;
  col.appendChild(card);
  refreshCounts();
  try {
    await api.patch('/api/applications/' + card.dataset.card, {
      status: toKey, version: Number(card.dataset.version),
    });
    await renderTracker();
    const again = document.querySelector(`.kcard[data-card="${card.dataset.card}"]`);
    if (again) again.focus();
  } catch (err) {
    // The move did not land, so the card goes back. The board never shows a state
    // the database does not have.
    from.appendChild(card);
    refreshCounts();
    toast(err.message);
  }
}

function wireDrag() {
  document.querySelectorAll('.kcard').forEach((c) => {
    c.addEventListener('dragstart', () => { dragged = c; c.classList.add('drag'); });
    c.addEventListener('dragend', () => { c.classList.remove('drag'); dragged = null; });
    c.addEventListener('keydown', (e) => {
      const i = Number(c.dataset.colIndex);
      if (e.key === 'ArrowRight' && i < COLUMN_KEYS.length - 1) {
        e.preventDefault();
        moveCard(c, COLUMN_KEYS[i + 1]);
      } else if (e.key === 'ArrowLeft' && i > 0) {
        e.preventDefault();
        moveCard(c, COLUMN_KEYS[i - 1]);
      }
    });
  });
  document.querySelectorAll('.col').forEach((col) => {
    col.addEventListener('dragover', (e) => { e.preventDefault(); col.classList.add('over'); });
    col.addEventListener('dragleave', () => col.classList.remove('over'));
    col.addEventListener('drop', async (e) => {
      e.preventDefault();
      col.classList.remove('over');
      if (!dragged) return;
      await moveCard(dragged, col.dataset.col);
    });
  });
}

async function showBump(id) {
  const box = document.getElementById('bump-box');
  box.innerHTML = loadingHTML('Drafting your one follow-up');
  try {
    const d = await api.get(`/api/applications/${id}/bump`);
    box.innerHTML = `<div class="card slate" style="margin-top:20px;max-width:620px">
      <span class="sec-h sm">Your one bump</span>
      <div class="opener" style="margin-top:12px">${esc(d.text)}
        <footer><small>${d.chars} of ${d.limit} characters · ${esc(d.note)}</small>
          <button class="btn" id="copy-bump" style="min-height:24px;padding:2px 10px">Copy</button></footer>
      </div>
      ${d.to ? `<p class="ob-note">To ${esc(d.to)}</p>` : '<p class="ob-note">No address on file for this one. Copy it and send from wherever you have been talking.</p>'}
      <div style="display:flex;gap:8px;margin-top:12px">
        <button class="btn btn-hero" id="mark-bump">I sent it</button>
        <button class="btn btn-ghost" id="close-bump">Close</button>
      </div>
      <p class="why" style="margin-top:8px">Marking it sent is what makes the one-bump rule hold. This app cannot send it for you.</p>
    </div>`;
    document.getElementById('copy-bump').onclick = async () => { await copyText(d.text); toast('Copied.'); };
    document.getElementById('close-bump').onclick = () => { box.innerHTML = ''; };
    document.getElementById('mark-bump').onclick = async () => {
      await api.post(`/api/applications/${id}/bump`, { text: d.text });
      box.innerHTML = '';
      toast('Recorded. That was your only one.');
      await renderTracker();
    };
  } catch (err) {
    box.innerHTML = errorHTML(err.message);
  }
}

async function classify() {
  const text = document.getElementById('reply-text').value.trim();
  const out = document.getElementById('reply-result');
  if (!text) { toast('Paste the email first.'); return; }
  out.innerHTML = loadingHTML('Reading it');
  try {
    const r = await api.post('/api/tracker/classify', { text });
    const label = { interview: 'an interview invite', offer: 'an offer', rejection: 'a rejection', more_info: 'a request for more', acknowledgement: 'an acknowledgement', unclear: 'not clear enough to call' }[r.label];
    out.innerHTML = `<div class="nudge" role="status">
      <p><b>This reads like ${esc(label)}.</b> ${r.quote ? `“${esc(r.quote)}”` : ''}
        <br><small style="opacity:.7">${esc(r.how)} ${esc(r.note)}</small></p>
      ${r.proposal ? `<span class="acts">
        <button data-act="yes">Move ${esc(r.proposal.company)} to ${esc(r.proposal.to_status)}</button>
        <button data-act="no">Not now</button></span>` : ''}
    </div>`;
    if (r.proposal) {
      out.querySelector('[data-act="yes"]').onclick = async () => {
        try {
          await api.post('/api/tracker/accept', {
            application_id: r.proposal.application_id,
            status: r.proposal.to_status,
            version: r.proposal.version,
            reply: r.proposal.reply,
          });
        } catch (err) { toast(err.message); return; }
        out.innerHTML = '';
        document.getElementById('reply-text').value = '';
        await renderTracker();
      };
      out.querySelector('[data-act="no"]').onclick = () => { out.innerHTML = ''; };
    }
  } catch (err) {
    out.innerHTML = errorHTML(err.message);
  }
}

export async function renderTracker() {
  const host = document.getElementById('scr-tracker');
  host.innerHTML = loadingHTML('Reading your board');
  try {
    board = await api.get('/api/tracker');
  } catch (err) {
    host.innerHTML = errorHTML(err.message, 'tracker-retry');
    const b = document.getElementById('tracker-retry');
    if (b) b.onclick = renderTracker;
    return;
  }
  host.innerHTML = screen(board);
  wireDrag();

  const toToday = document.getElementById('to-today');
  if (toToday) toToday.onclick = () => go('#/today');
  document.getElementById('classify').onclick = classify;
  host.querySelectorAll('[data-bump]').forEach((b) => (b.onclick = () => showBump(b.dataset.bump)));
  host.querySelectorAll('[data-open-job]').forEach((b) => (b.onclick = () => go('#/job/' + b.dataset.openJob)));
  host.querySelectorAll('[data-remove]').forEach((b) => (b.onclick = async () => {
    try {
      await api.del('/api/applications/' + b.dataset.remove);
    } catch (err) { toast(err.message); return; }
    await renderTracker();
  }));
}
