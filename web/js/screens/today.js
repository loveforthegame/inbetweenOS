// Today: the command bar, the chips, ONE ranked queue, the filtered drawer,
// the morning digest, the due line, the sources card.
import { api } from '../api.js';
import { LOGOS } from '../assets/logos.js';
import { stageHTML, startHuntLive } from '../components/hunt_live.js';
import {
  animateCounts, emptyHTML, errorHTML, esc, loadingHTML, ringSVG, toast,
} from '../components/ui.js';
import { go } from '../router.js';

let data = null;

const logoImg = (key, cls = 'lg') =>
  key && LOGOS[key] ? `<img class="${cls}" src="${LOGOS[key]}" alt="">` : '';

function chipHTML(c) {
  return `<span class="chip pop" data-chip="${c.id}">${esc(c.kind)}: <b>${esc(c.label)}</b>
    <button class="x" aria-label="remove ${esc(c.kind)}" data-remove="${c.id}">✕</button></span>`;
}

function jobRow(j, i) {
  const hot = j.score !== null && j.score >= 85;
  return `<article class="job" style="transition-delay:${i * 60}ms" data-job="${j.id}" tabindex="0"
      role="button" aria-label="${esc(j.title)} at ${esc(j.company)}, fit ${j.score ?? 'not scored'}">
    <div class="co">${logoImg(j.logo, '') || `<span style="font-size:11px;font-weight:700">${esc((j.company || '?')[0])}</span>`}</div>
    <div class="t">
      <h4>${esc(j.title)}${j.is_startup ? ' <span class="tag info">startup</span>' : ''}</h4>
      <div class="meta">${esc(j.company)} · ${esc(j.location)} · ${esc(j.pay)} ·
        <span class="age${j.stale ? ' stale' : ''}">${esc(j.posted || 'date not stated')}</span> ·
        ${logoImg(j.source_logo)}
        <a href="${esc(j.source_url)}" target="_blank" rel="noopener" data-stop>${esc(j.source)} ↗</a>
        ${j.apply_url ? `<a href="${esc(j.apply_url)}" target="_blank" rel="noopener" data-stop>apply ↗</a>` : ''}
      </div>
      <div class="why"><span class="hl">${esc(j.why || 'here because: it survived every filter you set')}</span></div>
    </div>
    <div class="score${hot ? ' hot' : ''}" data-score="${j.score ?? 0}" title="${esc(j.factors_summary)}">
      ${j.score === null ? '<b style="font-size:11px;opacity:.6">not scored</b>' : ringSVG(j.score) + `<b class="cnt" data-n="${j.score}">0</b>`}
    </div>
  </article>`;
}

function filteredHTML(rows) {
  if (!rows.length) {
    return `<p class="drawer-note">Nothing was filtered this hunt. When something is, the reason lands here.</p>`;
  }
  return `<p class="drawer-note">Nothing is dropped quietly. Unhide any of these to put it back in the queue.</p>`
    + rows.map((f) => `<div class="rail-row">
        <b>${esc(f.company)}</b>
        <span>${esc(f.title)} · ${esc(f.reason)}</span>
        <button data-unhide="${f.id}">unhide</button>
      </div>`).join('');
}

function sourcesHTML(sources, lastHunt) {
  const when = lastHunt ? new Date(lastHunt).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : null;
  return `<span class="sec-h sm">Sources</span>
    <div class="lib-sub" style="margin:6px 0 8px">${when ? `last hunt ${esc(when)}` : 'never hunted'}</div>
    ${sources.map((s) => {
      // A green dot has to mean every board in the group answered. A group where one
      // refused reads amber and says which one, rather than showing a kept count.
      const dot = s.status === 'failed' ? 'var(--pink)'
        : s.status === 'partial' ? 'var(--yellow)'
        : s.status === 'never' ? 'rgba(26,26,26,.2)' : 'var(--teal)';
      const detail = !s.enabled ? 'off'
        : s.status === 'failed' ? esc(s.error || 'did not answer')
        : s.status === 'partial' ? `${s.found} kept, ${esc(s.error || 'one board did not answer')}`
        : s.status === 'never' ? 'not run yet' : `${s.found} kept`;
      // Name on its own line, reason underneath. Both sat side by side until the reason
      // grew to "no answer from glassdoor, naukri. 8 more searches not run", which
      // wrapped over the top of the board name and made the row unreadable.
      return `<div class="src-row" title="${esc(detail)}">
        <span class="icons">${s.logos.map((l) => logoImg(l)).join('')}</span>
        <span class="t"><b>${esc(s.name.split(' · ')[0])}</b><small>${esc(detail)}</small></span>
        <span class="dot" style="background:${dot}"></span>
      </div>`;
    }).join('')}`;
}

function shell(d) {
  const hasChips = d.chips.length > 0;
  return `<div class="today-grid">
    <div>
      <div class="cmd card">
        <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 4l1.7 4.3L18 10l-4.3 1.7L12 16l-1.7-4.3L6 10l4.3-1.7z"/><path d="M18.5 15.5l.7 1.8 1.8.7-1.8.7-.7 1.8-.7-1.8-1.8-.7 1.8-.7z"/></svg>
        <input type="text" id="cmd-input" aria-label="Tell it what to hunt"
          placeholder='What are you hunting? Say it plainly.'>
        <button class="btn btn-hero" id="cmd-compile">Compile</button>
      </div>
      <p class="cmd-note">Your sentence becomes editable chips before anything runs. Nothing executes invisibly.</p>
      <div class="chips-row" id="active-chips">
        ${d.chips.map(chipHTML).join('')}
        ${hasChips ? '' : '<span class="lib-sub">no filters yet · type a sentence above and press Compile</span>'}
        <button class="btn btn-ghost" id="add-filter"
          style="min-height:22px;padding:1px 8px;font-size:10.5px">+ filter</button>
      </div>
      <div class="addbox" id="filter-box">
        <select id="filter-kind" aria-label="Kind of filter"
          style="border:1.5px dashed var(--ink);border-radius:var(--r-row);padding:6px 8px;font-size:11.5px;background:var(--card)">
          <option value="exclude">exclude</option>
          <option value="prefer">prefer</option>
          <option value="where">where</option>
          <option value="role">role</option>
        </select>
        <input type="text" id="filter-value" placeholder="consulting" aria-label="Filter value">
        <button class="btn" id="filter-save">Add</button>
        <button class="btn btn-ghost" id="filter-cancel">Cancel</button>
        <small>Adds one filter and leaves the others alone. Compiling a whole sentence replaces them all.</small>
      </div>
      <div id="chip-preview"></div>

      <div class="sec"><span class="sec-h">Worth your time</span><span>ranked by fit · every score explains itself</span></div>
      <div id="queue"></div>

      <details class="drawer" id="filtered-drawer">
        <summary><span class="caretmark">›</span> Show <span id="filtered-n">${d.counts.filtered}</span> filtered, with reasons</summary>
        <div class="drawer-body" id="filtered-body">${filteredHTML(d.filtered)}</div>
      </details>
    </div>

    <aside class="rail">
      <div class="card slate">
        <span class="sec-h sm">This morning</span>
        <div class="digest" id="brief">
          <div class="av js-av" data-size="38" data-blink="1"></div>
          <p><b>${esc(d.digest.headline)}</b> ${esc(d.digest.body)}</p>
        </div>
        <div id="due-line">${dueHTML(d)}</div>
      </div>
      <div class="card">
        ${sourcesHTML(d.sources, d.last_hunt)}
        <button class="btn btn-hero" id="hunt-now" style="margin-top:12px">Hunt now</button>
      </div>
    </aside>
  </div>`;
}

function dueHTML(d) {
  if (!d.due.length) return '';
  const first = d.due[0];
  const more = d.due.length > 1 ? ` And ${d.due.length - 1} more.` : '';
  return `<p><b>${d.due.length === 1 ? 'One bump is due.' : `${d.due.length} bumps are due.`}</b>
      ${esc(first.company)} has been quiet ${first.quiet_days} days.${esc(more)}</p>
    <button class="btn" id="to-tracker">Review in tracker</button>`;
}

// An empty queue used to say "widen a chip" and leave you to guess which one. The reasons
// were all stored: on a real first run, 38 product jobs were rejected only for being in
// Bengaluru while the chip said Pune. Every number below is measured by re-running the same
// door with one chip changed, so a button that promises 38 jobs delivers 38 jobs.
function unblockHTML(items) {
  if (!items || !items.length) return '';
  return `<div class="state-box" style="margin-top:12px">
    <b>One change gets jobs through</b>
    <p>Each number is counted, not guessed. It re-checks the jobs it already turned away.</p>
    ${items.map((s) => `<div class="rail-row">
      <b>${esc(s.action)}</b>
      <span>${s.jobs} job${s.jobs === 1 ? '' : 's'} get through</span>
      <button data-unblock="${esc(s.key)}">do it</button>
    </div>`).join('')}
  </div>`;
}

function drawQueue(d) {
  const host = document.getElementById('queue');
  if (!d.queue.length) {
    const advice = unblockHTML(d.unblock);
    host.innerHTML = (d.hunted_ever
      ? emptyHTML(
          'Nothing survived the door this time.',
          advice
            ? `${d.counts.filtered} were filtered, and every one has its reason in the drawer below.`
            : `${d.counts.filtered} were filtered, and every one has its reason in the drawer below. Widen a chip or hunt again.`,
          'Hunt again', 'empty-hunt')
      : emptyHTML(
          'No hunt has run yet.',
          'Press Hunt now and the queue fills from the boards you switched on. Nothing runs until you ask.',
          'Hunt now', 'empty-hunt')) + advice;
    const btn = document.getElementById('empty-hunt');
    if (btn) btn.onclick = runHunt;
    host.querySelectorAll('[data-unblock]').forEach((b) => (b.onclick = async () => {
      const key = b.dataset.unblock;
      // It re-runs the door over every job already stored, which is thousands of rows.
      // A button that says "changing" and a page that sits still is not enough.
      host.innerHTML = loadingHTML(
        'Changing that filter',
        'It is re-checking every job it already turned away. No new hunt is needed.',
      );
      try {
        const out = await api.post('/api/unblock', { key });
        toast(`${out.changed}. ${out.counts.queue} in your queue now.`);
        await renderToday();
      } catch (err) {
        toast(err.message);
        await renderToday();
      }
    }));
    return;
  }
  host.innerHTML = d.queue.map(jobRow).join('');
  requestAnimationFrame(() => document.querySelectorAll('.job').forEach((el) => el.classList.add('in')));
  animateCounts(host);
  host.querySelectorAll('.job').forEach((el) => {
    el.addEventListener('click', (e) => {
      if (e.target.closest('[data-stop]')) return;
      go('#/job/' + el.dataset.job);
    });
    el.addEventListener('keydown', (e) => { if (e.key === 'Enter') go('#/job/' + el.dataset.job); });
  });
  host.querySelectorAll('[data-stop]').forEach((a) => a.addEventListener('click', (e) => e.stopPropagation()));
}

async function runHunt() {
  const btn = document.getElementById('hunt-now');
  const queue = document.getElementById('queue');
  if (btn) { btn.disabled = true; btn.textContent = 'Hunting…'; }
  // The same live view the first hunt uses: the coffee clip, a real clock, one row per
  // source painted by the hunt itself, and a way to stop it.
  if (queue) {
    queue.innerHTML = stageHTML() + (data ? data.sources.filter((s) => s.enabled).map((s) => `
      <div class="scan-row" data-source="${esc(s.key)}">
        <span class="icons">${s.logos.map((l) => logoImg(l)).join('')}</span>
        <div class="t">${esc(s.name.split(' · ')[0])}</div>
        <span class="st">queued</span>
      </div>`).join('') : '');
  }
  const live = queue ? startHuntLive() : null;
  // The clip gets to load before the hunt's own request goes out. While that request is
  // in flight the browser will not finish loading it, so this order is the whole
  // difference between a coffee playing and a blank frame.
  if (live) await live.ready;
  try {
    const result = await api.post('/api/hunt');
    const stopped = result.stopped ? ` Stopped early, ${result.stopped}.` : '';
    toast(`${result.fetched} seen · ${result.kept} kept · ${result.filtered} filtered with reasons.${stopped}`);
    await renderToday();
  } catch (err) {
    if (queue) queue.innerHTML = errorHTML(err.message, 'hunt-retry');
    const retry = document.getElementById('hunt-retry');
    if (retry) retry.onclick = runHunt;
  } finally {
    if (live) live.stop();
    if (btn) { btn.disabled = false; btn.textContent = 'Hunt now'; }
  }
}

async function compile() {
  const input = document.getElementById('cmd-input');
  const preview = document.getElementById('chip-preview');
  const btn = document.getElementById('cmd-compile');
  const sentence = input.value.trim();
  if (!sentence) { toast('Say what you are hunting and it compiles into chips.'); input.focus(); return; }
  let chips;
  btn.disabled = true;
  const label = btn.textContent;
  btn.textContent = 'Reading it…';
  try {
    ({ chips } = await api.post('/api/chips/compile', { sentence }));
  } catch (err) {
    // Without this, a compile that failed did nothing at all and looked like a dead
    // button.
    preview.innerHTML = errorHTML(err.message);
    return;
  } finally {
    btn.disabled = false;
    btn.textContent = label;
  }
  if (!chips.length) {
    preview.innerHTML = `<p class="ob-note">Nothing in that sentence read as a filter. Try naming a role, a city, a pay floor, or something to exclude.</p>`;
    return;
  }
  preview.innerHTML = `<div class="nudge" role="status">
      <p><b>That is how it read you.</b> ${chips.map((c) => `<span class="chip pop">${esc(c.kind)}: <b>${esc(c.label)}</b></span>`).join(' ')}</p>
      <span class="acts"><button data-act="yes">Use these</button><button data-act="no">Not now</button></span>
    </div>`;
  preview.querySelector('[data-act="yes"]').onclick = async () => {
    try {
      await api.put('/api/chips', { sentence, chips });
    } catch (err) {
      preview.innerHTML = errorHTML(err.message);
      return;
    }
    preview.innerHTML = '';
    input.value = '';
    await renderToday();
  };
  preview.querySelector('[data-act="no"]').onclick = () => { preview.innerHTML = ''; };
}

// Every one-line write on this screen goes through here, so a failure is a sentence
// rather than a button that quietly did nothing.
async function act(fn, after) {
  try {
    await fn();
    if (after) await after();
  } catch (err) {
    toast(err.message);
  }
}

export async function renderToday() {
  const host = document.getElementById('scr-today');
  host.innerHTML = loadingHTML('Reading your queue');
  try {
    data = await api.get('/api/today');
  } catch (err) {
    host.innerHTML = errorHTML(err.message, 'today-retry');
    const btn = document.getElementById('today-retry');
    if (btn) btn.onclick = renderToday;
    return;
  }
  host.innerHTML = shell(data);
  drawQueue(data);

  const { paintAvatars } = await import('../components/avatar.js');
  paintAvatars(host);

  document.getElementById('cmd-compile').onclick = compile;
  document.getElementById('cmd-input').addEventListener('keydown', (e) => { if (e.key === 'Enter') compile(); });
  document.getElementById('hunt-now').onclick = runHunt;
  const toTracker = document.getElementById('to-tracker');
  if (toTracker) toTracker.onclick = () => go('#/tracker');

  host.querySelectorAll('[data-remove]').forEach((b) => {
    b.onclick = () => act(() => api.del('/api/chips/' + b.dataset.remove), renderToday);
  });
  host.querySelectorAll('[data-unhide]').forEach((b) => {
    b.onclick = () => act(
      () => api.post(`/api/jobs/${b.dataset.unhide}/unhide`),
      async () => { toast('Back in the queue, and it stays there.'); await renderToday(); },
    );
  });

  const filterBox = document.getElementById('filter-box');
  document.getElementById('add-filter').onclick = () => {
    filterBox.classList.add('open');
    document.getElementById('filter-value').focus();
  };
  document.getElementById('filter-cancel').onclick = () => filterBox.classList.remove('open');
  const saveFilter = () => {
    const kind = document.getElementById('filter-kind').value;
    const value = document.getElementById('filter-value').value.trim();
    if (!value) { toast('Type what to filter on.'); return; }
    const payload = kind === 'where'
      ? { cities: [value], remote: /remote/i.test(value) }
      : kind === 'role' ? { families: value.split(/[+,]/).map((s) => s.trim()).filter(Boolean) }
      : { term: value.toLowerCase() };
    act(
      () => api.post('/api/chips', { kind, label: value, value: payload }),
      async () => { filterBox.classList.remove('open'); await renderToday(); },
    );
  };
  document.getElementById('filter-save').onclick = saveFilter;
  document.getElementById('filter-value').addEventListener('keydown', (e) => {
    if (e.key === 'Enter') saveFilter();
  });
}
